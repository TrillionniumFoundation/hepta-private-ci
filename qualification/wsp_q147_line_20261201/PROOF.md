# Q147 exact real-affine policy path

This source studies two already disclosed Q147 directions. The hidden body, Belief head, physical tables, public schedules, and actual baseline policy are fixed. It introduces no environment sample or gradient step. Re-executed output heads are counted separately.

## Finite arrangement

For fixed captured hidden vector h and stored parameter words q0,q1, define each legal continuation score as f_a(alpha)=h^T q0_a+alpha h^T(q1_a-q0_a), with all scalar operations in exact rational arithmetic. The three terminal/STOP scores are fixed at their archived execution words. Their maximum is a single constant line, with the lowest-index tie convention. Hence each state has at most four distinct candidate affine lines. Every action change lies at an intersection of two such lines. Evaluating every open interval and every intersection point is complete for this real-affine proxy. A singleton tie can select an action that wins on neither side, so it must not be dropped.

An endpoint coordinate-rounded floating-point forward need not equal this real-affine score. In particular, alpha=0 proxy actions are compared to the actual archived KEEP policy; they are not silently made the baseline.

## Value identity and incremental propagation

The graph is a strict one-tick DAG. Terminal rewards and every edge probability/fee are interpreted as exact stored binary64 rationals. For any fixed action map, V(s)=sum p(s,s')*(V(s')-fee(s,s')) on continuing actions. A policy change affects its state and only graph ancestors. Recomputing these in descending tick order therefore equals a full reverse DP. The script additionally recomputes all values in each changed world by an independently memoized recursive DP after every event group and requires exact equality.

All-state noninferiority is V_new(s)-V_KEEP(s)>=0 for every enumerated state. This test allows negative one-step advantage when later gains compensate. Selection maximizes the equal-world mean of initial-state differences on this disclosed development cohort, subject to all-state noninferiority and a fixed mean-gain gate of 2^-20.

## Rounding and limits

Only cells containing a binary64 scalar representative can supply a candidate. At most one candidate per direction is selected by the preregistered rule. Its parameter coordinates are independently rounded from the exact affine expression, its actual F64 output heads are executed, and its exact full-DAG value is checked again. The scalar 49-term reduction must first match all archived Q output words for KEEP and both endpoints. Detached inverse application must recover all 4324 original network words. No candidate is adopted by this script.

The completeness statement concerns the real-affine proxy, not the exponentially many changes introduced by independently rounded parameter words. The stored dyadic graph is not a normalized probability law or a market model. Any positive actual candidate still needs the separate frozen normalized-law and native artifact-owner checks. No fresh holdout is read.
