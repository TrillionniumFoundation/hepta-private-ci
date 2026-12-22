# Action lotteries versus simultaneous output portfolios

## Result and scope

The proposed local vertex theorem is correct for a fixed action-conditional continuation law and the coverage-only simplex. It is not a shared-neural-parameter optimum, a proof of sufficient encoded state, or a statement that all mixtures are strictly worse.

Current J1 and J2 choose one of four control/refinement branches or STOP. J1 actually produces all four modal outputs in each productive branch; its action probabilities nevertheless are not simultaneous resource/output allocation weights. The Merton analogy needs a new control contract, rather than renaming q.

J1 registration83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd, core7df2baa1e8daac7fb930845b40462c78b96fcb2e and all results remain unchanged. No H, native, model, optimizer or ref action was performed. This current-family review adds no fixed22e9 coverage credit.

## 1. Exact local theorem

Fix a history and five action-conditional random continuation values V_a with finite second moments. Write mu_a=E[V_a], s_a=E[V_a²] and kappa=1/4. Changing the choice probabilities q leaves those conditional laws and continuation strategies fixed. Then the local mean-variance RHS is

T(q)=E[V_A]-kappa Var(V_A)
    =sum_a q_a(mu_a-kappa s_a)+kappa(mu^T q)².

Its Hessian is2*kappa*mu*mu^T, positive semidefinite. Equivalently, for0<=t<=1,

tT(q)+(1-t)T(r)-T(tq+(1-t)r)
 =kappa*t*(1-t)*[mu^T(q-r)]² >=0.

The coverage simplex Q={q:sum q=1,q_a>=1/16} has vertices
v^(a)=(1/16)*1+(11/16)*e_a.
The chosen component is3/4 and the other four are1/16. Every q is sum_a lambda_a v^(a), where lambda_a=(16q_a-1)/11. Convexity gives

T(q)<=sum_a lambda_a T(v^(a))<=max_a T(v^(a)).

Thus a maximizer can be taken at a coverage vertex. It is not pure deterministic action: all four other floors remain. Nor must every maximizer be a vertex. Equal action means and second moments make T constant, including on interior policies.

The original h(u)=9u/8+u³/64 has h'(u)=9/8+3u²/64>0. Maximizing U(q)=h^{-1}(T(q)) has the same maximizers. Monotonicity is sufficient; U itself is not asserted convex from that composition. The theorem is about q, not shared weights, logits, encoders or decoders.

## 2. Why covariance portfolios are a different object

For the lottery,

Var(V_A)=sum_a q_a Var(V_a)+sum_a q_a(mu_a-mu_bar)².

There is no simultaneous-holding term w_a*w_b*Cov(X_a,X_b). A selected branch may itself produce a joint output tuple, as J1 does; q still mixes branch distributions.

For a separately specified joint random vector X, fixed nonnegative w summing to1, and Y=w^T X,

E[Y]-kappa Var(Y)=mu^T w-kappa*w^T Sigma*w.

The covariance Sigma is positive semidefinite. This fixed-law, linear-aggregation objective is concave in w and can have an interior diversification optimum. If allocation changes the generated law, then mu(w),Sigma(w),fees and transitions also change; it is no longer automatically this simple quadratic. Heterogeneous modalities also need explicit task utility and compatible units before scalar aggregation is meaningful.

### Four independent Bernoulli outputs

Let X_1,...,X_4 be independent Bernoulli(1/2), with selection/allocation before observing outcomes. Each single-output lottery has mean1/2, variance1/4, and RHS7/16 regardless of its selection probabilities.

Uniform simultaneous w=(1/4,...,1/4) has mean1/2 and variance1/16, hence RHS31/64. The improvement is3/64. In fact T(w)=1/2-(1/16)sum w_m², and sum w_m²>=1/4 proves uniform allocation uniquely optimal for this toy law.

After the original h inverse, the two utilities are approximately.3880771400300971 and.4294554814185135. Fractions7/16 and31/64 are the mean-variance RHS, not transformed utility values. The checker supplies exact80-bit rational enclosures, not floating root finding.

The same marginals do not determine portfolio benefit. Four identical Bernoulli copies give uniform-portfolio RHS7/16; X=(B,1-B,B,1-B) gives1/2. Both have the same four Bernoulli(1/2) marginals as the independent example. Current J1 retains joint outputs within branches; that does not create an allocation-dependent transition law. This four-output example has no J1 STOP or resource gates and is not relabeled as registered J1 data.

## 3. Recursive Bellman conditions and explicit exceptions

Backward induction on a finite public-history tree requires fixed transition/observation/reward kernels, a fixed information structure with appropriate perfect recall, independent behavioral-policy choices at legitimate histories, and a monotone recursive aggregator. Identical public histories cannot receive different actors. A merged class requires the correct conditional posterior/kernel; equality of an encoder feature hash is not a sufficiency theorem. Additional shared-parameter, budget, quality or cross-history constraints must be retained.

Monotonicity holds on J1's admitted actual value domain[0,1]. For fixed probabilities p_i,

partial T/partial v_i=p_i[1-2*kappa*(v_i-mu)]>=p_i/2>=0.

Var(V)<=mu(1-mu) also gives0<=T<=1; h^{-1} maps this interval into[0,1]. Thus a larger continuation value cannot harm an ancestor. With independently selectable histories and no additional restrictions beyond Q, one can choose a maximizing coverage vertex at each node once downstream continuation laws are fixed. Equal-weight averaging of distinguished root values preserves that conclusion.

This is a finite tabular relaxation. No such enumeration is executed here. A nonrecursive global mean-variance criterion does not become time-consistent merely by being called Bellman; this argument uses the explicitly nested local CE/h operator.

The independent checker proves that omitted qualifications matter:

- Tied-row example, not actual J1: force the same q at two stages. Success1 requires action0 then action1; other terminals are0. Both stages use original CE and h. With all five floors, q=(13/32,13/32,1/16,1/16,1/16) has root RHS about.1190745606267212, exceeding all five coverage vertices, whose maximum is about.03319283869571171. Exact rational inverse intervals prove the inequalities. This shows failure of the vertex claim after dropping per-history policy independence. It does not assert this point is the exact optimum or reachable by J1's neural parameters.
- Hypothetical robust objective, not J1's actual objective: if success is action0 in hidden law1 and action1 in hidden law2, maximizing the minimum of the two scores favors the same balance. Its score1417/4096 exceeds the best coverage vertex's49/1024. A minimum of convex functions need not be convex.
- Hard constraints can remove the original five vertices. Maximization over the remaining feasible set cannot be certified by ignoring those constraints.

Original J1 selects a primary fine64-law objective; it is not the hypothetical min-of-laws problem above. Its other reconstructed laws enter diagnostics and quality requirements.

## 4. Actual J1/J2 interface findings

The seven-source binding checker verifies current core/evaluator/model/codec/registration equations and the relevant J2 route. It does not claim full semantic coverage of all those source files or replay their model results.

| Interface | Actual meaning |
| --- | --- |
| NeuralMedia.policy(h,remaining,mask) | Five softmax probabilities from1.5*tanh logits; no allocation vector. |
| J1 policy / law_rows | Normalize five positive F32 words; continuous q=(1+11p)/16, fine64 and Hamilton16 probabilities over the same actions. |
| J1 control(...,action,...) | One integer focus0..3. The selected latent block has scale1, others.25, before shared drift. |
| J1 build_tree / emit_four | Each productive branch emits and decodes all four heads, then feeds back all four outputs. J1 genuinely has joint multi-output branches, not only one generated modality. |
| leaf_law / recursive | STOP or selected action/innovation, followed by STOP/refine; complete73-leaf mass, public-history grouping and child/root h inverses. |
| codec.joint_quality | sum(four qualities)/8+min(four qualities)/2, followed by core depth fee and Q32 representation. This is not w^T X. |
| J2 submit(pre,selected,...,previous) | Only the selected modality is copied/overwritten/residually updated; three payload references stay fixed. Its route's residual alpha is within one modality, not four resource fractions. |

J1's public root key includes initial state words, mask and all four raw inputs. Its child key appends the chosen action and all four generated public payloads. Hidden innovation sign is not separately given to the actor. The same full public key must reproduce the same actor record. This is proper alias-sensitive information bookkeeping, not independent control of hidden duplicate outcomes.

ROOT reports8 distinct actual initial root classes and64 distinct child classes. This review did not rerun that raw-record reconstruction. No earlier unrelated59-alias count is transferred to J1. Distinct histories in one cohort still do not give a shared network independent knobs at each history.

The bounded actor is another restriction. In ideal real arithmetic, logits in[-1.5,1.5] imply p_max<=exp(3)/(exp(3)+4). The checker's exact positive-series bound exp(3)<21 gives6/85<q_a<16/25=.64. Thus the coverage vertices with component.75 are outside that ideal actor image even before the theta ball. This is not a uniform Torch-rounding bridge. Independently, the actual continuous reconstruction requires all five represented probabilities strictly positive, so that reconstructed q lies strictly inside Q; fine64/Hamilton rounding remains a separate map.

## 5. Actual registered constraints remain open

J1 uses all827123 shared F32 words, with exact squared radius1/64 against theta0. Training enables fusion adapter, policy, flow and heads. Changing theta changes both action probabilities and the decoded action-conditionals. The fixed-V_a premise does not hold along that complete update.

Acceptance also keeps all96 per-context/per-modality raw-restoration floors under all three laws, actual domain[0,1], distinct controls, the shared original sphere, and strict primary fine64 objective improvement. The objective is an equal-weight mean of eight root recursive values, not min across laws. The feasible set is not a product of independent coverage simplexes. A frozen-law vertex relaxation is not necessarily admissible or representable.

Actual codec/Q32 outcomes, reconstructed action laws and80-bit h intervals remain authoritative for acceptance. No failed slot, fee, radius, source pin or registration rule is changed by this proof.

Cached real encoder outputs and learned fusion are useful inputs. Exact transcript bookkeeping and distinct observed features do not prove that the latent is sufficient for future reward/cost/transition laws on new data. Full public history can define a finite control problem without that claim; a compressed Markov/belief-state model requires its own sufficiency or approximation contract.

## 6. A concrete missing simultaneous-allocation contract

A new family needs an actual entry such as

step(state, allocation[4], budget, joint_innovation)
    -> (next_state, four_output_artifacts, resource_receipt, observation).

This is a proposed interface, not implemented code. allocation must affect real shared transition/decoder work: for example token, audio-sample, image-resolution and video-frame work over a time interval. Specify exact units, remaining-budget dynamics and a separate STOP/termination rule. Neither renaming J1's action integer nor J2's fixed residual alpha supplies that contract.

Freeze a joint innovation law and task payoff before the experiment. Shared latent/noise can create actual covariance; independence is not assumed. If reward is a linear aggregate, define its units and weights. If it remains nonlinear joint quality, analyze that functional instead of importing the quadratic identity. Allocation-dependent distributions must retain that dependence.

Training must differentiate or approximate this controlled forward map and the same recursive/global objective. Admission must evaluate the actual serialized joint outputs, complete joint chance law, resource/cost receipt and global-root score. Public history records allocations, observations and remaining resource state. Frozen encoder, trainable adapter and shared theta each need an explicit scope.

HIA can help express allocation type/range/sum, budget conservation, history identity, full joint-output law and source-to-execution refinements. It cannot supply state sufficiency, covariance identification or stochastic-control optimality by itself. Existing J1/J2 registrations and positive/negative observations should remain intact; simultaneous allocation is a new, falsifiable control family.

## Reproduction

- Mathematical source2ac21fc48a6904a89cd21a35433b685b5706c4c8; function checkLotteryPortfolio(), no arguments.
- Complete86-check result7dcecf2b8978b7c742be526402b5f4ed679c0a36. Includes all16 equally weighted Bernoulli worlds, covariance, exact score fractions,80-bit inverse brackets, tied-row and hypothetical robust exceptions.
- Source interface checker4762c7ce622331783c0710f7ef4ff83a9c0c8017; function checkLotteryInterfaces(blobs,pinText).
- Complete27-check result14d371f40e0ddab4465a4eef75270d9bc3b46232 provides all seven input pins. blobs is Git-SHA→whole-UTF8-body; existing integrity helper ecfc9c63df9f85c23432d86c4249f37f9a4b88d6 provides pinText.

The general result follows from the analytic proof; finite exact examples test the distinction and expose invalid removal of assumptions. None is a new J1/J2 model run, global neural solution or full blocker closure.
