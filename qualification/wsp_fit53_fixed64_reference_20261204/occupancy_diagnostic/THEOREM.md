# Fixed-policy occupancy decomposition on the archived acyclic graph

Fix one public schedule and one of the eight already evaluated deterministic policies. The complete state includes observation history, pending request, budget, broken status and represented cumulative charges. The graph has strictly increasing tick on every continuation edge. The policy is the stored native argmax with lowest-index ties; no policy is recalculated or optimized here.

Let alpha(s) be the probability of reaching state s from the root under that policy. Set alpha(root)=1 and propagate alpha(t)+=alpha(s) p(s,t) along chosen continuation branches. At a terminal decision, let r(s)=0 for STOP; r(s)=2 P(Y_deadline=1 | s)−1 for CALL and its negation for PUT. The endpoint is always the deadline endpoint, even for an early decision. For the actual represented branch fee c(s,t), define

    R = sum_terminal alpha(s) r(s)
    C = sum_chosen_edges alpha(s) p(s,t) c(s,t)
    V = R - C.

Every finite realized path has one terminal decision and finitely many paid continuation fees. Linearity of expectation and the conditional-expectation tower property give the stated V exactly under the fixed reference law. Equivalently, expanding the ordinary finite-DAG Bellman recursion yields the same sums. This does not require a greedy policy or optimality. Expected action visits sum alpha(s) over the states choosing that action; terminal decision-tick probability sums alpha(s) over terminal decisions at that tick.

The source-qualified native graph provides binary64 lower/upper probability and endpoint words. The diagnostic interprets every word as an exact dyadic fraction, intersects probability intervals with [0,1] using their declared probabilistic semantics, and propagates interval addition and all four endpoint products. Shared unknown probabilities need not be independent: interval arithmetic encloses every joint assignment consistent with the supplied intervals. Dependency over-approximation can widen the result, but cannot turn an uncertain negative into a certified positive. No midpoint normalization is used. Probability sums are required to enclose one, and terminal occupancy must enclose one.

Fees are the exact represented native branch fee words. Their bits must equal the binary64 successor-charge subtraction in the actual archived graph. These words are part of this fixed numerical policy objective; they are not silently replaced with ideal decimal prices or with Q32 fees. The diagnostic's `R-C` enclosure must contain the independently recomputed 100-digit reference-law root value for every one of 512 model/world cases.

This proof is conditional on the prior qualification of the fixed reference environment's native probability enclosures. It does not repeat the CTMC normalization proof. It also does not prove external randomness provenance, population benefit, market-law validity, or NDU clip/discount semantics. It is an additive objective. In particular, `E[clip(U)]` cannot generally be obtained by clipping this mean; none of these reports does that.

## Fixed comparisons and interpretation

The diagnostic reports all eight policies in both domains and the same 18 paired contrasts as the original statistics. For a contrast, Delta V = Delta R − Delta C. Each term is bounded independently, so the resulting decomposition band may be wider than the original coupled policy-difference band. It must contain that original paired-mean value interval. A root return difference alone does not determine whether the change came from terminal reward, fees, or both; the occupancy decomposition supplies this missing identity.

A change in average decision tick is descriptive. It is not by itself proof that earlier or later stopping caused the entire reward change, because the acquired observations and terminal decisions can also change. Holding the B head fixed while changing Q isolates the intervention at the parameter level, while the causal path through timing, observations and decisions remains coupled. No further model intervention was performed to separate those mediators.
