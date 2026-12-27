# Optimal six-bit media words under both exit margins

[The complete-word solver](fullwords.py) minimizes summed three-stage reconstruction error over every combination of 64 six-bit words per coordinate. It enforces a 0.12 separation margin at every exit under both the frozen neural centers and the training-only spectral centers from [the dual-reference experiment](DUAL.md). We retain its checkpoint, code choices, training partition, service law, seeds and text representation. The held-out dictionary is used only after compilation.

The four-option restriction misses improvements in **five audio codes**. Replacing 19 coordinates reduces the total audio squared error by 0.81257307, about 0.804%. Image and video stay unchanged. This optimum concerns the stated compilation objective. The generator utility contains downstream pricing and nonlinear coupling, and moves in different directions on the two splits.

## Why one suffix per first symbol can fail

For a one-dimensional image head with centers 0.20 and 0.21, target the lower center. At every exit the reconstruction must be at most $0.20+0.44(0.21-0.20)=0.2044$. With head range $[0,1]$, word 13 reconstructs $(0,3/15,13/63)$. Its last value exceeds the threshold. It is the cheapest unconstrained word starting with 00. The other three first symbols all violate the first exit. The four representatives 13, 16, 32 and 48 therefore leave no feasible choice.

Full enumeration gives word **12**, with reconstruction $(0,3/15,12/63)$, and squared error 0.040090703. For the upper center the optimum is 16. The test evaluates the two distances directly for all 64 words and both targets. It checks agreement with the integer search both starting cold and with a deliberately poor feasible incumbent. If a four-word preliminary solve fails, the implementation can start from the full domain.

## Exact discrete formulation

For head range $[\ell,1]$ with $\ell=-1$ for audio and 0 otherwise, the three reconstructions of $w\in\{0,\ldots,63\}$ are

$$
Y_t(w)=\ell+(1-\ell)\frac{\lfloor w/2^{s_t}\rfloor}{d_t},
\quad (s_0,s_1,s_2)=(4,2,0),\quad (d_0,d_1,d_2)=(3,15,63).
$$

Let $f_i$ be target neural row $i$. The cost of coordinate $j$ and word $w$ is $C_j(w)=\sum_t(Y_t(w)-f_{ij})^2$. For each center table $A$ and competitor $r\ne i$ set $d=A_r-A_i$. The desired difference of squared distances to $A_r$ and $A_i$ is at least $0.12\|d\|^2$ at all three stages. Expansion gives the linear inequalities

$$
25\,d^\top Y_t \le 11\|d\|^2+25\,d^\top A_i .
$$

Each head has 64 independent row problems. The incumbent can be proposed by the prior compiler, or by one-hot MILP variables $z_{jw}$ with $\sum_w z_{jw}=1$, linear cost $\sum_{jw} C_j(w)z_{jw}$ and the displayed constraints evaluated at $Y_{tj}=\sum_w Y_t(w)z_{jw}$. Put $C_*=\sum_j\min_w C_j(w)$. A feasible incumbent of cost $U$ rules out every $(j,w)$ with $C_*+C_j(w)-\min_v C_j(v)>U$. This preliminary screening can leave many suffixes per leading symbol. MILP is used only to accelerate discovery of good feasible candidates.

**Integer verification.** Each input float represents an exact dyadic rational. Use a common denominator $D$ equal to 315 times the largest reduced denominator in either stored center table for that head. Since 315 is divisible by 3, 15 and 63, all center and reconstruction entries are integers after multiplication by $D$. Costs and both sides of the inequalities scale by $D^2$. The final comparisons use Python integer arithmetic. The proof pertains to the represented centers and rational reconstruction formula. Separate execution checks below address finite-precision playback.

**Completeness of the prefix search.** At depth $t$, fix the preceding $2t$ bits in each coordinate. There are four possible extensions per coordinate. Price each extension by the least cost of *all* words completing that prefix. Every descendant pays at least the sum of those prices. The cheapest words serve only to compute these prices. Their suffixes remain free when the search descends. The current exit is already identical for all such suffixes.

Start with every coordinate's cheapest extension. Enumerate deviations in a fixed coordinate order, recursively assigning one of the other three extensions at each changed coordinate. Every nonempty deviation set has a unique first changed coordinate, so the recursion covers every assignment exactly once. Additional costs are nonnegative. Sorting coordinates by their least deviation and alternatives by cost permits termination of a loop once its lower bound meets $U$. A failing current margin rejects that assignment's descendants only. Other current allocations remain eligible. After a successful check descend to the next two bits, with all suffixes of the chosen prefixes available. At the last stage the lower bound is the actual cost.

Thus an empty search for a strictly cheaper solution proves optimality of the incumbent. On finding any cheaper feasible vector the algorithm lowers $U$ and starts again. Strict improvement on a finite domain guarantees termination. The earlier numerical MILP does not supply the proof. If the initial candidate is already at the coordinatewise floor, the bound closes immediately. In the absence of any initial candidate the sum of the coordinatewise maximum costs plus one scaled unit admits every word, so an exhaustive search can also establish infeasibility.

## Results and verification

[The saved report](fullwords.json) includes source hashes, word-array hashes, exact objective numerators and denominators, changes per code, margin minima and downstream results. All four starting hashes match [the preceding run](dual_results.json). The minimum reported separation is the squared-distance advantage divided by squared anchor separation, over both tables, all target rows and all competing rows.

| Head | Rows already at floor | Restricted SSE | Full SSE | Minimum margins at 2, 4, 6 bits |
|---|---:|---:|---:|---|
| Audio | 31 | 101.08976809 | 100.27719502 | .142697, .122595, .125203 |
| Image | 47 | 8.37039139 | 8.37039139 | .197753, .615359, .606107 |
| Video | 62 | 23.79325100 | 23.79325100 | .155136, .839391, .812176 |

| Zero-based audio code | Positions changed | SSE saved |
|---:|---:|---:|
| 51 | 5 | .05582592 |
| 55 | 4 | .05672504 |
| 59 | 4 | .06535538 |
| 60 | 2 | .57135738 |
| 63 | 4 | .06330935 |

All 192 media row problems close with the exact bound. The final searches visit 40,182 two-bit assignments, 45,211 four-bit assignments and one complete six-bit assignment strictly below its incumbent in summed cost. The last assignment violates a margin. These counts exclude the proposals, initial feasibility checks and preliminary screening. For text, the previous quantizer and smoothing are preserved and checked by decoding. The media optimization theorem does not extend to normalized text cross-entropy.

The floating-point decoder recovered all 64 proposed codes at every one of the $3^4=81$ combinations of exits under each reference table and the external scoring dictionary. Recovery of a proposed code does not guarantee that the encoder chose the true one. On the same 2,048 examples per split as the dual run, joint accuracy was unchanged at 99.1699% and 98.4863%. The shared four-attempt budget and progressive decoder calls are unchanged. The following numbers are feedback-policy certainty equivalents, higher is better.

| Split | Pricing | Four representatives | Full words |
|---|---|---:|---:|
| Seen | Neural | .98365316 | .98360371 |
| Seen | Training-only spectral | .98410077 | .98405476 |
| Held out | Neural | .94928993 | .94962322 |
| Held out | Training-only spectral | .97613780 | .97640782 |

With spectral pricing, the full-word feedback advantage over a fixed retry queue is .00001314 on seen inputs and −.00001365 on held-out inputs. Both paired intervals include zero. Lower compile-time distortion and consistent intermediate semantics do not establish a scheduling advantage.

## Reproduction

Use the same source modules and CPU environment as [dual.py](dual.py), including the frozen joint checkpoint and train-only spectral completion. Run in this directory with the dependencies for that experiment on the Python search path.

~~~sh
OPENBLAS_NUM_THREADS=1 python3 -B fullwords.py > /tmp/fullwords.json
~~~

Progress is sent to standard error. The one-dimensional independent enumeration runs before any of the 192 optimization checks. Final policy measurement invokes the original live decoder replay for 128 examples per pricing rule and split, testing that only purchased layers are realized and outputs agree with the precomputed tier table.
