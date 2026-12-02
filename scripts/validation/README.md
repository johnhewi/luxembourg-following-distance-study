# External ring-road benchmark

This check uses the two outdoor experiments archived by the Mathematical Society of Traffic Flow. Drivers started in motion on a 230 m ring. Case 1 has 22 cars and 250 s of observations. Case 2 has 23 cars and 500 s. The papers report the experiments and explain how trajectories were obtained. [Sugiyama et al. (2008)](https://doi.org/10.1088/1367-2630/10/3/033001) · [Nakayama et al. (2009)](https://doi.org/10.1088/1367-2630/11/8/083025) · [Authors’ data page](https://mathematical-society-of-traffic-flow.github.io/)

Run from the repository root after installing Eclipse SUMO 1.24.0 and downloading LuST with `python scripts/fetch.py`.

```sh
python -m pip install numpy==1.26.4
python scripts/validation/ring.py
```

The archive's header permits research and noncommercial use and prohibits redistribution. The script fetches the original zip from the authors' repository at commit `6727d15d2dcdacefe41685e5ace24a2dfcb28727` and checks SHA-256. The two raw trajectory files stay in the ignored data directory. Each file lists position in metres and time in seconds by tracked vehicle. A camera sample arrives approximately every 1/3 s.

**Matching the experiment.** SUMO uses four single-lane edges of 57.5 m with priority-free connections and no turn-speed limit. Each car starts at its observed position with its first second's mean speed. Insertion checks are bypassed for this simultaneous initialization. There is no lead car, induced brake event or speed controller. Measured initial positions and speeds allow natural variability to seed the model. Vehicles keep the LuST passenger1 body length, standstill gap and desired-speed variability. The model assigns headways around 1.0 s by the same fixed ID-hash rule used for the pulse test. These individual driver characteristics were unobserved in the field experiment. Both cases use a common 0.1 s simulation step. Free desired speed on the unconstrained ring is about 33.33 m/s times the driver's speed factor.

**Measuring waves.** Both sources use positions on the ring unwrapped along the direction of traffic. At each analysis time, speed is the longitudinal displacement from 0.5 s before to 0.5 s after. Positions are linearly interpolated between observations. Comparison times are 0.1 s apart across the final 90 s, trimming 0.5 s at both ends. The primary amplitude is the mean of each driver's temporal speed standard deviation. The 5th and 95th percentiles pool speeds over cars and times. The first 60 s are a separate reference period.

For direction and propagation speed, each vehicle gets a weight equal to its speed deficit below the instantaneous fleet mean, bounded below by zero. The weighted circular centroid indicates the position of the slow cluster. Regressing its unwrapped position on time gives wave speed in km/h. Negative values mean upstream movement. Coherence is the median magnitude of the normalized weighted circular resultant, bounded by zero and one. A narrow, single slow cluster gives high coherence. A statistical wave speed for an almost uniform fleet has little physical meaning.

**Prespecified test.** A model run passes when its final-window speed SD and wave speed each agree with their field estimates to within 30%, the 5th-percentile speed is at most 2 m/s, the 95th is at least 5 m/s, median coherence is at least 0.35, and there are zero collisions and teleports. The tolerances are choices for this study. Three locked seeds check run variability. Mean speed, coherence, fitted slope R² and startup speed variability are available for interpreting failures.

**Fit and independent check.** The first comparison uses the LuST Krauß model and an IDM with literature-based acceleration and comfortable deceleration, 0.73 and 1.67 m/s². A second-stage fit uses only Case 1. At seed 11, it crosses seven acceleration values (0.4, 0.6, 0.73, 1.0, 1.3, 1.6, 2.0 m/s²) with five comfortable decelerations (0.75, 1.0, 1.67, 2.5, 3.5 m/s²). Eligible candidates have stop/go motion, an upstream coherent wave and zero collisions and teleports. The objective is the sum of squared relative errors for mean speed, speed SD and wave speed. The script then evaluates the selected parameters and the original IDM in Case 2 with identical rules and three seeds. No Case 2 outcomes enter the fit.

For each comparison, CSV files under `results/validation` contain the field statistics and every trial, including failed model comparisons. Sensitivity to car length, driver composition and desired headway remains unresolved. Agreement on a small, dense ring can support an interpretation of modeled waves only under those conditions.
