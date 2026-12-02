"""Replay held-out NGSIM freeway leader trajectories in four SUMO follower models."""

import argparse
from collections import defaultdict
import csv
import hashlib
import itertools
from pathlib import Path
import shutil
from statistics import mean
import subprocess
import sys
from urllib.parse import urlencode
from urllib.request import urlopen
import xml.etree.ElementTree as ET

import numpy as np

from ring import ROOT, write_csv

CASES = {
    "us-101": (
        1118846979700,
        "7c81058b4301a028196cb134ff1303560af111c3ab32f8592c07a2ca8c130615",
    ),
    "i-80": (
        1113433135300,
        "c4b279cbb63ed1a5c418713b601c8dfaebebcdde4c14462f6362909496eab4e1",
    ),
}
FIELDS = "vehicle_id,global_time,local_y,v_length,v_class,lane_id,preceding"
MODEL_PARAMS = {
    "Krauss": dict(carFollowModel="Krauss", accel="2.6", decel="4.5", sigma=".5"),
    "IDM_nominal": dict(
        carFollowModel="IDM", accel=".73", decel="1.67", delta="4", stepping=".1"
    ),
    "IDM_matched": dict(
        carFollowModel="IDM", accel="2.6", decel="4.5", delta="4", stepping=".1"
    ),
    "EIDM": dict(
        carFollowModel="EIDM", accel="2.6", decel="4.5", delta="4", stepping=".1"
    ),
}
STEP = 0.1


def observations(site, start, checksum):
    params = {
        "$select": FIELDS,
        "$where": f"location='{site}' AND global_time >= {start} AND global_time < {start+180000}",
        "$order": "global_time,vehicle_id,local_y",
        "$limit": 500000,
    }
    path = ROOT / "data/field" / f"{site}.csv"
    if not path.exists():
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(
            urlopen(
                "https://data.transportation.gov/resource/8ect-6jqj.csv?"
                + urlencode(params),
                timeout=240,
            ).read()
        )
    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError(f"Unexpected checksum for {site}")
    vehicles = defaultdict(dict)
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            i, t = int(row["vehicle_id"]), int(row["global_time"])
            record = (
                float(row["local_y"]) * 0.3048,
                float(row["v_length"]) * 0.3048,
                int(row["v_class"]),
                int(row["lane_id"]),
                int(row["preceding"]),
            )
            if t in vehicles[i] and vehicles[i][t] != record:
                # An ambiguous identity/time is a missing observation that breaks continuity.
                vehicles[i][t] = None
            else:
                vehicles[i][t] = record
    return vehicles


def select(site, vehicles):
    eligible = []
    for i, trace in vehicles.items():
        prev_t, prev_id, prev_lane, last = None, None, None, None
        count = 0
        for t, r in sorted(trace.items()):
            lead = vehicles.get(r[4], {}).get(t) if r else None
            if (
                not r
                or not lead
                or not (
                    r[2] == lead[2] == 2
                    and 1 <= r[3] == lead[3] <= 4
                    and 2 <= r[1] <= 8
                    and 2 <= lead[1] <= 8
                    and lead[0] - lead[1] > r[0]
                )
            ):
                count = 0
                continue
            if (
                count
                and t == prev_t + 100
                and prev_id == r[4]
                and prev_lane == r[3]
                and (abs(r[0] - last[0]) <= 6 and abs(lead[0] - last[1]) <= 6)
            ):
                count += 1
            else:
                count = 1
            prev_t, prev_id, prev_lane, last = t, r[4], r[3], (r[0], lead[0])
            if count == 351:
                start = t - 35000
                eligible.append((i, r[4], start, r[3]))
                break
    ranked = sorted(
        eligible, key=lambda v: hashlib.sha256(f"{site}|{v[0]}".encode()).digest()
    )
    profiles = []
    for i, leader, start, lane in ranked[:12]:
        records = [
            [vehicles[n][t] for t in range(start, start + 35001, 100)]
            for n in (i, leader)
        ]
        x = np.array([[v[0] for v in seq] for seq in records])
        lengths = [float(np.median([v[1] for v in seq])) for seq in records]
        # Gaussian smoother sigma = five samples (0.5 s). Extra padding comes from
        # the 2.5 s shoulders of each 35 s episode, outside the scored experiment.
        kernel = np.exp(-0.5 * (np.arange(-15, 16) / 5) ** 2)
        kernel /= kernel.sum()
        smooth = np.array([np.convolve(y, kernel, mode="same") for y in x])
        speed = smooth[:, 30:331] - smooth[:, 20:321]
        pos = smooth[:, 25:326]
        if np.any(pos[1] - pos[0] - lengths[1] <= 0):
            raise ValueError("Nonpositive net gap after smoothing")
        profiles.append(
            dict(
                site=site,
                follower=i,
                leader=leader,
                start_ms=start + 2500,
                lane=lane,
                length=lengths[0],
                lead_length=lengths[1],
                pos=pos,
                speed=speed,
            )
        )
    return profiles, len(eligible)


def build_net(work, netconvert, n):
    nodes, edges = ET.Element("nodes"), ET.Element("edges")
    for i in range(n):
        for j, x in enumerate((0, 5000)):
            ET.SubElement(nodes, "node", id=f"n{i}_{j}", x=str(x), y=str(30 * i))
        ET.SubElement(
            edges,
            "edge",
            {"from": f"n{i}_0", "to": f"n{i}_1", "id": f"e{i}", "speed": "33.33"},
        )
    for root, name in ((nodes, "nodes"), (edges, "edges")):
        ET.ElementTree(root).write(work / f"{name}.xml")
    subprocess.run(
        [netconvert, "-n", "nodes.xml", "-e", "edges.xml", "-o", "net.xml"],
        cwd=work,
        check=True,
    )


def replay(work, sumo, traci, profiles, model, tau, seed):
    route = ET.Element("routes")
    for k, case in enumerate(profiles):
        for j, length in enumerate((case["length"], case["lead_length"])):
            ET.SubElement(
                route,
                "vType",
                id=f"t{k}_{j}",
                length=str(length),
                minGap="1.5",
                tau=str(tau),
                speedFactor="1",
                speedDev="0",
                **MODEL_PARAMS[model],
            )
    for k, c in enumerate(profiles):
        for j in (1, 0):
            idx = f"v{k}_{j}"
            veh = ET.SubElement(
                route,
                "vehicle",
                id=idx,
                type=f"t{k}_{j}",
                depart="0",
                insertionChecks="none",
                departPos=str(100 + c["pos"][j, 0] - c["pos"][0, 0]),
                departSpeed=str(max(0, c["speed"][j, 0])),
            )
            ET.SubElement(veh, "route", edges=f"e{k}")
    ET.ElementTree(route).write(work / "routes.xml")
    command = [
        sumo,
        "-n",
        str(work / "net.xml"),
        "-r",
        str(work / "routes.xml"),
        "--step-length",
        ".1",
        "--seed",
        str(seed),
        "--no-step-log",
        "--xml-validation",
        "never",
        "--time-to-teleport",
        "-1",
        "--collision.action",
        "warn",
        "--eager-insert",
        "--log",
        str(work / f"{model}_{tau}_{seed}.log"),
    ]
    tc = traci.constants
    traci.start(command, stdout=subprocess.DEVNULL, numRetries=40)
    try:
        traci.simulationStep()
        for k in range(len(profiles)):
            traci.vehicle.setSpeedMode(f"v{k}_1", 0)
        tracks = np.empty((len(profiles), 301, 3))

        def snapshot(index):
            vals = traci.vehicle.getAllSubscriptionResults()
            for k, c in enumerate(profiles):
                f, l = vals[f"v{k}_0"], vals[f"v{k}_1"]
                tracks[k, index] = (
                    f[tc.VAR_SPEED],
                    l[tc.VAR_LANEPOSITION] - c["lead_length"] - f[tc.VAR_LANEPOSITION],
                    l[tc.VAR_LANEPOSITION],
                )

        for k in range(len(profiles)):
            for j in (0, 1):
                traci.vehicle.subscribe(
                    f"v{k}_{j}", [tc.VAR_SPEED, tc.VAR_LANEPOSITION]
                )
        snapshot(0)
        collided = set()
        for t in range(1, 301):
            for k, c in enumerate(profiles):
                traci.vehicle.setSpeed(
                    f"v{k}_1",
                    max(0.0, float(c["pos"][1, t] - c["pos"][1, t - 1]) / STEP),
                )
            traci.simulationStep()
            collided.update(traci.simulation.getCollidingVehiclesIDList())
            if traci.simulation.getStartingTeleportNumber():
                raise ValueError("Unexpected teleport")
            snapshot(t)
    finally:
        traci.close()
    rows = []
    for k, c in enumerate(profiles):
        obs_v = c["speed"][0]
        fv, sim_gap, lead_x = tracks[k].T
        obs_gap = c["pos"][1] - c["lead_length"] - c["pos"][0]
        sl = slice(20, None)
        err_v, err_s = fv[sl] - obs_v[sl], sim_gap[sl] - obs_gap[sl]

        def rms(x):
            return float(np.sqrt(np.mean(x * x)))

        def rough(v):
            return rms(v[20:] - v[10:-10])

        rows.append(
            dict(
                site=c["site"],
                follower=c["follower"],
                leader=c["leader"],
                start_ms=c["start_ms"],
                model=model,
                tau=tau,
                seed=seed,
                speed_rmse=rms(err_v),
                gap_rmse=rms(err_s),
                speed_mae=np.abs(err_v).mean(),
                gap_mae=np.abs(err_s).mean(),
                observed_roughness=rough(obs_v),
                model_roughness=rough(fv),
                max_leader_displacement_error=np.abs(
                    (lead_x - lead_x[0]) - (c["pos"][1] - c["pos"][1, 0])
                ).max(),
                collision=int(f"v{k}_0" in collided or f"v{k}_1" in collided),
            )
        )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sumo", default="sumo")
    args = p.parse_args()
    sumo = shutil.which(args.sumo)
    if not sumo or not subprocess.check_output(
        [sumo, "--version"], text=True
    ).splitlines()[0].endswith(" 1.24.0"):
        p.error("SUMO 1.24.0 required")
    home = Path(sumo).resolve().parent.parent
    if not (home / "tools/traci").is_dir():
        import sumo as package

        home = Path(package.__file__).resolve().parent
    sys.path.insert(0, str(home / "tools"))
    import traci

    work = ROOT / "work/ngsim"
    work.mkdir(exist_ok=True, parents=True)
    out = ROOT / "results/validation/ngsim"
    out.mkdir(exist_ok=True, parents=True)
    profiles = []
    enrollment = []
    for site, (start, checksum) in CASES.items():
        chosen, n = select(site, observations(site, start, checksum))
        print(f"{site}: {n} eligible, selected {len(chosen)}", flush=True)
        enrollment.append(
            dict(
                site=site,
                start_ms=start,
                eligible_unique_followers=n,
                selected=len(chosen),
            )
        )
        profiles.extend(chosen)
    write_csv(out / "enrollment.csv", enrollment)
    build_net(work, Path(sumo).with_name("netconvert"), len(profiles))
    rows = []
    for tau, model, seed in itertools.product(
        (1.0, 1.5, 2.0), MODEL_PARAMS, (11, 22, 33)
    ):
        rows.extend(replay(work, sumo, traci, profiles, model, tau, seed))
    write_csv(out / "runs.csv", rows)
    summary = []
    for site, model, tau in itertools.product(CASES, MODEL_PARAMS, (1.0, 1.5, 2.0)):
        grp = [
            r
            for r in rows
            if r["site"] == site and r["model"] == model and r["tau"] == tau
        ]
        summary.append(
            dict(
                site=site,
                model=model,
                tau=tau,
                n=len(grp) // 3,
                **{
                    f: mean(r[f] for r in grp)
                    for f in [
                        "speed_rmse",
                        "gap_rmse",
                        "speed_mae",
                        "gap_mae",
                        "model_roughness",
                        "observed_roughness",
                    ]
                },
                collision_case_seeds=sum(r["collision"] for r in grp),
                max_leader_displacement_error=max(
                    r["max_leader_displacement_error"] for r in grp
                ),
            )
        )
    write_csv(out / "site_summary.csv", summary)
    paired = []
    for case in profiles:
        subset = [
            r
            for r in rows
            if r["site"] == case["site"] and r["follower"] == case["follower"]
        ]
        for tau in (1.0, 1.5, 2.0):
            by_model = {
                m: [r for r in subset if r["tau"] == tau and r["model"] == m]
                for m in ("EIDM", "IDM_matched")
            }
            deltas = {
                f: mean(x[f] for x in by_model["EIDM"])
                - mean(x[f] for x in by_model["IDM_matched"])
                for f in ("speed_rmse", "gap_rmse")
            }
            paired.append(
                dict(
                    site=case["site"],
                    follower=case["follower"],
                    tau=tau,
                    delta_speed_rmse=deltas["speed_rmse"],
                    delta_gap_rmse=deltas["gap_rmse"],
                    eidm_improves_both=all(v < 0 for v in deltas.values()),
                )
            )
    write_csv(out / "paired.csv", paired)
    print(out)


if __name__ == "__main__":
    main()
