#!/usr/bin/env python3
"""Measure how one imposed speed change travels through a single-lane platoon."""
import argparse
import csv
import gzip
import itertools
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from run_experiment import DATA, OFFSETS, ROOT, SEEDS, STEP, draw

TAUS = (1.0, 1.5, 2.0)
RANKS = range(17)
START, END = 90.0, 210.0
CRUISE, DROP = 20.0, 4.0


def make_inputs(work, model, cruise=CRUISE, step=STEP):
    work.mkdir(parents=True, exist_ok=True)
    (work / "nodes.xml").write_text(
        '<nodes><node id="a" x="0" y="0"/>' '<node id="b" x="10000" y="0"/></nodes>'
    )
    (work / "edges.xml").write_text(
        '<edges><edge id="road" from="a" to="b" numLanes="1" ' 'speed="33.33"/></edges>'
    )
    source = ET.parse(DATA / "vtypes.add.xml").find(".//vType[@id='passenger1']")
    assert source is not None
    for tau in TAUS:
        root = ET.Element("routes")
        for rank in RANKS:
            attrs = dict(source.attrib)
            attrs.pop("probability")
            attrs.update(id=f"type{rank}", tau=f"{tau_at(tau, rank):.2f}")
            if model == "idm":
                attrs.pop("sigma")
                attrs.update(
                    carFollowModel="IDM",
                    accel="0.73",
                    decel="1.67",
                    delta="4",
                    stepping=str(min(step, 0.25)),
                )
            ET.SubElement(root, "vType", **attrs)
        ET.SubElement(root, "route", id="straight", edges="road")
        # Positions refer to the front bumper. Each follower has its own target gap.
        front = 1600.0
        for rank in RANKS:
            if rank:
                front -= (
                    float(source.get("length"))
                    + float(source.get("minGap"))
                    + cruise * tau_at(tau, rank)
                )
            ET.SubElement(
                root,
                "vehicle",
                id=f"v{rank:02}",
                type=f"type{rank}",
                route="straight",
                depart="0",
                departPos=f"{front:.3f}",
                departSpeed=str(cruise),
            )
        ET.ElementTree(root).write(work / f"tau{tau:g}.rou.xml", encoding="utf-8")


def tau_at(tau, rank):
    return tau + OFFSETS[draw(f"pulse-follower-{rank}", "headway") % len(OFFSETS)]


def profile(t):
    if t <= START or t >= START + 11:
        return CRUISE
    if t <= START + 4:
        return CRUISE - (t - START)
    if t <= START + 7:
        return CRUISE - DROP
    return CRUISE - DROP + (t - START - 7)


def run_arm(traci, sumo, work, tau, seed, pulse):
    name = f"tau{tau:g}_seed{seed}_{'pulse' if pulse else 'control'}"
    cmd = [
        str(sumo),
        "-n",
        str(work / "net.xml"),
        "-r",
        str(work / f"tau{tau:g}.rou.xml"),
        "--step-length",
        str(STEP),
        "--end",
        str(END + STEP),
        "--seed",
        str(seed),
        "--eager-insert",
        "--insertion-checks",
        "none",
        "--time-to-teleport",
        "-1",
        "--collision.action",
        "warn",
        "--no-step-log",
        "--log",
        str(work / f"{name}.log"),
        "--no-warnings",
        "true",
    ]
    traci.start(cmd, stdout=subprocess.DEVNULL)
    try:
        traci.simulationStep()
        ids = [f"v{rank:02}" for rank in RANKS]
        assert set(ids) == set(
            traci.vehicle.getIDList()
        ), "Incomplete simultaneous insertion"
        traci.vehicle.setSpeedMode(ids[0], 0)
        for vid in ids:
            traci.vehicle.subscribe(vid, [traci.constants.VAR_SPEED])
        trace = {}
        collisions = teleports = arrived = 0
        t = traci.simulation.getTime()
        while True:
            obs = traci.vehicle.getAllSubscriptionResults()
            trace[t] = [obs[vid][traci.constants.VAR_SPEED] for vid in ids]
            collisions += traci.simulation.getCollidingVehiclesNumber()
            teleports += traci.simulation.getStartingTeleportNumber()
            arrived += traci.simulation.getArrivedNumber()
            if t >= END:
                break
            traci.vehicle.setSpeed(ids[0], profile(t + STEP) if pulse else CRUISE)
            traci.simulationStep()
            t += STEP
        assert not (collisions or teleports or arrived), (
            name,
            collisions,
            teleports,
            arrived,
        )
        diagnostics = dict(
            tau=tau,
            seed=seed,
            arm="pulse" if pulse else "control",
            tracked_vehicles=len(ids),
            samples=len(trace),
            collisions=collisions,
            teleports=teleports,
            arrivals=arrived,
        )
        return trace, diagnostics
    finally:
        traci.close()


def analyze_pair(tau, seed, ctrl, pulse, traces):
    assert all(ctrl[t] == pulse[t] for t in ctrl if t <= START)
    rows = []
    for rank in RANKS:
        after = [(t, ctrl[t][rank] - pulse[t][rank]) for t in ctrl if t >= START]
        peak_time, deficit = max(after, key=lambda obs: obs[1])
        onset = next((t for t, d in after if d >= 0.5), None)
        # Positive changes in the paired speed deficit isolate extra deceleration.
        brake = max((d1 - d0) / STEP for (_, d0), (_, d1) in zip(after, after[1:]))
        if rank == 0:
            assert abs(deficit - DROP) < 1e-8 and onset == START + STEP
            assert abs(brake - 1.0) < 1e-8
            leader_peak_time = peak_time
        rows.append(
            dict(
                tau=tau,
                seed=seed,
                rank=rank,
                individual_tau=tau_at(tau, rank),
                peak_deficit_mps=f"{deficit:.6f}",
                gain=f"{deficit / DROP:.6f}",
                peak_lag_s=peak_time - leader_peak_time,
                extra_decel_mps2=f"{brake:.6f}",
                onset_lag_s="" if onset is None else onset - START - STEP,
                final_deficit_mps=f"{after[-1][1]:.6f}",
            )
        )
    for t in ctrl:
        for rank in RANKS:
            traces.writerow(
                [tau, seed, t, rank, f"{ctrl[t][rank]:.12f}", f"{pulse[t][rank]:.12f}"]
            )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sumo", default="sumo")
    p.add_argument("--model", choices=["krauss", "idm"], default="krauss")
    p.add_argument("--work", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    sumo_path = shutil.which(args.sumo)
    if not sumo_path:
        p.error("SUMO executable required")
    sumo = Path(sumo_path).resolve()
    if (
        not subprocess.check_output([sumo, "--version"], text=True)
        .splitlines()[0]
        .endswith(" 1.24.0")
    ):
        p.error("SUMO 1.24.0 required")
    # Also support eclipse-sumo's pip entry points and an externally set SUMO_HOME.
    home = Path(os.environ.get("SUMO_HOME", str(sumo.parents[1])))
    if not (home / "tools/traci").is_dir():
        import sumo as package

        home = Path(package.__file__).resolve().parent
    sys.path.insert(0, str(home / "tools"))
    import traci

    name = "pulse" if args.model == "krauss" else "pulse_idm"
    work = (args.work or ROOT / "work" / name).resolve()
    output = (args.output or ROOT / "results" / name).resolve()
    make_inputs(work, args.model)
    subprocess.run(
        [
            str(home / "bin/netconvert"),
            "-n",
            str(work / "nodes.xml"),
            "-e",
            str(work / "edges.xml"),
            "-o",
            str(work / "net.xml"),
        ],
        check=True,
    )
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    diagnostics = []
    # gzip.compress with a fixed header timestamp makes the trace portable across reruns.
    temp = work / "traces.csv"
    with temp.open("w", newline="") as stream:
        traces = csv.writer(stream)
        traces.writerow(["tau", "seed", "time", "rank", "control_mps", "pulse_mps"])
        for tau, seed in itertools.product(TAUS, SEEDS):
            control, control_checks = run_arm(traci, sumo, work, tau, seed, False)
            pulse, pulse_checks = run_arm(traci, sumo, work, tau, seed, True)
            diagnostics.extend((control_checks, pulse_checks))
            rows.extend(analyze_pair(tau, seed, control, pulse, traces))
            print(
                f"Completed paired leader perturbation: tau={tau:g} seed={seed}",
                flush=True,
            )
    for filename, records in [("response.csv", rows), ("diagnostics.csv", diagnostics)]:
        with (output / filename).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0])
            writer.writeheader()
            writer.writerows(records)
    (output / "traces.csv.gz").write_bytes(gzip.compress(temp.read_bytes(), mtime=0))


if __name__ == "__main__":
    main()
