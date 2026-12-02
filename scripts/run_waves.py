#!/usr/bin/env python3
"""High-resolution matched speed disturbances on the straight platoon, and numerical refinement."""
import argparse
import csv
import gzip
import io
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

from run_pulse import RANKS, ROOT, SEEDS, START, TAUS, make_inputs, profile, tau_at


def command_speed(t, stimulus):
    if stimulus == "pulse":
        return profile(t)
    if START < t < 450:
        return 10 - 2 * math.sin(2 * math.pi * (t - START) / 60)
    return 10.0


def arm(traci, binary, work, tau, seed, step, stimulus, applied):
    cruise = 20.0 if stimulus == "pulse" else 10.0
    end = 210 if stimulus == "pulse" else 540
    cmd = [
        binary,
        "-n",
        str(work / "net.xml"),
        "-r",
        str(work / f"tau{tau:g}.rou.xml"),
        "--step-length",
        str(step),
        "--end",
        str(end + step),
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
    ]
    traci.start(cmd, stdout=subprocess.DEVNULL)
    var = traci.constants
    diagnostics = [
        var.VAR_COLLIDING_VEHICLES_NUMBER,
        var.VAR_TELEPORT_STARTING_VEHICLES_NUMBER,
        var.VAR_ARRIVED_VEHICLES_NUMBER,
    ]
    counts = [0, 0, 0]
    try:
        traci.simulation.subscribe(diagnostics)
        traci.simulationStep()
        ids = [f"v{rank:02}" for rank in RANKS]
        assert set(ids) == set(traci.vehicle.getIDList())
        traci.vehicle.setSpeedMode(ids[0], 0)
        for vid in ids:
            traci.vehicle.subscribe(vid, [var.VAR_SPEED])
        trace = []
        for i in range(1, round(end / step) + 1):
            obs = traci.vehicle.getAllSubscriptionResults()
            trace.append([obs[vid][var.VAR_SPEED] for vid in ids])
            events = traci.simulation.getSubscriptionResults()
            for j, key in enumerate(diagnostics):
                counts[j] += events[key]
            if i < round(end / step):
                next_speed = (
                    command_speed((i + 1) * step, stimulus) if applied else cruise
                )
                traci.vehicle.setSpeed(ids[0], next_speed)
                traci.simulationStep()
        assert counts == [0, 0, 0], counts
        return trace, counts
    finally:
        traci.close()


def summarize(control, perturbed, step, stimulus, tau, seed):
    start_index = round(START / step) - 1
    assert control[: start_index + 1] == perturbed[: start_index + 1]
    rows = []
    for k in RANKS:
        delta = [c[k] - p[k] for c, p in zip(control, perturbed)]
        event = delta[start_index:]
        baseline_amplitude = 4 if stimulus == "pulse" else 2
        peak = max(event)
        extra_decel = max((v - u) / step for u, v in zip(event, event[1:]))
        amp = None
        if stimulus == "wave":
            # Uniform phase samples over three full cycles [270,450).
            band = delta[round(270 / step) - 1 : round(450 / step) - 1]
            assert len(band) == round(180 / step)
            wt = [2 * math.pi * j * step / 60 for j in range(len(band))]
            x = sum(d * math.sin(w) for d, w in zip(band, wt))
            y = sum(d * math.cos(w) for d, w in zip(band, wt))
            amp = 2 * math.hypot(x, y) / len(band)
        if k == 0:
            assert abs(peak - baseline_amplitude) < 1e-8
            assert amp is None or abs(amp - baseline_amplitude) < 1e-8
        rows.append(
            dict(
                tau=tau,
                seed=seed,
                rank=k,
                individual_tau=tau_at(tau, k),
                peak_deficit_mps=round(peak, 8),
                peak_gain=round(peak / baseline_amplitude, 8),
                extra_decel_mps2=round(extra_decel, 8),
                fundamental_mps="" if amp is None else round(amp, 8),
                fundamental_gain=(
                    "" if amp is None else round(amp / baseline_amplitude, 8)
                ),
            )
        )
    return rows


def write_table(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sumo", default="sumo")
    p.add_argument("--stimulus", choices=["pulse", "wave"], required=True)
    p.add_argument("--step", type=float, choices=[0.1, 0.05], required=True)
    p.add_argument("--model", choices=["krauss", "idm"], default="idm")
    args = p.parse_args()
    binary = shutil.which(args.sumo)
    if not binary or not subprocess.check_output(
        [binary, "--version"], text=True
    ).splitlines()[0].endswith(" 1.24.0"):
        p.error("SUMO 1.24.0 required")
    home = Path(os.environ.get("SUMO_HOME", str(Path(binary).resolve().parents[1])))
    if not (home / "tools/traci").is_dir():
        import sumo

        home = Path(sumo.__file__).resolve().parent
    sys.path.insert(0, str(home / "tools"))
    import traci

    state = f"{args.model}_{args.stimulus}_{int(1/args.step)}hz"
    work = ROOT / "work/waves" / state
    output = ROOT / "results/waves" / state
    output.mkdir(parents=True, exist_ok=True)
    make_inputs(work, args.model, 20 if args.stimulus == "pulse" else 10, args.step)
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
        stdout=subprocess.DEVNULL,
    )
    rows, checks = [], []
    for seed in SEEDS:
        for tau in TAUS:
            ctrl, dc = arm(
                traci, binary, work, tau, seed, args.step, args.stimulus, False
            )
            pulse, dp = arm(
                traci, binary, work, tau, seed, args.step, args.stimulus, True
            )
            responses = summarize(ctrl, pulse, args.step, args.stimulus, tau, seed)
            rows.extend(responses)
            for label, counts in [("control", dc), ("perturbed", dp)]:
                checks.append(
                    dict(
                        tau=tau,
                        seed=seed,
                        arm=label,
                        samples=len(ctrl),
                        tracked=len(RANKS),
                        collisions=counts[0],
                        teleports=counts[1],
                        arrivals=counts[2],
                    )
                )
            buf = io.StringIO(newline="")
            writer = csv.writer(buf)
            writer.writerow(
                ["time"]
                + [f"control{r}" for r in RANKS]
                + [f"perturbed{r}" for r in RANKS]
            )
            for i, (a, b) in enumerate(zip(ctrl, pulse), 1):
                writer.writerow([f"{i*args.step:.2f}"] + [f"{v:.8f}" for v in [*a, *b]])
            (output / f"tau{tau:g}_seed{seed}.csv.gz").write_bytes(
                gzip.compress(buf.getvalue().encode(), compresslevel=6, mtime=0)
            )
            write_table(output / "response.csv", rows)
            write_table(output / "diagnostics.csv", checks)
            print(state, tau, seed, "tail", responses[-1], flush=True)


if __name__ == "__main__":
    main()
