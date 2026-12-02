# Severe short-gap sensitivity in the original-demand city

The primary results motivated this retrospective extension. Desired gaps centered at 1.0 s produced few observed subsecond gaps among moving probe observations. Before evaluating a more severe simulated preference, fix one additional original-demand, seed-11 city run at center 0.5 s, with the original ID assignments to 0.3, 0.5 and 0.7 s. All simulation settings, probe enrollment, rush-hour window, routes, signals, bus settings and integration cadence follow the 10 Hz city experiment. Compare this one new run with the completed original-demand runs for seed 11 at 1.0, 1.5 and 2.0 s. The intervention and special table are exploratory. No additional field calibration is used.

Report vehicle arrivals, production, end backlogs and simulator diagnostics for all four settings. For realized gaps use bumper clearance divided by follower speed among panel samples at speeds of at least 5 m/s. Count subsecond samples as a fraction of all moving samples, including those with no recorded leader in the denominator, following the primary panel analysis. Also compute equal-driver means within the identical subset of enrolled IDs with at least ten seconds of moving, observed-leader exposure at all four settings. Include longitudinal time-to-collision surrogate episodes with the established lane-continuity, speed and consecutive-sample definitions. Source demand proportions and counts remain separately available from the primary analysis.

Reproduce from the root after fetching the pinned city and generating the three seed-11 reference runs.

```sh
python scripts/run_idm_city.py --loads 1 --taus 0.5 --seeds 11 --work work/idm-short-gap --output results/highres/short-gap
python scripts/analyze_short_gap.py
```
