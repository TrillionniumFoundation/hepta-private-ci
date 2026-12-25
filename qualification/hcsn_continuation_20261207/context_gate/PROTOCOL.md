# Observable-context analytic head — frozen protocol

## Motivation and boundary of the claim

The delayed-query task asks for one of two independent uniform values `a,b` using an observed sign `q`. Its target is `(a+b)/2 + q*(b-a)/2`. An additive predictor that cannot form the query–value interaction has population MSE `1/6`, or zero-predictor-normalized MSE `1/2`. This exactly describes the additive function class, not a theorem that the current neural model belongs to that class.

Training-only diagnostics of the new four-cell task models found weak query-dependent sensitivities: the raw readout norm required to change the local selected-value derivative by one was approximately 4,700–25,000, while a proposed stability budget is 1,000. Individual value sensitivities were substantially stronger. Earlier eight-cell frozen-feature robustness experiments also showed an accuracy–stability tradeoff. This motivates testing an explicit interaction with the observed query.

This is an architectural feature expansion, **not** a weight edit within an unchanged feature space, and **not** an automatically discovered general-purpose encoder. It uses the task's declared current query, available in input channel 4 at the last step. Value channels contain no clean a/b contents at that last step; the distractor view can contain independent noise there. The frozen encoder must still retain the earlier contents. The same head is supplied to every one of the nine frozen encoder arms. Any improvement therefore cannot by itself be attributed to the financial dynamics.

## Exactly defined head and sensitivity

Let `phi` be the existing 24 FP32 encoder features, `c` their training-only mean, and `q in [-1,1]` the observed query. Define 49 features:

`psi = [phi-c, q*(phi-c), q]`.

Fit `prediction = (psi-center_psi) @ a + b` with FP64 centered constrained least squares, then serialize coefficients and centers in FP32. The intercept is unpenalized. There is no per-coordinate variance normalization. The constraint is `2*sum(a_i^2) <= 1,000,000`, checked exactly as rational numbers after FP32 serialization. A post-cast radial contraction is allowed solely to restore that declared bound and is recorded. For a fixed query, the mathematical serialized head satisfies

`|delta prediction| <= ||a_linear + q*a_gate|| * ||delta phi|| <= 1000*||delta phi||`.

The largest conditional norm occurs at an endpoint `q=±1`; both endpoint bounds are also checked in exact rational arithmetic. FP32 arithmetic contributes a separate rounding term. This is not a bound for changing the query, an encoder error bound, or a uniform physical-clock guarantee.

The comparator is the already sealed ordinary raw-feature head with global cap 1000. Both see exactly the same feature tensor. The expanded head has 50 fitted coefficients including the intercept, versus 25 for the comparator; this capacity increase and the additional observable-query access must be reported. Encoder geometry and all hidden parameters remain byte-identical. The same expansion, budget and solver apply to all nine arms and six model seeds. There is no head hyperparameter grid or post-test selection.

## Fitting and retained evidence

Use only the previously archived six-view training and validation features, labels and corresponding observed input queries from `hcsn_rollover_audit_20261206/robustness_results`. The 256 training and 128 validation latent episodes each have correlated views, not six independent label sets. The training objective weights the six views equally. Fit all 54 heads, retaining every training/validation prediction, all coefficients, centering, KKT residuals, exact norm checks and measured solve cost. Record the previously incurred encoder feature cost separately. The input files and all transitive execution sources are hashed before fitting. No fresh test population is created by the fit phase.

## Fresh evaluation

Only after candidate sealing, create fresh populations **890701 and 890703**, 512 episodes each. These are distinct from both prior robustness populations and the new raw-norm evaluation. Evaluate all nine arms, six model seeds, and the seven pre-existing conditions: ID, amplitude, timing, distractor noise, half-step, quarter-step and eighth-step. Query is read from each condition's actual input, never its target. Both heads share the one encoder execution for each row. This gives 756 encoder calls and 1,512 head rows. Save every feature tensor, both predictions, queries and targets. Publish all nine-arm results, including worse or unsuccessful results; do not choose a winning financial model using this evaluation.

Record separate setup, encoding and head times. Execution may use CPU NumPy; no GPU speed, energy, multimodal or BP-replacement claim follows. Different clock conditions also have different refractory-state dimensions in the inherited backend. The event count, mass and state invariants remain those of that frozen backend.

## Verification and novelty

Independent verification must replay every saved head prediction and MSE with a justified FP32 envelope, verify all source/input/candidate hashes, recheck exact coefficient budgets and query/target semantics, and confirm every comparator head is unchanged. Its feature check is integrity and sharing, not an independent PDE implementation. The gated head itself is ordinary bilinear context conditioning, not a new discovery. The experiment tests whether this missing interaction explains the task plateau and how much capability can be supplied by a small explicitly programmed head.

Scientific order: seal protocol → fit and seal 54 candidates → evaluate the two fresh populations once → verify and report. Code bug corrections require a new source version with the failed attempt preserved.
