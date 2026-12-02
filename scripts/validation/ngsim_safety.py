"""Apply the city TTC detector to the 24 fixed observed freeway pairs."""

from ngsim import ROOT, CASES, observations, select
from ring import write_csv  # ring module adds the project scripts directory to sys.path
from analyze_safety import Probe, STEP, THRESHOLDS, verify_detector


def main():
    verify_detector()
    records = []
    for site, (start, checksum) in CASES.items():
        cases, _ = select(site, observations(site, start, checksum))
        for case in cases:
            tracker = Probe()
            for t in range(case["pos"].shape[1]):
                gap = case["pos"][1, t] - case["pos"][0, t] - case["lead_length"]
                tracker.observe(
                    t,
                    str(case["leader"]),
                    str(case["lane"]),
                    gap,
                    case["speed"][0, t],
                    case["speed"][1, t],
                )
            row = dict(
                site=site,
                follower=case["follower"],
                leader=case["leader"],
                eligible_following_hours=tracker.exposure * STEP / 3600,
            )
            for i, threshold in enumerate(THRESHOLDS):
                row[f"episodes_{threshold:.1f}s"] = tracker.episodes[i].count
            records.append(row)
    out = ROOT / "results/validation/ngsim"
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "observed_ttc.csv", records)


if __name__ == "__main__":
    main()
