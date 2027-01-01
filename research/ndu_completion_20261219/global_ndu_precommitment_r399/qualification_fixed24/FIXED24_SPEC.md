# Exact global NDU embedding fixed24 — SOURCE_ONLY finite qualification

This is a new independent menu. It neither changes nor imports any earlier qualification entry. No candidate, reference, owner, Python AST or import is executed during this preparation. The normal physical run remains root-owned and requires a distinct reviewed freeze.

## Frozen modules and entry

Runtime order: joint_moment_state, global_ndu_embedding, embedding_reference, qualify_global_embedding.
Entry: qualify_global_embedding.qualify(report), with a caller-owned fresh exact dict.

The original joint_moment_state.py is11423B/SHA2561287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db.
The original global_ndu_embedding.py is7665B/SHA25632a6ee97fa5073e332711003953eaeb74aee3085c917d5d4fe542bd910af4ae8, blob b3d01288a41cc1e590d05aea0f3e41819787d51d.
Both remain byte-identical. No change to Work256-bit/8192-operation admission is proposed.

Complete fixed menu:24 public entries,12 returns,12 exact refusals. Of these16 invoke embedding_value and8 invoke outer_grid_bound. Fifteen independent reference records comprise nine atomic point references, three grid-spacing references and three edit/counterexample references. The nine atomic references retain twelve probability/payoff rows. No square root, isqrt, log, exp, H, model, provider or old-qualification replay is called.

## Twelve normal calls

All numbers are exact Fractions. An Evaluation is (mean,second,variance). Every point's declared moments are checked independently against its fixed finite atoms before accepting the numerical comparison.

P01: deterministic Y=-1/2, beta=1,delta=1/12,eta=-1/2,lambda=1,box[-1,0]. G=-1/2, exact original J=-1/2, gap0.
P02: fair Y in {-1,0}, beta=1,delta=1/12,eta=-1/2,lambda=2,box[-1,0]. Moments(-1/2,1/2,1/4); lambda_star=2 has exact square witness; G=J=-7/12.
P03: same law,beta,delta and box, but eta=0,lambda=1. G=-3/4 and J-G=1/6.
P04: deterministic Y=-1/2 at exactly P02's beta/delta/eta/lambda/box. G=-25/48,J=-1/2 and gap1/48.
P05: fair Y in {-1,0}, beta=0,delta=1/12,eta=0,lambda=64,box[-1,0]. G=J=-1/2. This includes the exact beta0 and maximum-scale boundary.
P06: deterministic old Y=1, beta=delta=1,eta=-1,lambda=1,box[-1,1]. G=-1,J=1,gap2.
P07: deterministic new Y=0 at P06's common parameters. G=-1/2,J=0,gap1/2.
P08: deterministic old Y=0, beta=4,delta=1,eta=0,lambda=1,box[0,1]. G=J=0.
P09: deterministic new Y=1 at P08's common parameters. G=-1,J=1,gap2.

P10: outer_grid_bound beta1,delta1/12,box[-1,0], eta_j=-1+j/16 and lambda_j=1+j/16 for j=0..16. Meshes1/16, final lambda2, required and actual scale squares4, grid_pairs289, bound13/24576. The candidate performs44 checked operations; it does not solve289 inner problems.
P11: beta=delta=1,degeneratebox[-1,-1],eta_grid=(-1,),scale_grid=(1,). Both meshes0,pairs1,bound0,operations12.
P12: beta1,delta1/12,box[-1,0],eta_grid=(-1,-3/4,0),scale_grid=(1,5/4,2). Both largest gaps3/4,pairs9,bound39/512,operations16. The feasible witness eta=-3/4,lambda2 has gap1/64. This checks largest gaps, not average spacing.

For P10/P12 the grid reference uses mean=-1/2,lambda_star2,variance1/4; P11 uses mean=-1,lambda_star1,variance0. Their exact bounded moment support is checked separately. A reference nearest grid point supplies a feasible gap no larger than the analytic outer bound; it is not mislabeled an exhaustive optimizer or a general Bellman solver.

## Three additional proof references, without public kernel calls

EXACT_OLD compares P02 to P04 only after matching all beta/delta/eta/lambda/box inputs. The old gap is0; true J improvement1/12 dominates the common auxiliary improvement1/16.

APPROX_OLD compares P06 to P07 at one common parameter pair. Auxiliary gain1/2 is positive while true gain=-1. The old exact gap2 cannot be omitted. For old mean interval[15/16,1] and scale interval[1,9/8], the bound on the old gap is257/128. With evaluation allowances Eold=1/16,Enew=1/32, the accepted-gain lower bound is-205/128. Both simultaneous evaluation bounds and the old gap are subtracted. At these eta/lambda/beta values, raw-moment errors e_mu=1/16,e_q=1/32 give E_G=1/64, since the mean coefficient cancels exactly. These intervals and errors are fixed conditional arithmetic examples, not acquired statistical evidence.

ALTERNATING compares P08 to P09. Auxiliary optimization over the two declared deterministic policies chooses0, although original global NDU chooses1. This demonstrates a suboptimal alternating fixed point. The beta4 example does not assert beta*D<=1 and is not a counterexample to a stronger monotone Bellman theorem.

The original and candidate terminal distributions and every new cost would require independent physical admission in a deployment. This qualifier does not activate a policy.

## Twelve exact refusals and prefix requirements

Each input is retained before entry. Only exact ValueError with the stated message is expected; any different type/message or unexpected return fails the whole qualification without retry.

N01: Evaluation supplied as dict; "exact Evaluation required". evaluation_admission retains current=type.
N02: beta supplied as float0.5; "exact Fraction required". Parameter prefix retains current=beta; original float is type/repr evidence only.
N03: delta0; "beta or delta outside fixed support". Both admitted numeric beta1/delta0 and current=delta remain before payoff-box admission.
N04: Evaluation(0,1,0); "inconsistent evaluation moments". Two checked operations, recomputed_variance1 retained, no supported-variance calculation.
N05: Evaluation(0,2,2),box[-1,1]; "variance outside bounded moment support". Five checked operations and maximum_supported_variance1 remain.
N06: otherwise valid deterministic0 but scale65; "embedding parameter outside fixed support". Five operations and the accepted scale65/current=scale remain.
N07: mean=(2^128-1)/2^128,second=variance=0,box[0,1]; "fraction bit bound". Each scalar input fits the input gate, but the first mean-square denominator has257 bits. This is a validation-order test, not an admitted terminal law. Preserve one checked operation, maximum_fraction_bits257, both exact mean operands and absence of recomputed_variance.
N08: eta_grid is a list; "finite exact parameter grid required". Its fresh values/current/max-gap row is retained.
N09: eta_grid=(-1,0,0); "strictly increasing parameter grid required". Preserve accepted values[-1,0], current_index2, maximum_gap1 and two checked operations.
N10: eta_grid=(-1,-1/2) with box[-1,0],scale_grid=(1,2); "complete parameter interval endpoints required". Both grid rows complete, two operations, empty named-stage result.
N11: eta_grid=(-1,0),scale_grid=(1,3/2),beta1,delta1/12,box[-1,0]; "scale grid misses uniform variance envelope". Preserve required square4, actual square9/4 and eight operations.
N12: beta1,delta1/(2^255-19),box[-4,4],eta_grid=(-4,4),scale_grid=(1,64); "fraction bit bound". At operation6 the quotient64/[4/(2^255-19)] has259 bits. Preserve both div operands, maximum_fraction_bits259 and empty named-stage result. No scale-envelope acceptance is fabricated.

Refusal operation counts in this order are0,0,0,2,5,5,1,0,2,2,8,6, totaling31.

## Independent methods and exact accounting

The point reference evaluates the transformed expectation atom-by-atom, separately reconstructs mu/q and the central variance, and verifies a positive exact lambda_star square witness. It does not import the candidate or its Work. Its outer constant is independently written as beta*delta*(1-(lambda^2+1)/(2*lambda)). J-G and the nonnegative gap are then compared exactly.

The grid reference independently recomputes adjacent differences, endpoint coverage and the squared uniform variance envelope. A separately verified feasible scalar moment witness supplies one nearest-grid gap. It does not treat289 declared grid pairs as289 executed inner optimizations.

The normal checked work is9*19+(44+12+16)=243. With31 refusal operations the complete candidate journal total is274. Maximum observed fraction-bit diagnostic is expected259 due to N12. Reference arithmetic is separate and not misreported as Work or CPU instructions.

The complete report has24 calls,12 returns,12 expected refusals,15 reference entries/returns and12 retained atomic rows. It preserves exact return dataclasses, prepared_result fields, all candidate and reference prefixes, original input types and first/secondary errors. Recursively plain-converted Fraction values are left for the owner's exact rational serialization.

## Scope and next step

All examples are finite declared terminal laws. No real terminal law, confidence event, transition law, model update, paid computation cost or deployed policy is admitted. Exact old parameters or approximate-parameter allowances are explicit assumptions in the edit examples. Per-input and population NDU remain different objectives.

Root must first review this complete source and a separately adapted physical owner/freeze. The existing full133, full54 and prior actual menus remain unchanged and are never replayed by this entry.
