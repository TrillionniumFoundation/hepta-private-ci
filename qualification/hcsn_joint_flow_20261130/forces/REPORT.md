# Identifying the two price forces from a regenerative cell's spike times

A controlled deterministic neuron can use the actual finite-maturity equity value and a separate common-boundary American put as opposing forces. For the model below, either (i) two distinct known starting margins under the same drive, or (ii) two distinct known drives at the same starting margin, globally identify the two nonnegative force gains in the admissible parameter region. A single stationary spike train cannot do so. Real constant-current Allen sweeps also falsify the simplest one-state deterministic reset law as a description of all event times.

## Exact constitutive law and regenerative density

Let B be the optimal default boundary from He and Xiong's finite-maturity rollover model and x=log(V/B). Shareholders' equity E obeys the original equation (11) and value-matching/smooth-pasting conditions. Define e(x)=E(B exp x)/B on x>0. The second channel is introduced separately: construct a perpetual American put on the same geometric diffusion with strike K=B(1+1/γ), where −γ is the negative root of the discounted log-generator characteristic equation. Its optimal exercise boundary is then B. For x>0 its normalized value is p(x)=exp(−γx)/γ. At the source's baseline parameters B=67.44151539 and γ=2.48537837. This construction distinguishes an actual put price from the original finite-maturity bond's default probability, recovery payment and credit loss. [He and Xiong (2012), equations (5)–(12)](https://www.princeton.edu/~wxiong/papers/rollover.pdf) · [Upstream common-wall put](../../hcsn_literal_put_20261129)

The neural constitutive choice is

$$
\dot x=-D(x),\qquad D(x)=u-ae(x)+bp(x),\quad a,b\ge0 .
$$

Here u is a known inward drive. Higher equity adds outward motion; a larger put value increases inward motion. Positive values per se do not imply a mechanical sign. This is an explicit conversion of state values to velocity. It is a neural model and does not follow from treating the financial backward pricing equation as a forward membrane equation. Here 'restoring' means directed away from the wall. In fact for increasing e and decreasing p an interior zero of D is typically unstable. At the first hit x=0, record an event, hold for fixed τ>0, then reset at r>0. With D>0 on [0,r] this yields actual repeated events separated by τ+T(r,u), where

$$
T(r,u)=\int_0^r \frac{dx}{D(x)}.
$$

No black-box smoothing of the discrete event is needed. For an ensemble with live density n, outward firing flux J=D(0)n(0+,t) and reset at r, the conservation law in distributional form is ∂ₜn=∂ₓ(Dn)+J(t−τ)δᵣ. The refractory mass is the integral of J over the preceding τ units, with the appropriate initial history. In stationary asynchronous operation J*=1/(τ+T), n*=J*/D on (0,r), and refractory mass=τJ*. For r=.47, τ=.12, u=1.25, a=.43, b=.80, independent event integration gives T=.3613253 and J*=2.077597 per model-time unit. Live and refractory probabilities are .7506884 and .2493116. A deterministic 131,072-point phase calculation reproduced mean counts and refractory occupancies within one phase grid bin. Raw integer counts for a single fixed phase remain discontinuous where a spike crosses the observation horizon.

## Why controlled spike times identify the gains

Assume a known, fixed contract with p>0 and strictly increasing e/p on the visited interval. The baseline meets this condition: p decreases, e(0)=0 and e increases. For the baseline finite-maturity debt, face value exceeds recovery and coupon exceeds the effective discount rate times recovery, so survival to a later time weakly raises its discounted expected payment. The positive payout makes the equity continuation source increasing. In the continuation half-line the equation for Eₓ has positive forcing, zero boundary and positive far-field asymptote; the maximum principle gives Eₓ>0. Other financial parameters require checking their own monotonicity. [Earlier source and baseline monotonicity argument](../../hcsn_prospective_walls_20261130/stopping/DC_CURRENT.zh.md)

**Two initial margins.** Fix u and two starts 0<r₁<r₂. Suppose two admissible parameter pairs have the same two latencies. Subtract the two time integrals to get integrand (Δa e−Δb p)/(D₁D₂), up to the common choice of sign for parameter differences. Its integrals on the disjoint intervals (0,r₁) and (r₁,r₂) are both zero. If Δa≠0, strict monotonicity of e/p lets the numerator change sign at most once, while both zero integrals require a sign change in both open intervals. If Δa=0, the remaining integrand has fixed sign unless Δb=0. Hence the two parameter pairs coincide. The observed quantities are first-spike latencies from known preparations; the physical reset parameter may remain the same after the first spike.

**Two drives.** Fix the same r and apply known tonic drives u₁<u₂. Write Hⱼ=aⱼe−bⱼp so Dⱼ=u−Hⱼ. The functions Hⱼ are strictly increasing if either gain of that candidate is positive. The ratio between the positive weights p/(D₁D₂) at the lower and higher drives is

$$
R(x)=\prod_{j=1}^2 \frac{u_2-H_j(x)}{u_1-H_j(x)}.
$$

It is strictly increasing unless both candidate drives Hⱼ are constant. Equal latencies for two candidates at both drives would require that g=Δa e/p−Δb have zero mean and zero covariance with R under the positive measure for u₂. A strictly monotone g has strictly positive or negative covariance with strictly increasing R, as follows by integrating [g(x)−g(y)][R(x)−R(y)] against two copies of the measure. Thus Δa=0 and then Δb=0. If both candidates have identically zero gains they already agree. All drives used for inference must keep both candidate paths transverse and reachable. The argument assumes the actual drive levels, initial margins, normalized quote functions, and clock conversion are known. It does not identify unknown input calibration or reset history.

**What a single trace can hide.** For a contract held fixed B contains no a or b information. One deterministic constant-drive spike train initialized at its usual reset supplies only the scalar period. Five distinct gain pairs with a between .20 and .56 produced identical first time .25383419 at r=.35; at r=.72 their predicted times spanned .57617–.68733. The ordinary Jacobian is

$$
(T_a,T_b)=\left(\int_0^r e(x)D^{-2}\,dx,-\int_0^r p(x)D^{-2}\,dx\right).
$$

The ratio Tₐ/(−Tᵦ) is the weighted mean of e/p with weights p/D². At known u it rises with r. Close to the wall, equity smooth pasting yields Tₐ=e″(0)r³/[6D(0)²]+o(r³), while −Tᵦ=p(0)r/D(0)²+o(r). The restoring channel therefore becomes much harder to estimate at very small reset margins. The asymptotic constants at the baseline are .92762 and .16284. At r=.005 the measured scaled sensitivities are .92492 and .16225.

## Experimental recovery and matched alternatives

Each of 100 simulations per design provides 128 independently timestamped first events with Gaussian timestamp error, standard deviation .002 model-time units. True gains are (.43,.80). Separate held protocols vary both starting margin and drive. Timing labels for the widened-control validation and current-only experiment come from DOP853 event localization. The fitting code instead integrates the time of flight using fixed Gauss–Legendre nodes and differentiates it analytically. The noiseless model family is specified by the experiment, so synthetic recovery does not demonstrate biology.

| Experiment | Jacobian condition | RMSE of a | RMSE of b |
|---|---:|---:|---:|
| Four copies of the same initial margin .35, one drive | rank 1 | .2507 | .1899 |
| Four small margins .015–.045, one drive | 287.21 | .2878 | .0374 |
| Four spread margins .12–.72, one drive | 7.88 | .00161 | .00589 |
| Fixed margin .47, drive 1.24 vs 1.26 | 1172.03 | .3148 | .4351 |
| Fixed margin .47, drive .52 vs 1.90 | 96.22 | .01343 | .02762 |
| Fixed margin .47, four drives .52–1.90 | 32.88 | .00586 | .01179 |

In the mixed-margin experiment the median held timing RMSE for the correct dual model is .0002730, versus .0004671 for a two-parameter affine speed, .005605 for equity plus a tonic offset and .011267 for put plus a tonic offset. All four alternatives have two fitted parameters, identical observations and the same held grid. An earlier narrow-box version let two ablations reach their bounds in all runs. We therefore also ran a widened comparison, expressing each ablation's nuisance offset at the largest held radius to maintain positivity. No widened fit touched a bound. Both outputs are preserved. The near-wall design can favor a simpler ablation on held data; the one-force plus tonic model had median held error .03385 against .06425 for the dual model in the original near-wall comparison. Mathematical identification and practical precision differ.

## Two neurons, a continuous boundary, and exact event gradients

One upstream event at t₁ starts an affine ramp of the downstream log boundary, log B₂(t)=log B₀+v(t−t₁)₊. The boundary is continuous. Using the same normalized local pricing shapes, the downstream relative-margin speeds before and after the signal are D₀ and D₁=D₀+v. One way to maintain normalized shapes is to scale all monetary contract values together. Applying a stationary pricing template instantaneously at each scale is a neural constitutive assumption; the original financial closed form does not solve a general time-dependent contract.

While the upstream event comes first, the downstream margin x* at switching solves ∫ₓ*ʳ D₀⁻¹ dx=t₁. The downstream firing time is t₂=t₁+∫₀ˣ*D₁⁻¹dx, whence dt₂/dt₁=1−D₀(x*)/D₁(x*). For r₁=.28, r₂=.76 and v=.55, the event times are .196792 and .619316, the phase gain is .460721, and the two upstream-gain derivatives of t₂ are +.00877354 and −.01808592. An independently integrated split ODE gave t₂=.61931569897166. When the downstream neuron fires before the input event, its first firing is unaffected. At order collision the before/after one-sided slopes are .287675 and approximately 0; an ordinary two-sided timing gradient does not exist there. In the single-cell positive-speed test the analytic event-time Jacobian differed from the ODE's implicit variational gradient by at most 1.28e−12 and from central differences of separately integrated events by 6.02e−11. PyTorch 2.6.0+cpu in float64 checked ordinary reverse differentiation through the integrated timing operator, including the refractory parameter for later spikes, with 8.89e−16 maximum Jacobian discrepancy and 2.23e−15 maximum VJP discrepancy. [Wunderlich and Pehle, exact event gradients](https://doi.org/10.1038/s41598-021-91786-z)

The source values alone do not guarantee a spike. For the baseline gains and u=1.25 the speed vanishes at x=1.30183996. Starting exactly there stalls, and starting above it gives outward motion. Approaching from below at distances .01, .001, .0001, .00001 makes the latency rise from 3.2691 to 4.6776, 6.0840 and 7.4901 respectively. Transversality at the eventual contact is insufficient when the path nearly stalls near its starting state.

## A necessary condition rejected by real current clamps

At fixed positive drive, deterministic fixed reset, stationary contract and constant refractory time, every completed cycle has the same duration. We tested a necessary consequence without assigning a biological B or calibrating any gains. For each previously archived external Allen Long Square trace we selected the positive stimulus plateau by its current alone, excluded two bins at each edge, and used every curated spike. The 5 ms acquisition bins hide exact event times. For ascending spike-bin indices kᵢ and period L, there must exist a phase φ such that 5kᵢ≤φ+iL≤5(kᵢ+1) for all i. Intersecting the pairwise constraints on L is necessary and sufficient. An independent linear program minimizes additional symmetric per-event jitter around the bins.

Of 90 long-square sweeps from 15 donors, 43 contained fewer than four scored spikes. In the remaining 47 sweeps the analyzed injected current was constant to within 1e−4 pA. **All 47 in all 15 donors rejected the constant-period model**, even with separate free period and phase for every sweep. The median minimum extra symmetric timing slack beyond the acquisition bins was 34.06 ms and the maximum 132.86 ms. This rejects the stated noiseless one-state reset mechanism for the observed within-sweep kinetics. It does not establish which alternative explains adaptation, noise or changing cellular states, or identify a financial-price mechanism in tissue. An extra recovery state or stochastic renewal mechanism needs independent timed-event prediction. [Original Allen source manifest](../../hcsn_prospective_walls_20261130/allen_voltage/external-sources.json)

## Replay

From this directory run the following. If working outside the repository, append `--repo /absolute/path/to/checkout` to the first four Python scripts.

```bash
python study.py > results-replay.json
python validations.py > validation-replay.json
python current_probe.py > current-replay.json
python torch_check.py > torch-replay.json
python allen_period.py /path/to/allen_voltage/working/external /path/to/external-sources.json > allen-replay.json
```

The first three programs need NumPy and SciPy; the PyTorch check additionally needs Torch. All 90 real sweep decisions and the binned spike observations for each eligible sweep are preserved in allen.json. The mathematical event, simulated timestamp and biological current-clamp validations answer different questions.
