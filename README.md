# Can extra following distance pay for itself in city traffic?

This experiment changes private drivers’ preferred time gaps on the full Luxembourg SUMO Traffic (LuST) network. It tests whether increased clearance can damp braking waves, and whether the city then completes more trips during rush hour. Those two outcomes can move in different directions.

**Read the [paper (PDF)](paper/paper.pdf), [paper source](paper/paper.md), [literature review](literature/REVIEW.pdf), and [bibliography](literature/references.bib).** The [original protocol](PROTOCOL.md), [higher-resolution design](HIGH_RESOLUTION_DESIGN.md), and [wave protocol](WAVE_PROTOCOL.md) document how the study evolved. The 10 Hz Intelligent Driver Model (IDM) is the primary city model. The three completed 0.5 s Krauß cases are an initial comparator.

**Full-hour result at original demand.** At original city demand, the 10 Hz model averaged 11,461 destination completions at 1.0 s and 10,051 at 2.0 s (-12.3%, three paired seeds). Network distance driven changed by -9.5%. On a fixed-density circuit, moving from 1.0 to 1.5 seconds roughly halved near-stop time at almost identical circulation. At half the source private traffic demand, 12,779 peak-hour departures were scheduled. In seed 11 the respective gap settings completed 12,261, 11,397 and 10,970 trips, more completions at each setting than at the full source demand for that seed. The 0.75× demand case scheduled 19,177 departures and yielded 13,644, 12,015 and 11,393 completions, respectively. At every target, 0.75× had the most completions among the three measured loads. [City run records](results/highres/runs) · [Earlier 45-minute observation](results/highres/interim.md)

**Why the city experiment stopped.** At two independent Luxembourg road counters, the 1.0 s baseline underestimated observed peak-hour volumes by 67–71%. We stopped further city simulations after this mismatch. Of 18 planned 10 Hz city runs, 15 completed. The three 1.25× demand runs and a separate exploratory run with a 0.5 s preferred gap were interrupted. The archive covers nine original-demand runs and six lighter-demand runs. Their results describe this model and demand schedule. [Completed cases](config/city_completed.csv) · [Field comparison](results/validation/pch/comparison.csv)

## Check the published measurements

From the repository root with Python 3.10 or later, run the commands below. They recompute the city tables from five-minute observations and the braking metrics from matched trajectories without requiring a SUMO installation. The smoke and production designs are separate. The completed Krauß comparison comprises only seed 11 at original demand.

```sh
python3 scripts/verify_primary.py
python3 scripts/analyze.py --study krauss --check
python3 scripts/analyze.py --study idm --check
python3 scripts/verify_pulse.py
python3 scripts/verify_waves.py
```

For an independent city replay, the analyzer accepts `--runs` pointing to an alternate tree. Every bin must reconcile scheduled demand with insertions and entry queues, and insertions with trip endings and running vehicles. The check verifies the completed-case manifest, time coverage, matched demand, two gate IDs and all derived city CSVs. Source observations are retained at the resolution needed for each comparison. The full-city summary is aggregated from every simulation step. A fixed panel of 54 preselected driver IDs supplies individual 10 Hz leader/follower traces.

An [optional GitHub Actions template](replication/github-actions.yml) performs the same table checks and supports a manual simulation replay. A repository maintainer can enable it by copying it to the workflows directory.

## Install and fetch the city

The recorded simulations used 64-bit Linux and the Eclipse SUMO 1.24.0 Python wheel. Create a virtual environment with Python 3.10 or later. Some Linux distributions package venv support separately. The original city inputs total about 172 MiB. The fetcher verifies all 11 files with SHA-256 and can be run again after a partial download.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install eclipse-sumo==1.24.0
sumo --version
python scripts/fetch.py
python scripts/describe_scenario.py
python scripts/select_gates.py
```

## Replay the full city

Each run simulates 07:00–09:00, and the outcome window is 08:00–09:00. To reproduce one primary case and compare the numeric observations:

```sh
python scripts/run_idm_city.py --loads 1 --taus 1 --seeds 11 --output work/replay
python scripts/verify_replay.py results/highres/runs/load1_tau1_seed11 work/replay/load1_tau1_seed11
```

A fresh run with independently downloaded inputs and a new SUMO 1.24.0 wheel reproduced all 72,000 state rows, 24 five-minute bins, gate observations, and 364,188 probe records for this case. [Independent replay record and checksums](replication/cold-replay.md).

To reproduce the 15 archived 10 Hz city runs, use the two simulation commands below. They cover all three preferred gaps at the original demand with seeds 11, 22 and 33, plus all three gaps at 0.50× and 0.75× demand with seed 11. The throughput-versus-load comparison uses seed 11 throughout. Choose a worker count that fits the machine. Each SUMO instance is single-threaded.

```sh
python scripts/run_idm_city.py --loads 1 --seeds 11 22 33 --jobs 6 --output work/replay
python scripts/run_idm_city.py --loads 0.5 0.75 --seeds 11 --jobs 6 --output work/replay
python scripts/analyze.py --study idm --runs work/replay --check
```

The following commands reproduce the three completed initial Krauß cases.

```sh
python scripts/run_experiment.py --loads 1 --seeds 11 --jobs 3 --output work/replay-krauss
python scripts/analyze.py --study krauss --runs work/replay-krauss --check
```

Raw city summaries, gate measurements, exact SUMO configuration headers and run logs are retained under `work/` on the machine that runs them. With the same pinned Linux build, inputs and seeds, counts can be compared exactly. Other builds or platforms can diverge after numerically sensitive vehicle interactions.

## Reproduce the braking and human-trajectory comparisons

```sh
python -m pip install numpy==1.26.4 -r requirements-plot.txt
python scripts/run_pulse.py --model krauss
python scripts/run_pulse.py --model idm
for step in 0.1 0.05; do
  for stimulus in pulse wave; do
    python scripts/run_waves.py --model idm --step "$step" --stimulus "$stimulus"
  done
done
python scripts/verify_pulse.py
python scripts/verify_waves.py
python scripts/validation/ring.py
python scripts/validation/ring_gap.py
```

The [ring benchmark documentation](scripts/validation/README.md) gives the field-data provenance, use restrictions, vehicle initialization, speed estimator, calibration grid and held-out trial. The original human recordings are fetched from their authors and stay outside version control. Only aggregate human measurements are redistributed. The separate [space–time plot](paper/ring.png) shows simulated trajectories.

## Crash frequency and conflict surrogates

The [safety protocol](SAFETY_PROTOCOL.md) defines modeled collision events per million vehicle-km and thresholded rear-end time-to-collision episodes per 1,000 eligible following hours. It separates these virtual outcomes from independently observed, all-hours injury crashes in Luxembourg canton and geocoded fatal cases inside Luxembourg city. At original simulated demand the three targets gave 58, 5 and 2 sustained encounters at TTC ≤1.5 s in 5.30, 4.80 and 5.00 eligible following hours, and 0, 1 and 1 citywide collision notifications. [Counts and denominators](results/highres/safety/cells.csv). The [field comparison](results/safety/README.md) includes the hourly denominator, exact Poisson intervals and a two-year forecast check. Neither the official records nor the simulations alone estimate how a gap policy changes real crashes.

```sh
python scripts/analyze_safety.py --self-test
python scripts/analyze_safety.py --study krauss
# Use the nine original-demand cases for the published IDM panel and safety tables.
mkdir -p work/original-demand
for run in "$PWD"/results/highres/runs/load1_tau*_seed*; do
  ln -sfn "$run" work/original-demand/
done
python scripts/analyze_panel.py --runs work/original-demand --output work/replayed-panel
python scripts/analyze_safety.py --study idm --runs work/original-demand --output work/replayed-safety
```

The panel and safety commands read the archived original-demand runs. To check independently replayed runs, use `"$PWD"/work/replay/load1_tau*_seed*` in the loop. Compare the resulting CSVs with `results/highres/panel/` and `results/highres/safety/`.

See [the external freeway replay protocol](scripts/validation/ngsim-protocol.md), [the EIDM comparison](scripts/validation/eidm-protocol.md), and [the independent government traffic counters](scripts/validation/PCH.md) for additional behavioral and geographic checks.

## Where to find the evidence

| Files | Meaning |
| --- | --- |
| `results/highres/runs/*/{bins.csv,gates.csv,metadata.json}` | High-resolution city observations and whole-run diagnostics. Bin labels are seconds after midnight. Gates count all lanes. Trips and buses each count once per destination arrival. |
| `results/highres/derived/` | One row per run, seed means, paired contrasts, time profiles, common-seed load response and highest measured throughput across the grid. |
| `results/highres/panel/`, `results/highres/safety/` | Following gaps, braking, collision notifications and TTC episodes for the nine original-demand IDM runs. Probe coverage varies with traffic, entry delay, leader visibility and the end time. |
| `results/runs/`, `results/derived/` | Same city outcomes for the initial Krauß comparison. Its supplementary edge-based distance estimate may count a vehicle overlapping two reporting edges. Primary vehicle-km integrates citywide motion once per timestep. |
| `results/pulse/`, `results/pulse_idm/`, `results/waves/` | Paired leader/control speed traces, follower-rank responses and diagnostics on an uninterrupted lane. |
| `results/validation/` | Measured human and simulated ring statistics, all 35 training-grid candidates, held-out evaluation and the fixed-density gap intervention. |
| `literature/` | Evidence synthesis, dated Crossref discovery records, and machine-readable curated references. The search script records query terms and date limits. |
| `inputs/lust.sha256`, `config/` | Input hashes, selected observation edges and expected city cases. |

To regenerate the figures, run `scripts/analyze.py`, `scripts/plot_network.py`, `scripts/plot_pulse.py`, `scripts/plot_wave.py`, and `scripts/validation/plot_ring.py` with Python. The PDF renderer uses Python-Markdown 3.5.2, WeasyPrint 61.1, pydyf 0.9.0, system Pango libraries and the Liberation Serif and DejaVu Sans fonts. Run `python scripts/render_paper.py` for the paper and add `--review` for the literature review.

## Check the 10 Hz motorway observations against traffic counters

Two additional full-city replays recorded the monitored merge and two independent government traffic-counting locations. Both replays matched their primary city arrivals in every five-minute interval. The 1.0 s baseline put 2,034 vehicles/h through A1 Kirchberg against an observed 2016 median of 6,988, and 361 through N5 Helfent against a 2017 median of 1,090. These absolute discrepancies limit transfer to real traffic. [Field measurements](results/validation/pch/comparison.csv) · [Motorway observations](results/highres/corridor) · [Speed map](paper/corridor-idm.png)

```sh
python scripts/idm_corridor.py --jobs 2
python scripts/plot_corridor.py --highres
python scripts/validation/compare_pch.py
```

## Supplemental motorway replay

The initial 0.5 s model also has a spatial audit at the prespecified motorway merge. Its two replayed cases match the citywide destination counts of the corresponding production cases. Only the three connected mainline edges around this merge contribute to the map. FCD speed observations every two seconds are pooled into ten-second by 100-metre cells across all lanes, with empty cells left blank. In the 2.0 s case a queue front moved upstream toward the merge late in the hour. A queue front can arise from downstream spillback and does not by itself establish driver-to-driver amplification. [Motorway space–time plot](paper/corridor.png)

```sh
python scripts/corridor.py --jobs 2
python scripts/plot_corridor.py
```

## Sources

The city network, fixed DUE routes, bus service and signal programs come from the [pinned LuST revision](https://github.com/lcodeca/LuSTScenario/tree/5edb7ecb9ad196c39172b6eb95d19ed789f4b1a6). LuST is available under its [original MIT license](inputs/LuST-LICENSE.md). The map derives from its road network. The [LuST authors’ evaluation](https://orbilu.uni.lu/handle/10993/28678), [SUMO model documentation](https://sumo.dlr.de/docs/Car-Following-Models.html) and [field data source](https://mathematical-society-of-traffic-flow.github.io/) document the underlying tools and observations.
