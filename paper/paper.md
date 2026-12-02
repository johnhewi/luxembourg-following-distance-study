# Can extra following distance pay for itself in city traffic?

*Braking waves, trip completions and road capacity in the Luxembourg morning peak*

## Abstract

A driver who leaves extra room can absorb a slowdown before it reaches the next car. The extra room also reduces the number of vehicles that can occupy a moving lane. We tested these competing effects in Eclipse SUMO using a Luxembourg demand schedule with 25,510 peak-hour departures, and examined the driver model separately on an uninterrupted lane and a closed circuit. In a 22-car circuit at fixed density, increasing the target time gap from 1.0 to 1.5 s reduced the vehicle-time spent nearly stopped from 48.7% to 21.6%, with nearly identical mean circulation. A 2.0 s target eliminated near-stops in the measurement window but reduced circulation by 21%. The model produced upstream-moving jams and amplified an imposed periodic disturbance. It overstated how long real drivers spent near a stop in two recorded circuit trials. <!-- city-abstract-start -->At original city demand, the 10 Hz model averaged 11,461 destination completions at 1.0 s and 10,051 at 2.0 s (-12.3%, three paired seeds). Network distance driven changed by -9.5%. Across three completed demand levels at a common seed, the highest observed hourly trip counts were 13,644 at 1.0 s and 11,393 at 2.0 s.<!-- city-abstract-end --> At two Luxembourg counters, the 1.0 s model carried 67–71% fewer vehicles than the comparable observed morning medians.

## Two predictions

If tight following makes each driver brake harder than the last, a small speed change can become a stop-and-go wave. Some larger gaps might interrupt this process. But at speed *v*, a vehicle of length *L* with standstill clearance *g* and time-gap preference *τ* occupies roughly *L + g + vτ* metres in equilibrium. An extra 0.5 s at 50 km/h costs about 6.9 m per vehicle. Even a wave-free stream can have a low discharge rate at this spacing. We test whether longer gaps damp the waves and, separately, whether the city completes more trips. [Car-following stability theory](https://doi.org/10.1287/opre.7.1.86) · [SUMO capacity model](https://sumo.dlr.de/docs/Simulation/RoadCapacity.html)

Human convoy experiments in Hefei document growth in speed variability along a platoon. A particularly relevant comparison found greater acceleration variability when drivers were instructed to follow closely, while the two experiments’ rank-dependent patterns of speed variability were statistically indistinguishable. In a separate human-in-the-loop experiment, drivers who actively varied their buffer behind an oscillating leader drove more smoothly. A driver instructed to maintain momentum can act differently from a driver instructed to maintain a larger minimum gap. The present city intervention changes the latter. [Jiang et al., 2014](https://doi.org/10.1371/journal.pone.0094351) · [Zheng et al., 2023](https://doi.org/10.1080/21680566.2022.2123866) · [Lucas-Alba et al., 2020](https://doi.org/10.1016/j.trf.2020.09.011)

<div class="page"></div>

## City, traffic and intervention

We used Eclipse SUMO 1.24.0 and the fixed-route, fixed-signal Luxembourg SUMO Traffic (LuST) scenario. Its network file contains 5,779 directed external edges, 1,568 lane-km, 201 signal controllers and 561 bus stops. It includes 26 ramp-to-motorway and 28 motorway-to-ramp directed edge connections. The source authors evaluated the historical traffic demand. Their validation does not establish the response of modern Luxembourg drivers to this intervention. [LuST evaluation](https://orbilu.uni.lu/handle/10993/28678) · [Pinned scenario](https://github.com/lcodeca/LuSTScenario/tree/5edb7ecb9ad196c39172b6eb95d19ed789f4b1a6) · [Eclipse SUMO](https://doi.org/10.1109/ITSC.2018.8569938)

![City network and two observation sites](network.png)

<p class="caption"><b>Figure 1.</b> All runs use the full network. The two monitoring sites were selected from assigned routes before examining throughput results.</p>

The source schedules 24,028 private vehicles and 128 buses from 07:00 to 08:00. The next hour has the most departures in the 24-hour file, with 25,382 private vehicles and 128 buses. All city simulations start empty at 07:00, use one hour for warm-up, and measure outcomes from 08:00 up to 09:00. Local and through routes, bus service and traffic signals are fixed. A deterministic hash of each private vehicle’s ID assigns a persistent offset of −0.2, 0 or +0.2 s about a fleet target of 1.0, 1.5 or 2.0 s. At the original demand, the respective peak groups contain 8,434, 8,386 and 8,562 private trips, and the mean preference is 0.001 s above its target. The assigned gap changes for each individual by the specified treatment difference. Actual clearances vary with speed and traffic. This intervention shifts every private driver’s preference together. It estimates the effect of a change across the fleet. A single driver choosing to leave more room in otherwise unchanged traffic could have a different effect.

The initial comparison used the default Krauß law at 0.5 s steps. The main model uses the IDM at 0.1 s steps, with private-car acceleration 0.73 m/s², comfortable deceleration 1.67 m/s² and free-flow exponent 4, following a published reference parameterization. SUMO advances the traffic and permits a fresh driving decision every 0.1 s. The main simulations use the default decision interval and do not impose individual human perception delays. A target gap of 1 s describes desired clearance, independently of how often the driver reacts. The six LuST private types retain their lengths (4.5–7.0 m), standstill clearances (1.0–2.5 m) and speed parameters. Buses retain their baseline driver law. Matched time-gap contrasts within each driver model isolate the intervention. Switching models also changes acceleration and braking behavior. [Treiber et al., 2000](https://doi.org/10.1103/PhysRevE.62.1805) · [SUMO car-following models](https://sumo.dlr.de/docs/Car-Following-Models/index.html#reaction-time)

<div class="page"></div>

## Does a small slowdown grow?

We first checked whether the simulator could recreate the mechanism of interest. A lead vehicle on a single lane made an identical maneuver in front of 16 followers across three seeds. The paired control kept the lead speed constant. Subtracting control speeds from perturbed speeds isolates the imposed disturbance. Within each gap treatment we used the same initial state and seed in both arms. At a common cruising speed, the longer-gap platoons initially occupied more road. The ring experiment below holds road space fixed.

In the initial pulse, the leader slowed from 20 to 16 m/s, held the lower speed briefly, then recovered. For Krauß, the mean maximum speed deficit at follower 16 was 1.84, 1.06 and 0.80 m/s as the target increased. Even the shortest-gap platoon attenuated this pulse. We therefore selected a second driver law based on a specified qualification test before examining its Luxembourg trip counts. Under the IDM we tested the same transient and a leader traveling at 10 m/s with sinusoidal speed fluctuations of amplitude 2 m/s and period 60 s. We measured the latter's amplitude at the forcing frequency over the last three cycles. A ratio above one indicates amplification of that frequency between the leader and the specified follower. [Finite-platoon stability analysis](https://doi.org/10.1016/j.trb.2020.10.004)

![Speed disturbances along the high-resolution platoon](wave.png)

<p class="caption"><b>Figure 2.</b> Leader and follower response to repeated speed changes. The gains compare like frequencies. The isolated pulse measures a different property of the same model.</p>

| Target gap | Follower 16, transient peak gain | Follower 16, periodic gain at 10 Hz | Periodic gain at 20 Hz |
| --- | ---: | ---: | ---: |
| 1.0 s | 0.739 | 1.402 | 1.406 |
| 1.5 s | 0.522 | 1.403 | 1.408 |
| 2.0 s | 0.383 | 1.331 | 1.336 |

The same model attenuated the brief pulse and amplified the slower oscillation. The periodic gain fell modestly at 2.0 s and changed little between 1.0 and 1.5 s. Repeating the experiment at 20 Hz preserved those results. Higher sampling alone cannot explain the comparison with the initial model because the following law also changed. Acceleration and speed give different answers here as well. The largest extra deceleration at follower 16 in the periodic test averaged 0.366, 0.398 and 0.376 m/s², against 0.209 m/s² at the leader. All 72 high-resolution pulse and periodic arms retained every vehicle with zero collisions or teleports.

<div class="page"></div>

## A closed road at fixed density

We used published trajectories of 22 and 23 human-driven cars on a 230 m circuit to check the size and movement of a phantom jam. Each modeled car began at its observed position with its initial speed estimated from the recording. There were no junction controls, overtaking or imposed lead-car braking. The empirical positions were sampled at about 3 Hz. For both the recordings and the 10 Hz simulations, speed was estimated from displacement over a centered one-second interval. Measurements used the final 90 s with endpoint trimming. The wave-speed estimate tracks the circular centroid of the slow vehicles. Negative speed means that the slow cluster travels opposite to the cars. The modeled driver's gap, length and acceleration were unobserved for each human participant. [Sugiyama et al., 2008](https://doi.org/10.1088/1367-2630/10/3/033001) · [Nakayama et al., 2009](https://doi.org/10.1088/1367-2630/11/8/083025)

| 22-car circuit | Vehicle-time below 1 m/s | Mean within-driver speed SD | Circulation |
| --- | ---: | ---: | ---: |
| Human recording | 7.2% | 2.96 m/s | 2,082 veh/h |
| IDM, 1.0 s | 48.7% | 2.89 m/s | 880 veh/h |
| IDM, 1.5 s | 21.6% | 1.45 m/s | 879 veh/h |
| IDM, 2.0 s | 0.0% | 0.30 m/s | 692 veh/h |

Circulation is the vehicle count times mean speed divided by circuit length. The human participants’ preferred gaps are unknown. The simulator alone permits a controlled gap comparison at identical vehicle count, road length and starting positions. The 1.5 s setting roughly halved near-stop time with little change in flow. At 2.0 s cars moved at a nearly uniform lower speed. The 23-car ring gave the same qualitative result, with near-stop time falling from 53.2% to 28.0% to 0%, and circulation of 815, 815 and 644 veh/h. The measured human circulation there was 1,738 veh/h.

![Modeled traffic waves at two time gaps](ring.png)

<p class="caption"><b>Figure 3.</b> Simulated 22-car circuit with identical road length, car count and starting positions. Compare the passage of the slow cluster across positions with the speed of the smoother traffic.</p>

<div class="page"></div>

## Where the simulator misses human traffic

The canonical IDM recreated stop-and-go motion on the 22-car circuit but sent the wave backward at 13.9 km/h, compared with 23.1 km/h in the recording. Mean speed was 2.56 m/s, well below the observed 6.05 m/s. The initial Krauß behavioral law, tested here at 0.1 s for the ring comparison, settled to almost uniform speed. Its final speed SD was about 0.014 m/s. Thus a fine numerical time step and this real road geometry were insufficient on their own to reproduce the human experiment.

We set a quantitative criterion for the IDM before evaluating the field comparison. The model had to reproduce a developed stop-and-go range, coherent upstream propagation, and both the speed SD and wave speed within 30% of the measurements, with zero collisions or teleports. It failed that joint criterion. A fit over 35 acceleration/deceleration combinations on the first ring selected 1.3/2.5 m/s². On the unseen 23-car case its wave traveled 37% too fast in magnitude. Each seed had one collision at initialization because the smallest spacing between recorded positions was 4.75 m and the modeled cars were 5.0 m long. The nominal IDM also failed the joint criterion on that second case. We retained the literature-based parameters for the city intervention. The paper treats them as a mechanism test with known quantitative errors. [External benchmark protocol and replication](../scripts/validation/README.md)

We also evaluated a more elaborate Extended Intelligent Driver Model (EIDM) with perception and anticipation features on both recorded circuits. This retrospective check used LuST passenger-car acceleration and braking, with an IDM control using the same parameters. In the 22-car case its final speed SD was 0.27 m/s compared with 2.96 m/s in the recording. In the 23-car case it was 0.24 versus 2.07 m/s. The wave-speed slope alone looked more plausible in the first case even though the oscillation was much too small. Extra behavioral detail did not improve the joint validation under these parameters. [EIDM model study](https://eclipse.dev/sumo/documents/2020/SUMO2020_paper_28.pdf)

We also held the physics and recording at 10 Hz while allowing IDM drivers on the circuits to update decisions every 0.1, 0.5 or 1.0 s. All three arms used the same ballistic integration method. With 22 cars, circulation fell from 843 to 810 to 778 veh/h as decisions became less frequent. Near-stop time was 52%, 54% and 44%, compared with 7.2% in the recording. Two simulated collisions occurred in the 1.0 s decision arm. The 23-car trial also remained much too slow. A slower decision clock changed the traffic but did not repair the model’s excess stopping. [Decision-interval protocol](../scripts/validation/reaction-protocol.md) · [Ring sensitivity measurements](../results/validation/ring_reaction.csv)

An independent replay used 24 recorded passenger-car pairs from the US-101 and I-80 freeways. We chose 12 followers per site by a fixed hash among continuous same-lane, same-leader segments and forced the recorded leader's trajectory for 30 s using measured vehicle lengths. At a common 1.0 s preference, the city IDM gave the smallest mean episode errors for both speed and gap among four configurations. Speed RMSE averaged 0.745 m/s on US-101 and 0.692 m/s on I-80. Net-gap RMSE was 3.50 and 5.02 m. This is evidence about ordinary following behind an observed leader. The field drivers’ preferred gaps were unknown, and this test did not assign a gap policy or generate an endogenous jam. [US DOT NGSIM records](https://data.transportation.gov/d/8ect-6jqj) · [Episode selection and scoring](../scripts/validation/ngsim-protocol.md)

<div class="page"></div>

## Measuring the city effect and checking field volumes

The primary endpoint counts vehicles reaching their destinations during 08:00–09:00, including trips underway at 08:00. Network production integrates the speed of all moving and halted vehicles over time. Vehicles dwelling at scheduled stops contribute zero distance. The network-wide speed and vehicle count are sampled every 0.1 s in the main experiment. A trip ending after 09:00 contributes its peak-hour movement to production. A bus counts once. We also measure vehicles waiting to enter, vehicles already inside, halted vehicles, collision events and teleports. Every five-minute bin must reconcile the number scheduled with actual entries and the change in entry queue, and actual entries with endings and the change in on-road accumulation. [SUMO summary definitions](https://sumo.dlr.de/docs/Simulation/Output/Summary.html) · [Network production and trip completion](https://escholarship.org/uc/item/1b07t4q7)

We measure the gap effect at 1.0× demand with three matched seeds (11, 22, 33) and use 0.75× and 1.25× demand as load probes across the three gaps at seed 11. After reviewing entry queues and the first 45 minutes at original demand, but before inspecting either probe, we added an exploratory 0.50× load to help bracket a peak below the original demand. An independent hash selects the private trips to remove or duplicate. Extra departures follow the original within the same five-minute bin. Bus timetables stay fixed. For comparisons across loads, use only seed 11 so each point has the same seed. The maximum observed hourly completion rate on that grid is conditional on the city, demand profile, available loads and observation horizon. A rising or falling endpoint leaves the location of a peak unbracketed. The simulation permits unlimited insertion delay, disables gridlock teleports, reports collisions without removing vehicles, and retains LuST’s 20-second junction-blocker setting. The inherited signal programs produce a conflicting-green warning at junction −30132.

For an independent volume check, we placed six lane counters at each of two government traffic-counting stations, on the A1 at Kirchberg and the N5 at Helfent. We registered their locations and the calendar rule before inspecting volumes. We compare two-way totals for 08:00–09:00 against October weekdays in 2016 and 2017. A short roadway section around the primary motorway merge also records all vehicles at 10 Hz. [Station placement and calendar protocol](../scripts/validation/PCH.md)

| Counter, both directions | Median observed vehicles/h (range) | 1.0 s model | 2.0 s model |
| --- | ---: | ---: | ---: |
| A1 Kirchberg, 2016, 7 days | 6,988 (6,537–7,266) | 2,034 | 1,461 |
| A1 Kirchberg, 2017, 9 days | 7,076 (5,842–7,400) | 2,034 | 1,461 |
| N5 Helfent, 2017, 9 days | 1,090 (1,026–1,142) | 361 | 357 |

Both modeled settings fell below every comparable observed day. No qualifying N5 observations were available for 2016. These two cross-sections reveal a substantial error in absolute flow. They cannot identify whether the main source is route assignment, vehicle mix, upstream congestion or modeled driving. Scaling up the simulated counts by a fixed factor would leave those mechanisms unresolved. [Official traffic counts and comparison table](../results/validation/pch/comparison.csv)

<div class="page"></div>

## Rush-hour results

The initial comparison completed 21,937, 19,331 and 16,923 trips for 1.0, 1.5 and 2.0 s respectively under the original demand and seed 11. Production fell from 201,711 through 185,362 to 165,953 vehicle-km. At 09:00, 3,337, 4,826 and 5,191 vehicles were waiting to enter. A fresh simulation using independently downloaded inputs reproduced the baseline bin and gate CSVs byte for byte. The original multiseed, heavy-load Krauß sweep was superseded after the braking-wave question arose. Only these three completed cases are included.

<!-- city-results-start -->

### Replicated city result

The table gives the three-seed means at the original demand of 25,510 scheduled peak-hour departures. A vehicle waiting to enter has reached its scheduled departure time and is still outside the network.

| Target | Completed trips | Vehicle-km | On road at 08:00 | On road at 09:00 | Waiting to enter at 09:00 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1.0 s | 11,461 | 119,048 | 8,899 | 15,948 | 10,132 |
| 1.5 s | 10,589 | 110,794 | 8,964 | 16,517 | 11,038 |
| 2.0 s | 10,051 | 107,681 | 9,109 | 17,016 | 11,659 |

At 2.0 s the city completed 1,410 fewer trips per hour than at 1.0 s (-12.3%). The paired changes for seeds 11, 22 and 33 were -1,677, -1,245, -1,308 trips. Distance driven changed by -9.5%, counting trips still underway when measurement ended. For the smaller change from 1.0 to 1.5 s, the three paired trip-count changes were -1,891, +376, -1,101. Three seeds show the size and variation of these model effects under one demand schedule.

The busy motorway merge averaged 1,488 and 1,227 downstream crossings at 1.0 and 2.0 s. The monitored signal approach averaged 68 and 290. Vehicles can enter the network directly at the upstream end of that approach, so both entry delays and downstream service affect its count.

### Completed demand comparisons

Each comparison in this table uses the same simulation seed (11). The first column gives the private-vehicle demand multiplier and the resulting total departures scheduled from 08:00 to 09:00, including buses.

| Offered load (scheduled vehicles) | Trips at 1.0 s | Trips at 1.5 s | Trips at 2.0 s |
| --- | ---: | ---: | ---: |
| 0.50× (12,779) | 12,261 | 11,397 | 10,970 |
| 0.75× (19,177) | 13,644 | 12,015 | 11,393 |
| 1.00× (25,510) | 11,315 | 9,424 | 9,638 |

The highest hourly completion counts observed for each preference were 13,644 trips at 0.75× demand for the 1.0 s target, 12,015 trips at 0.75× demand for the 1.5 s target, 11,393 trips at 0.75× demand for the 2.0 s target. At 1.0 s the numbers waiting to enter at 09:00 were 947, 3,589, 10,373, in order of increasing load. Counts of completed trips include vehicles that entered before 08:00. Changing demand during warm-up also changes the queue inherited at 08:00. The study stopped after the field-volume comparison. Three 1.25× demand runs and a separate exploratory 0.5 s preferred-gap run ended before completing the hour. The highest observed count among the three completed loads estimates throughput over this limited set of scenarios. Sustainable city capacity remains unresolved.

<!-- city-results-end -->

<div class="page"></div>

## Did drivers actually leave more room?

We selected 54 private trips by vehicle ID before simulation. In seeds 11, 22 and 33, respectively, 24, 24 and 22 of those drivers had at least ten seconds of motion at 5 m/s or faster with a measured leader in every gap treatment. For each driver we divided bumper spacing by speed and took the median over frames with a measured leader. Giving each matched driver equal weight within a seed, then averaging seeds, gave median clearances of 4.29, 4.69 and 5.03 s at targets of 1.0, 1.5 and 2.0 s. A target is what the driver aims for when constrained by a leader. Many vehicles on this network have room to exceed it.

The share of moving time with a leader less than two seconds away fell from 13.77% to 4.22% to 0.82%. Subsecond clearances accounted for 0.54%, 0.21% and 0.10% of moving time in the matched panel. Thus even the shortest primary preference gave limited exposure to severe tailgating. At the two extreme targets, roughly 42% and 43% of moving observations had no measured leader within 150 m. Those observations remained in the denominator. RMS acceleration also declined, from 0.506 to 0.495 to 0.488 m/s². These values describe the observed, matched drivers. Delayed entry and unfinished trips affect which drivers supply measurements. [Driver-level and matched results](../results/highres/panel/matched_runs.csv)

At the monitored motorway merge, we replayed both extreme primary settings at seed 11 and recorded every vehicle on three connected edges. Each replay reproduced all twelve five-minute city arrival counts. Only 2 of 114,881 occupied space–time cells at 1.0 s and 5 of 99,250 at 2.0 s had mean speed below 5 km/h. Most observed traffic here continued moving even as queues grew elsewhere in the city. This local observation cannot attribute the citywide throughput change to braking waves. [Corridor counts and trajectories](../results/highres/corridor)

![Motorway speeds by time and position in the 10 Hz city run](corridor-idm.png)

<p class="caption"><b>Motorway merge, original demand, seed 11.</b> Each observed cell averages speed over 1 s and 50 m. Position increases downstream, and zero marks the merge. Grey means that no vehicle was observed there. In the 2.0 s case the upstream section was empty for roughly the last quarter hour.</p>

<div class="page"></div>

## How often do crashes or conflicts occur?

We distinguish three outcomes with different units and coverage. The first is a count of simulator collision notifications across the complete city, divided by the vehicle-km driven in the same hour. A notification follows the model's own gap tolerance. This configuration uses the default setting with junction-overlap checks disabled. The warning setting leaves the vehicles in traffic. An incident that closes a real lane for an hour would have a capacity effect missing from this configuration. In the initial Krauß comparison, there was exactly one notification in each gap setting. The resulting 4.96, 5.39 and 6.03 events per million vehicle-km differ because mileage differed, and provide little evidence of a safety trend. [SUMO safety documentation](https://sumo.dlr.de/docs/Simulation/Safety.html)

The second is a rear-end conflict surrogate in the 10 Hz panel. For a follower closing on a leader, time to collision (TTC) is the bumper gap divided by the positive closing speed, holding both current velocities constant. We count a sustained encounter at TTC ≤1.5 s, with a 1.0 s sensitivity test. Three consecutive observations are required, and an encounter rearms after ten above threshold. A change in leader or lane resets the detector. We report absolute counts and events per 1,000 eligible vehicle-following hours. The same detector found zero qualifying encounters in 0.184 eligible hours of selected human freeway trajectories. That small field sample cannot validate a rare-event rate. Surrogate conflicts require an independently calibrated relationship with observed crashes before scaling them to annual injury counts. [FHWA validation study](https://www.fhwa.dot.gov/publications/research/safety/08051/06.cfm) · [Zhuo and Zhu, 2026](https://doi.org/10.1016/j.aap.2026.108439)

At original demand, the 10 Hz city runs logged **0, 1 and 1 collision notifications** across three seeds at the 1.0, 1.5 and 2.0 s targets, over 357,143, 332,382 and 323,042 vehicle-km. Using all eligible drivers in the preselected panels, we counted **58, 5 and 2 sustained encounters at TTC ≤1.5 s**, in 5.30, 4.80 and 5.00 eligible following hours (10.95, 1.04 and 0.40 encounters/hour). Every seed saw fewer such encounters at 2.0 s. The stricter 1.0 s threshold yielded only 4, 4 and 1 events. Drivers had fewer modeled close approaches. Virtual collisions were too sparse to establish a trend. [Counts and exposure by setting](../results/highres/safety/cells.csv)

The third is a descriptive model of *real* crash frequency. We estimated a constant Poisson rate from official counts and calendar exposure. Luxembourg **canton** had 2,307 reported injury or fatal crashes during 2015–2024, or 230.7/year (exact 95% interval 221.4–240.3 under that model). A rate fitted to 2015–2022 predicted 227.6 per year. The next two observed counts were 237 and 249. In the smaller Luxembourg **city commune**, seven fatal crashes retained by the national investigative agency fell within the official boundary during 2018–2024, or 1.00/year (0.40–2.06). None occurred during the 1,827 weekday 08:00–09:00 hours. The two-sided 95% upper bound was 0.00202 per such hour. The agency's investigation series covers a subset of nationally recorded fatal crashes. These locations and reporting definitions differ from the whole LuST network.

Calendar exposure measures how often events were recorded. Traffic volume, reporting practices and the pandemic period can change the underlying risk over time. The available series do not jointly identify driver headways, crashes, and vehicle-distance exposure on the simulated network in the peak hour. Consequently the empirical model cannot estimate a change in real annual crashes caused by changing the preferred gap. [Official source manifest](../inputs/safety/sources.csv) · [Crash-frequency estimates](../results/safety/rates.csv)

<div class="page"></div>

## Interpretation

We stopped the experiment after the comparison with government traffic counters showed large discrepancies in absolute flows. Fifteen of the 18 planned high-resolution city runs completed. The exploratory very-short-gap run also ended early. The completed runs measure what this configuration does. The real-world capacity question remains open.

The circuit demonstrates a causal effect *inside the model*. With the same cars occupying the same road, a larger preferred gap reduced severe stops. Whether this raises capacity depends on what was constraining traffic beforehand. A queue with repeated severe braking may recover flow as oscillations diminish. A saturated signal can discharge fewer cars if headways at the stop line grow. A short gap observed at a ramp can result from a merge, so data showing short gaps next to a wave cannot by themselves establish the direction of causation. Recent field work at consecutive freeway merges and mixed-vehicle platoon experiments reinforces the need to measure local discharge, amplification and throughput separately. [Chen et al., 2025](https://doi.org/10.1016/j.physa.2025.130961) · [Zheng et al., 2025](https://doi.org/10.1287/trsc.2023.0377) · [Karabulut et al., 2023](https://doi.org/10.31127/tuje.1020765)

These experiments concern a fixed preferred time gap for one day, a historical network, and drivers with fixed routes. They do not settle whether real drivers who deliberately anticipate a wave and vary their gap can increase throughput at a particular bottleneck. Dynamic gap control is a distinct strategy investigated in recent traffic theory. A 2026 analysis of human adaptation, currently a preprint, also suggests that real spacing responses vary by driving condition. The model misses human mean speed and near-stop time under dense conditions. Its baseline also carried only about one third of the measured two-way flow at two independent field sites. Both discrepancies limit quantitative conclusions about real streets. [El-Baklish et al., 2025](https://doi.org/10.1016/j.trc.2025.105074) · [Zhou et al., 2026, preprint](https://arxiv.org/abs/2606.26868) · [Ma et al., 2026](https://doi.org/10.1016/j.trc.2026.105565)

For a real-city estimate, the next validation target is simultaneous agreement with observed volumes, journey times and queues at several bottlenecks, together with realistic following gaps and stop-and-go waves on held-out trajectories. Raising the sampling rate alone leaves those discrepancies intact. The 10 Hz engine is adequate to test the proposed mechanism and compare scenarios under its assumptions. The present parameterization has insufficient field agreement to infer how much capacity a real headway intervention would gain or lose.

An independent high-resolution replay of the original-demand 1.0 s case at seed 11 used separately downloaded inputs and the pinned SUMO 1.24.0 wheel. All 72,000 city-state rows from 07:00 to 09:00 matched, as did every gate observation and all 364,188 sampled driver records. [Independent replay record](../replication/cold-replay.md)

The [public replication repository](https://github.com/johnhewi/luxembourg-following-distance-study) contains the [evidence review](../literature/REVIEW.md), [bibliography](../literature/references.bib), recorded designs, all completed case summaries and scripts to repeat the analyses. Original licensed data are retrieved by checksum from their respective authors. See the [replication guide](../README.md).
