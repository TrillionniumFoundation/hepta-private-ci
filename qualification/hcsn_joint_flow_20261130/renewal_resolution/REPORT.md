# A conservative transition can accumulate material hitting-law error

The original eight-bin architecture passes the single-step and mass-conservation checks in renewal_stack. On an unbounded reserve process with fixed wall and drift, its projected hitting law nevertheless departs from the analytic target. The main issue is the artificial upper endpoint at .56. All mass in the upper bin restarts near the wall on every step, which overpredicts future hits and suppresses the equity signal in the right tail.

For a constant wall with reset reserve x₀=.26, use the exact Brownian first-hit CDF F at ticks kΔ, Δ=.12. Let w(k)=F(kΔ)−F((k−1)Δ) and h(k) be the probability of a hit in tick k, allowing repeat events. Conditioning on the first hit gives h(k)=w(k)+Σ_{j=1}^{k−2}w(j)h(k−j−1), where a fresh process starts after the discrete refractory tick. Summing h gives the exact expected count with the same timing convention as the network. The calculation resolves the entire 80-tick law without truncating reserve space.

| Constant drift | Exact cumulative count at tick 80 | Native maximum cumulative error to tick 80 | Quarter-step wide maximum error |
|---:|---:|---:|---:|
| −.16 | 5.43014 | .24736 | .00089 |
| −.04 | 2.42931 | .53617 | .00270 |
| .03355 | 1.16027 | .54983 | .00358 |
| .15 | .28956 | .27372 | .00208 |
| .24 | .10430 | .10340 | .00103 |

For a second check, run two coupled price-feedback layers on the first source waveform and coordinate of eight separately supervised temporal tasks. Generate drifted Brownian endpoints and exact conditional Brownian-bridge wall crossings. A surviving pair x,y>0 crosses within the interval with probability exp(−2xy/(σ²Δ)); an endpoint at/below the wall or a beginning-of-step wall jump across the live particle gives an immediate/sure hit. Refractory release uses the same rule in both particle and projected processes. Each signal used eight independent 16,384-particle systems. The dependent empirical drift, second-layer drive and second wall are recomputed from the population at every step. This particle scheme still has finite-population sampling and mean-field approximation errors; its replicate SE estimates sampling variability. Normalized prices are interpolated on [0,4], with a measured midpoint max error of 3.09e-7 and maximum observed particle reserve 2.215. No endpoint exhausted the pricing table.

| Grid | Upper center | Mean absolute error over 8×20×10 ports | Maximum port error | Mean absolute cumulative count difference over 16 layer/clip combinations |
|---|---:|---:|---:|---:|
| Native 8 bins | .56 | .040990 | .525539 | .063516 |
| Half spacing | .56 | .042238 | .525375 | .041025 |
| Half spacing, extended | 1.16 | .001194 | .046798 | .001712 |
| Quarter spacing, extended | 2.06 | .000566 | .003671 | .001160 |

The native second-layer count exceeded its particle reference in all eight waveforms by .0522 to .1134. The corrected quarter-step grid gave a maximum absolute second-layer difference of .00183. The largest estimated standard errors were .00210 for a port mean and .00348 for a cumulative count. Extending the upper endpoint mattered even at the same spacing. The numerical range [.035,.56] was a modeling choice in a useful trainable reservoir, but its multi-step law cannot be interpreted as high-precision unbounded first-passage dynamics. Scores of the existing classifier describe that eight-bin network as implemented. Refining the physical approximation changes features; task-level predictions need a fresh comparison.

All source indices, hashes, raw replicate ports, deterministic paths and inputs are present. Run `python verify.py`. For full regeneration call `python resolution.py DATA_DIR RENEWAL_STACK_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY DATASET --out RESULTS_DIR`, using `constant` or the eight dataset names from renewal_stack.
