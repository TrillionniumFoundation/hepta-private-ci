# Original4324 hidden-channel static audit

## Question and frozen scope

Inspect only the already archived original 85-input,48-tanh-unit,4-head checkpoint and its lossless4324-word container. No state, world, model execution, fitting, optimizer, candidate checkpoint, or parameter mutation is involved. The audit searches exact unused columns, exact identical/opposite affine rows and exact real output nullspaces. It does not assert that a small output coefficient is negligible.

The source checkpoint SHA256 is56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437. The complete original overlay SHA256 is6fe55725af9dc03cfcd58b292360bf3a304ce5ffe4f6713aa860c421b0cb2074. The original4324 layout is4080 first-layer weights,48 hidden biases,192 output weights and4 output biases.

## Exact predicates

A hidden coordinate j is real-algebraically absent from continuation heads precisely when all three stored Q coefficients at j are numerically zero. Positive and negative zero are both real zero but are recorded separately. All-four-head zero columns are also enumerated. A separate all-positive-zero predicate prevents conflating equal numbers with equal words.

Each hidden affine function is represented by86 raw little-endian binary64 words:85 weights followed by its bias. Identical pairs require equality of all688 bytes. Opposite pairs require the sign bit of each of86 words to be flipped, including zeros; no tolerance or rounded numeric comparison is used. Numeric-zero affine rows and constant affine rows are reported separately.

For the ideal real network h_j=tanh(a_j x+b_j), identical rows imply h_i=h_j and sign-opposite rows imply h_i=-h_j. A real merge into i would replace each output coefficient by W_ki+W_kj or W_ki-W_kj and make the j output column zero. Exact zero sums in all4 heads or onlyQ3 also explicitly identify real output-cancellation pairs. The audit only checks whether every exact merged rational coefficient is representable as finite binary64; it does not serialize or execute any merged model.

The real algebra does not establish F64 output parity. Even exact representability of merged coefficients changes the readout reduction and can change rounding, ties and signed zeros. Exact identical body rows do give equal hidden words under the same deterministic fixed-length implementation and environment, but this alone still does not authenticate the merged output. Opposite rows additionally do not prove floating-point dot/tanh oddness. An unused numerical-zero output coefficient does not by itself certify every possible modified hidden computation as finite or bit-identical.

## Exact rank and nullspace certificates

Run deterministic lexicographic Fraction RREF once for the3x48 continuation matrix and once for the4x48 complete output matrix. These are exact rational linear-algebra analyses, not optimization problems. Each free-column basis vector has its own free coordinate1 and all other free coordinates0. Independently recompute A v=0 for every vector using the original stored binary64 rationals. This identity block proves basis independence and nullity at least48-r.

The original selected rows and pivot columns define an r-by-r minor. Independently compute its determinant by exact elimination; require it nonzero (the empty determinant is1). Hence rank at least r, while the verified independent nullspace proves rank at most r. Together they certify rank r without relying only on the RREF routine's reported rank.

For every continuation-null vector v, compute the exact scalar B v. A nonzero value identifies an abstract hidden-activation direction that leaves ideal Q unchanged and changes ideal Belief. It is not a hidden unit and does not prove that any affine/tanh body edit realizes that direction simultaneously on the task states.

## Limits of capacity reclamation

Output nullity at least44 is automatic for a4x48 matrix and cannot be called44 free neurons. Arbitrary changes of hidden basis generally do not commute with coordinatewise tanh; tanh(a+b) is not tanh(a)+tanh(b). Therefore output nullspaces, small column norms or approximate duplicates do not authorize pruning or a general hidden-basis rotation.

An all-zero output column or identical/opposite pair can supply a real-algebraic structural candidate. A subsequent weight edit would still need an explicitly frozen construction, exact serialization/norm admission and actual F64 policy/value verification. Wiring X83 through a reclaimed tanh unit would also require a causal and normalized-posterior decision proof; no raw-feature oracle claim is made here.

If no tested zero/merge pattern exists, the result excludes only these exact simple reclamation certificates. It does not prove the absence of all nonlinear body repairs or all original-architecture weight-space solutions. The audit never selects a smallest-norm unit for destructive replacement.

## Resources and evidence

At most2 RREF analyses,2 exact minor determinant checks,48-coordinate nullspace verification and one pass over4324 words. CPU limit30s,wall90s,512MiB memory and16MiB output; outer supervisor120s. No retry after a scientific terminal result. Any implementation failure is retained and cannot be called model infeasibility.

Full word signs, pairs, rational matrices, bases, minors and B projections remain private. Public output contains hashes, ranks/nullities, counts and the above scope. All source files and complete source seal are checked before and after the audit; input hashes are fixed before any analysis.

## X83 and the actual source boundary

The08 native body input concatenates43 public features,33 filtered mass coordinates and9 bank probabilities. The bank order is horizons[(tick+1).min(6),(tick+2).min(6),6] crossed with thresholds[-0.5,0,0.5]. Hence zero-based X83=43+33+7 is bank7, the strict coordinate>0 event at deadline6. Source:08c930228e141cbe92ed07a985ce25b303ced11d, src/mcp/weight_semantic/lib.rs SHA25680ee26764051a5822ae6815cf22923b04f2fd880beacf277c24bc5700d68825f. Probability reduction and teacher_posterior use different operation sequences; equality of their ideal event is not word parity. NormalizedLaw endpoint additionally applies row-sum factors and directed interval arithmetic; X83 alone is not an exact normalized oracle. This static audit does not recompute it.
