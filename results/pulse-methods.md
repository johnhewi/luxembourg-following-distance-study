# One-lane disturbance experiments

The two matched arms have the same seed, vehicle positions, speed preferences and half-second histories through 90 s. The leader follows a prescribed speed in the perturbed arm and cruises in its control. Each platoon has one leader and 16 followers on a straight 10 km lane limited to 33.33 m/s. Every follower has the LuST passenger1 geometry and a fixed individual time-gap offset. Across followers, eight fall 0.2 s below the treatment center, four are at the center, and four are 0.2 s above it. The actual follower means are 0.95, 1.45 and 1.95 s. We initialized each net gap at standstill clearance plus cruise speed times individual desired time gap. The SUMO insertion checks are disabled only to permit simultaneous placement at these prescribed positions. Observed separations can evolve during warm-up.

**Model parameters.** The Krauß runs retain passenger1 acceleration 2.6 m/s², comfortable braking 4.5 m/s², length 5 m, standstill gap 1.5 m, speed deviation 0.1 and stochastic imperfection 0.5. The supplemental IDM uses acceleration 0.73 m/s², comfortable braking 1.67 m/s² and exponent 4 from Treiber et al. The vehicle geometry, speed-factor distribution and assigned headways are shared with Krauß. IDM has its own deterministic following rule. Its internal step is the smaller of 0.25 s and the global step. The two laws therefore compare distinct behavioral parameterizations. [IDM source](https://doi.org/10.1103/PhysRevE.62.1805)

**Brief slowing.** Starting at time 90 s, the leader slows from 20 to 16 m/s over four seconds, holds 16 m/s for three seconds, and returns to 20 m/s over four seconds. The arms run until 210 s. For each follower, *peak deficit* is the maximum of control speed minus perturbed speed after 90 s. *Extra deceleration* is the maximum increase in that difference per second, measured between successive steps. A positive value means the perturbed driver braked harder or accelerated less than its twin. Peak lags use the first time each rank reaches its maximum deficit, relative to the leader first reaching 16 m/s at 94 s. Only the leader's trajectory is imposed. The isolated pulse changes speed by 4 m/s and decelerates at 1 m/s².

**Periodic slowing.** The matched 10 m/s arms undergo six complete 60 s cycles starting at 90 s with an imposed 2 m/s sinusoidal amplitude. The mean Fourier amplitude of speed at that frequency is estimated at each rank from matched differences over the last three cycles, then divided by the leader amplitude. Both models can respond differently to different disturbances. This experiment also changes initial vehicle density as desired gaps change. The high-rate protocol was fixed before these runs. [High-rate design](../WAVE_PROTOCOL.md)

From the repository root, using the pinned SUMO installation, the complete runs and checks are:

```sh
python scripts/run_pulse.py --model krauss
python scripts/run_pulse.py --model idm
for mode in pulse wave; do
  for step in 0.1 0.05; do
    python scripts/run_waves.py --stimulus "$mode" --step "$step"
  done
done
python scripts/verify_pulse.py
python scripts/verify_waves.py
python scripts/plot_pulse.py
python scripts/plot_wave.py
```

The verification commands require only Python and the committed observations. The plotting commands use the pinned plotting requirements. Data for the half-second runs are in `results/pulse/` (Krauß) and `results/pulse_idm/` (IDM). The higher-rate IDM results in `results/waves/` include one compressed full trajectory per seed and gap pair, seven to eight significant decimal places, arm-level vehicle diagnostics, and rank-wise responses. The scripts use exact internal speeds for the summary tables, so verification allows for rounding in the archived trajectories. All checks test that 17 vehicles remain through the observation and that no collisions, teleports, or arrivals occur.
