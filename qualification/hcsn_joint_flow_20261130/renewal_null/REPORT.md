# Does independent first-passage noise explain the firing-rate change on a constant-current plateau?

The complete interspike intervals grew longer over the plateau in 14 of 15 donors and 33 of 38 eligible sweeps. The donor-weighted difference between the late and early interval means was 0.2664 times the sweep's mean interval. This rejects the order-exchangeability implied by a time-homogeneous first-passage cell with identical reset and fresh independent noise after each firing on the measured constant-current plateaus. The direction remained positive after discarding two additional complete intervals and within the physically late part of the pulse.

## Design and eligibility

The original public panel contains 110 sweeps from 15 donors. Its source verifier checks that the sweep identifiers are disjoint from the preceding Allen external panel and matches the curator spike times to the original NWB hashes and binned counts. These are reused human electrophysiology recordings. The NWB sample clock was checked against every curator timestamp. Its largest mismatch was 9.32e−10 ticks across all 110 sweeps. The acquisition frequencies among the 82 Long Square candidates were 50 kHz for 76 and 200 kHz for six. The spike times retain the original 20 or 5 microsecond grid, respectively. The available current series comprises 5 ms averages of the acquisition current. All 82 met the positive and constant-plateau rules, with measured ranges of exactly 0 pA over the trimmed windows, amplitudes of 10–470 pA and retained durations of 975–980 ms. Sub-bin current fluctuations, unmeasured synaptic inputs and electrode/detection behavior remain possible.

We froze the endpoint, eligibility, window boundaries, two-sided permutation count, donor weights, multiplicity and clock guards in PROTOCOL.md before scoring interval durations. It is anchored by SHA-256 6379aaef199dd47773b6052961dca99099c58c07c42bc6360884952d909c8124. The primary test retains at least six observed spikes inside the trimmed plateau. Forty-four of the 82 sweeps lacked enough spikes. Each eligible sweep contributes equally within its donor and each eligible donor contributes equally overall. Consequently the effect describes firing sweeps with sufficient events on these recordings. This selection criterion depends only on counts for each tested window.

| Window and eligibility | Donors | Sweeps | Complete intervals | Donor-weighted contrast | Positive donors | Positive sweeps | Two-sided permutation p | Holm p, four endpoints |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Entire trimmed plateau | 15 | 38 | 771 | +0.266403 | 14/15 | 33/38 | 0.00005 | 0.00020 |
| Discard first two complete intervals, require six remaining spikes | 15 | 32 | 674 | +0.142897 | 14/15 | 29/32 | 0.00005 | 0.00020 |
| Within physical first half | 14 | 28 | 372 | +0.310996 | 14/14 | 26/28 | 0.00005 | 0.00020 |
| Within physical second half | 13 | 26 | 301 | +0.073852 | 12/13 | 21/26 | 0.00005 | 0.00020 |

Each statistic compares the last half by interval count with the first half by interval count within its own specified window. For an odd number of intervals the middle interval enters only the denominator. The early and late physical half-window tests have different eligible sweeps. Their respective effects do not by themselves estimate a paired change in adaptation strength. No sampled null replicate reached the observed absolute statistic, including the conservative clock corrections. The reported Monte Carlo p is (0+1)/(19,999+1). The four values share the same Monte Carlo resolution. The positive difference remains 0.24437–0.28747 when any single donor is removed from the primary comparison.

## Why the test diagnoses a renewal cell

Consider a sweep with fixed current, a time-homogeneous transition law, an identical regenerative reset after each threshold crossing, and independent future innovations after every reset. The strong Markov property for a time-homogeneous diffusion at a hitting time, followed by that reset, makes successive post-reset first-passage times independent draws from its sweep-specific law. A constant absolute refractory period adds the same delay to each draw. Independent identically distributed refractory delays can be included in the cycle law as well. Variation in contract, rate, delay or interval distribution between sweeps and donors is allowed.

Condition on the first retained spike time, its last spike time and the multiset of consecutive complete intervals. Every ordering has the same likelihood under this null. For a continuous density, the complete-interval likelihood is the product of its values at each observed duration. The time remaining after the last event contributes a survival probability that is equal under all orderings. This argument also holds for discrete laws or repeated interval lengths by permutation invariance. The arbitrary residual time to the first spike cancels after conditioning, so the test is insensitive to an arbitrary onset transient that is erased at the first reset.

All sweep permutations in the primary test are chosen independently. Its joint null requires the data law to be invariant under those componentwise reorderings. Equal donor weights prevent prolific donors from dominating the effect estimate, while the joint invariance assumption governs the randomization test. As a second diagnostic, flipping the signs of all sweep contrasts together within a donor yields 4 equally or more extreme outcomes in all 32,768 donor-reversal assignments (two-sided p=0.0001221, which also survives the clock guard). This diagnostic assumes independent donors and joint symmetry of simultaneous within-donor reversal, a weaker symmetry across sweeps within each donor. It is reported as a separately specified sensitivity under its own joint assumption.

A fixed mixture of stationary rates across donors or sweeps cannot create order dependence simply by pooling here because the shuffles preserve every sweep's own interval multiset. Slow intrinsic adaptation, a time-varying reset, residual shared input, colored forcing with memory across hits, a within-sweep hidden-state mixture, and systematic acquisition or annotation effects can each break this symmetry. White shared noise can leave a single cell's marginal renewal law intact while coupling different trajectories and invalidating their independent shuffles. Colored private noise with memory can break renewal even in a single cell. These data cannot locate the memory, determine its dimensionality, identify equity and put forces, or attribute the signal to a particular HCSN mechanism.

## A bound for the acquisition clock

Let each recorded event time differ from its physical time by at most one full acquisition tick in either direction. The first to last time difference then changes by at most two ticks. With m complete intervals and k=floor(m/2), their mean changes by at most 2/m ticks. For the original order, the means over the first and last k each telescope to two event times. Their difference can change by at most 4/k ticks. For an arbitrary permutation each interval can change by up to two ticks, giving four ticks for a contrast of two interval means. In any order, positivity bounds the absolute dimensionless contrast by m/k. Thus, for observed grid contrast S and mean interval M in ticks, bounds for the dimensionless error are

$$
E_{\rm obs}=\frac{4/k+2|S|/m}{M-2/m},
\qquad E_{\pi}=\frac{4+2/k}{M-2/m}.
$$

The actual primary donor-weighted bounds are 0.00019024 and 0.00172546. Count a permutation as potentially more extreme when its absolute grid score reaches the observed absolute grid score less both bounds. We additionally checked all spikes against both sides of every physical window edge, including every otherwise ineligible sweep and the two half-window midpoints. **Zero spikes lie within one acquisition tick of any counted boundary.** Eligibility and retained membership are therefore fixed throughout this disturbance set. The inequalities describe clock quantization. Missed or extra spikes and the difference between biological onset and curator threshold have different error mechanisms.

## Complete-group numerical certificate

After the registered scoring we independently recomputed the contrasts as rational functions of the raw integer clocks. This supplement gives upper bounds on the *complete permutation group's* two-sided probability under the independent within-sweep permutation null. It also separates the discreteness of the Monte Carlo procedure from uncertainty about the complete group.

For each sweep let w be its donor-balanced weight, d the intervals, M their mean, z_i=w(d_i−M)/(kM), and q=m−2k. Each permutation assigns exactly k plus signs, k minus signs and q neutral signs. Its contribution to the exponent is the signed sum of the z_i. Each sign assignment is equiprobable, including multiplicities of tied intervals. The exact moment generating function at positive lambda is the coefficient

$$
M_s(\lambda)=
\frac{[t^k u^q]\prod_{i=1}^m\big(e^{-\lambda z_i}+t e^{\lambda z_i}+u\big)}
     {\binom{m}{k}\binom{m-k}{k}}.
$$

Symmetry and Markov's inequality yield a complete-group tail bound of
$2\exp(-\lambda c)\prod_s M_s(\lambda)$ with $c=|T_{\rm obs}|-E_{\rm obs}-E_\pi$. Every tested positive lambda gives a valid upper bound. The script chooses a candidate by a floating-point estimate, fixes that candidate, then recomputes the entire expression using rational inputs and 42-decimal outward interval arithmetic. All terms in the coefficient recurrence are nonnegative. The recorded binary64 upper endpoints are rounded outward. As a separate check, evaluating the full permutation polynomials by enumeration of groups with 24 and 120 elements agrees with the coefficient calculation; exact variance from sampling without replacement also agrees with the Monte Carlo spread.

| Endpoint | Clock-guarded cutoff | Exact conditional null SD | Monte Carlo null SD | Complete-group two-sided upper bound |
|---|---:|---:|---:|---:|
| Primary | 0.264488 | 0.031327 | 0.030939 | 1.781×10⁻³⁷ |
| Drop two | 0.140898 | 0.014645 | 0.014634 | 8.212×10⁻³⁸ |
| Early half | 0.308296 | 0.047491 | 0.047834 | 1.863×10⁻²⁰ |
| Late half | 0.071482 | 0.018197 | 0.018297 | 1.151×10⁻⁷ |

The exceptionally small complete-group bounds rely on allowing separate permutations within each sweep. The donor-block result quantifies a hypothesis with only 15 independent reversal choices. Neither calculation estimates a population prevalence or excludes all correlated-noise models.

## Reproduce

From this directory, point the first argument at the sibling curated panel. Python with NumPy is sufficient for the permuted scores. The independent interval certificate also uses mpmath. The per-sweep selection and interval records, including all 82 candidate sweeps, are in results.json.

```bash
sha256sum -c SHA256SUMS
python analyze.py ../spike_jitter/trial_panel.json --out /tmp/renewal-results.json
python verify_bound.py ../spike_jitter/trial_panel.json --results /tmp/renewal-results.json --out /tmp/renewal-certificate.json
```

To rebuild the lossless 5 ms pA run lengths and revalidate all curator clocks against the original research checkout, run `python prepare.py /path/to/research ../spike_jitter --out /tmp/renewal-current.json`. Its input NPZs are hash-checked by the upstream loader. The compact current file allows independent rescoring without downloading raw NWBs. The data retain their original Allen terms.

[Allen Cell Types Database and per-donor NWB provenance](../spike_jitter/SOURCES.md) · [Phipson & Smyth, original Monte Carlo permutation p-value paper](https://gksmyth.github.io/pubs/PermPValuesPreprint.pdf) · [Gerstner et al., renewal spike statistics](https://neuronaldynamics.epfl.ch/online/Ch7.S5.html)
