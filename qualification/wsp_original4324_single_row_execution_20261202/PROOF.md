# Single-row original4324 proposal arithmetic

This source implements the already accepted fixed family: replace exactly one85D affine row by2*X83−1, retain the original tanh, set the original Belief output to2 times that one hidden value with positive-zero bias, preserve every Q coefficient, and use one common represented beta through the actual nested additions RN(D+RN(b+beta)). Kappa2, beta box[-1/8,1/8], Q displacement cap1/4 and inner safety margin2^-40 are fixed before any private partial neural call.

## Row choice from one shared actual activation

The source-bound partial helper computes the new hidden value once per State. Every old/new hidden word must lie in[-1,1]. For a fixed Q head, each48-term dot plus bias has at most100 rounding operations. With u=2^-53, eta=2^-1075, gamma100=100u/(1−100u) and S=sum(abs(W))+abs(b), a conservative absolute error is gamma100*S+100eta/(1−100u). Products and every partial sum have magnitude below49e6 under native coefficient admission, so overflow is excluded. This is an absolute gradual-underflow bound.

The difference between old and new actual beta-zero Q is therefore at most abs(W_ij)*abs(hnew−hold_j)+twice that fold error. Subtraction, absolute value, multiply and addition are materialized separately in binary64 arrays; each inexact bound is advanced with nextafter toward+infinity. This is not a BLAS/GEMM dot and does not reassociate a head. Even an exact zero difference is conservatively widened. Maximization compares represented endpoints without summing them.

For each row, maximize the three certified legal-head bounds across all captured States. Choose its minimum, then exact body/Belief squared parameter displacement, then index. There is no value-label-based row choice and no replacement row after failure. The exact norm identities independently recompute the48 source-only D_j values. The selected row's actual complete-fold partial readout must stay inside its bound; otherwise record MATHEMATICAL_CONSISTENCY_FAILURE and stop.

## Exact nested-addition enclosure and necessary interval

Let D be the actual recorded Q dot result and b the original stored bias. For every represented beta within the box, define r=u(abs(b)+1/8)+eta and e=r+u(abs(D)+abs(b)+1/8+r)+eta. The actual Q belongs to[D+b+beta−e,D+b+beta+e]. The code first derives e exactly as a Fraction and then rounds it upward to binary64; converting this endpoint back to Fraction preserves a conservative enclosure and reduces downstream integer sizes.

For each State, a_i=D_i+b_i and lower_i=a_i−e_i, upper_i=a_i+e_i. Every actual winning legal continuation belongs to P={i:upper_i>=max_j lower_j}, uniformly over beta. An old winner is not assumed stable. All0/4/5 actions must be legal. The fixed winner F uses actual new terminal words and strict first-index ordering.

The complete current128 native trace supplies authenticated normalized posterior/branch Bands. One exact rational baseline-value DP per world recomputes its baseline intervals and checks containment in the previously archived outward baseline_value words; both this read-only DP and its exact action-advantage rows are charged. The original source/manifest binds those archived bounds. They are not replaced with old raw-law values. One-step advantage intervals include an exact zero for the original action by identity. S_possible retains every action with upper advantage>=0; S_cert includes only lower advantage>=0, plus the original action. Uncertain actions cannot be dropped from the possible set or promoted to certified safety.

If F and a member of P are possible-safe, there is no necessary safety bound. If only F is possible-safe, beta<=T−max lower_i. If F is not possible-safe but P contains a possible-safe member, beta>=T−max upper_i over those members. If neither exists, that State supplies an exact logical empty-family witness. These are outer closed bounds: they need not resolve actual first-index equality safely.

Necessary functional-score limits are oldQ−1/4−a−e<=beta<=oldQ+1/4−a+e. The inner score bounds reverse the signs of e. All endpoints, intersections and active contradiction witnesses are exact rationals.

## Conservative inner interval

A certified continuation dominates if its largest lower_i exceeds every uncertified continuation upper_i by the fixed2^-40 margin. If F is certified and such dominance holds, either winner is safe for every beta. Otherwise force every uncertified continuation below T by that margin. If F is uncertified, require certified continuation dominance and force its largest lower_i+beta above T by the margin. Empty continuation/certified sets are handled explicitly.

A nonempty inner interval supplies a sufficient local-safety and Q-score proof. Otherwise use the outer interval. Within the chosen interval take the represented number of minimum absolute numeric value; zero is canonically+0. Directed conversion selects an in-interval endpoint when zero is unavailable. A real nonempty chosen interval with no represented point fails once; it does not trigger a second endpoint or an extra ULP margin. No solver is invoked.

The actual one chosen beta is evaluated by the same Rust nested additions. Every continuation winner must belong to P. An inner claim contradicted by any actual unsafe winner or Q-score violation is a mathematical-consistency failure. Exact norm and the functional cap are independently checked from actual serialized candidate words/scores.

## Qualification scope

The outer constraints describe a sufficient locally nonnegative-advantage family. An empty outer interval excludes only that selected row/kappa/bias-box/Q-cap/local-safe family. It does not exclude other rows, compensated negative local advantages, allQ147, all4324 or all possible architectures.

An outer-only endpoint is a proposal, with uncertified local winners explicitly reported. If its actual Q cap/norm and arithmetic identities pass, the predeclared complete original/candidate native replay still evaluates it once. Full all-State coupled Delta intersected with independent value intervals determines global noninferiority; local ambiguity is not silently called a global counterexample. The one pooled original4324 owner run is permitted only after complete replay parity, exact support/norm, all-State value and strict pooled gain gates pass. No alternative row, beta, kappa, model, world or backend is selected after a failure.

The independent complete replay accepts full checkpoints and public worlds. It regenerates every State and both bodies, validates unchanged physical features, and exports actual words/normalized branches. It cannot accept the planning helper's features or claimed scores. The original typed4324 artifact owner re-encodes the full candidate again and performs a canonical inverse; it does not use the4373 or structural-program owner.

## Compute and information accounting

For N=59256 the three maximum partial phases use N shared hidden folds/tanh calls,8N full head folds,3N sigmoids and6 parameter-bias additions. Complete replay uses2N full bodies/8N head folds; the independently gated pooled owner uses another2N bodies/8N head folds. The maximum registered complete schedule is4N full bodies plus N partial hidden rows and24N head folds, with193N tanh calls and7N sigmoid calls. These are source-derived caps; actual requested/returned prefixes and early refusals are recorded separately.

The48x3 influence computations, exact rational interval work, reused baseline artifacts, serialization, source qualification and independent value DPs are also accounted. Identical architecture does not establish identical runtime cost or unchanged expected visit count. Missing calibrated setup/inference prices remain Unpriced. No fresh512/final1024 data are used.

