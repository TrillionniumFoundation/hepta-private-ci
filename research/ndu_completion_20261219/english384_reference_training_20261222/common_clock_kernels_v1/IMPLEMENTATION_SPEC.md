# Common-clock implementation specification (cache draft)

No Git, H, host, network, compilation, candidate execution, fitting or model call
was made. No frozen atomic/nonzero/secant artifact is changed. Experiment
selection and the complete data runner remain pending Root review.

## 1. Source evidence and the exact change of objective

Already cached/read:
- english_pair_recursive.py, blob 9eba7447c4560f59cad159891e8945fe5d06cea5,
  19,787 B, SHA256 2bf64a1468843cdce058c8e67af72011b636be8a611fd3147bee1e55f383e5fa.
  L55-69 defines one atomic Phi. L240-249 applies Phi to EACH child before
  averaging. L88-97 has only history-length logical ticks, zero paid/completed
  masks, and terminal aggregate fees.
- english_recursive_saved_bridge.py, blob 4953784c3f23a693b508f1bba4ea1f4cdb40e0bb,
  16,206 B, SHA256 e94aa33b4fe90e07ca7fd2d9a98579b455b1f49449e8da9200b2be597fe4881b.
  L89-104 constructs 384+384+32 features, 320 rows and 896 Q*/64 targets.
- refit_recursive_critic.py, blob 338345bff06056641cb84c1b9cd7095a6adffe88,
  25,187 B, SHA256 4a532c95991e1dfa10854349afb26288be8f05408dfc1ed6c3fe3278e7700daf.
  L327-342 records actual saved integer readout: 2,560 heads,
  3,932,160 projection multiplies, 40,960 control multiplies and 1,280 scores.
- RECURSIVE_OBJECTIVE.json, blob a426a9c064df36b7c37155ff98f142593a99c0d5:
  one logical second per original Refine; common-scored-paid LR comparator;
  no live Emit/Cell/native execution or production failure-law qualification.

The current English ledger is FIVE-dimensional, not PEN's fifteen dimensions:
(encoder, task_reader, critic_reader, control, preference), limits (4,2,24,12,2).
At the post-prefix root, two encoder calls are already charged.
One four-score query consumes eight readers and four controls. A router must
share the original three-query cap, not be silently added beyond it.

Atomic Phi is y+a*y*(y+4), a=(4-P_L-P_R)/256.
It remains the accepted OLD objective. A NEW late-reveal continuous stage uses

E=exp(4*a*h), F_E(y)=4*E*y/[4+(1-E)*y],
backup = F_E(sum_child p_child*V_child).

This assumes held P and no new relevant observation during the stage, with
children revealed only at its end. Applying flow inside the mean is a different
filtration contract. General intermediate revelation needs additional nodes or
the full stopped operator.

Analytic example, a=1/64, equally likely children 0 and -2:
E Phi=-33/32, Phi(E child)=-67/64, difference 1/64.
For the exact map with E=3/2, E F(child)-F(E child)=2/15.
These are independent algebraic examples, not reruns of data.

## 2. Root, units, true P and service phases

The proposed root is AFTER both common prefix encoder packets have returned,
t=0. Both programs retain encoder count E=2 in the terminal fee.
This is a post-prefix continuation comparison, not yet the complete Episode
value before those two encoder operations. The Episode remains the NDU subject;
the two outputs and any Cells are internal components, not new NDU subjects.

One declared service unit is NOT a measured second. Deadline T=9.
Each Refine encoder, four-score query, P observation and one-side task head
takes one service unit. There is no free waiting action. Stopping introduces
no additional service unit; its actual bookkeeping CPU is not called zero.

Proposed finite held-P profile, from the five saved fit histories:
() -> (0,0)
L -> (-357643539,-303651694)
R -> (-266618437,-372192823)
LR -> (-769299571,-754489800)
RL -> (-701438381,-805585326)
All numbers are Q32. At successful Refine completion true P jumps according to
the ordered history, then is held until the next such completion.
This is an explicit NEW finite controlled-state assumption, not proof of a
physical continuous preference mechanism or learned human preference.
LR/RL are not merged. A constant-P=0 analytic control would be a separately
identified profile, never silently substituted.

A cheap program makes no P observation call, but its evaluated true P follows
the SAME state law. P_hat is visible to the learned controller only after its
paid P observation completes; before that it retains its previous value/age.
The pure draft models this service as revealing that finite world's true P.
It does not claim to execute the old learned preference model.
Because the table is history-determined, this profile does not create new
information for an unrestricted oracle.

Services reserve the full vector before launch: remaining->held.
Only a known matching completion/settlement moves held->used.
Every coordinate maintains used+held+remaining=limit.
Head paid bits and nominal invocation fees are set at start; prediction and
completed bits appear only on successful return.
Unknown settlement keeps held resources and an incomplete failure prefix.
No cleanup, credit, later output or success value is invented.

Completion at t=9 is committed first. A complete pair is delivered; otherwise
deadline terminates. A new service with t+1>9 is rejected before launch.
Declared end-of-service fault examples do not supply a production failure law.

## 3. Complete program menu and queries that really cost something

Ten independent fixed baselines B(h,end):
h in {(),L,R,LR,RL}, end in {EmitPair,Abstain}.
Their route is committed before any input-dependent routing computation.
Choosing the best fixed route separately for each atom using its labels is not
a free executable baseline. A deployment-level best fixed route, if selected
using fit data, must then be fixed for all later episodes.

Primary cheap comparator: fixed L,R,head0,head1, zero router/critic/P.
It takes four post-prefix units and has (E,H)=(4,2).

The NEW learned root query has four COMPLETE-successor semantics:
0: charged_compiled_LR, keeping the query charge, then fixed L,R,head0,head1;
1: Refine L, then P observation, then the paid continuation query;
2: Refine R, then P observation, then the paid continuation query;
3: Abstain.

At child queries the original four action meanings apply:
EmitPair, Refine L if unseen, Refine R if unseen, Abstain.
Keep the original legal mask and unique-maximum-else-Abstain rule.
Root action 0 is neither the old Emit nor the free comparator.
The new action-map must be a required typed artifact identity with new targets
and new weights. Old four-action weights cannot be relabelled as this model.

The root query replaces the first query of the dynamic program. It is not an
extra gate before an unchanged old actor.

| Program path | Units | E | H | Router | Critic | P observation |
|---|---:|---:|---:|---:|---:|---:|
| independent fixed LR | 4 | 4 | 2 | 0 | 0 | 0 |
| root query -> charged fixed LR | 5 | 4 | 2 | 1 | 0 | 0 |
| root query -> L -> query -> R -> query -> Emit | 9 | 4 | 2 | 1 | 2 | 2 |
| root query -> L -> query -> Emit | 6 | 3 | 2 | 1 | 1 | 1 |

An EXTRA gate followed by the complete unchanged old dynamic LR would need
10 units and 4 queries (32 readers/16 controls), so the present caps reject it.

At every learned query input in this restricted grammar,
t_pre=3*len(history), t_post=t_pre+1, completed=paid=0, and prior query count
equals len(history). Thus clock/budget/phase are functions of the existing
ordered history and budget at learned query boundaries. The existing full
800 features can be reused WITHOUT overwriting unknown control slots.
This does not hold for general latency, extra queries, waiting, queries after
partial outputs or arbitrary restoration; those need a new typed feature.
The new target table can still have 320 rows/896 legal slots, with the NEW
root semantics. All other phase states remain explicit in the DP.

## 4. Finite DP, computational permissions and partial outputs

State includes: the same joint-atom conditional support; complete visible
transcript; ordered history; integer clock; true P and P_hat/age; program mode;
actual paid query ticket and returned four Q32 words; five-dimensional ledger;
pending service/start/duration/held P; paid/completed masks; two predictions or
None; first error and terminal reason.

Mathematical measurability does not grant free computation. A deterministic
score can be measurable from known features and weights while the executable
program is still forbidden to use it until the paid query has returned.
The offline oracle's labels, scores or optimizing table are not an online
register. DP max is allowed only at an admitted paid choice node. A fixed
program node has its forced next instruction, not a free input-dependent max.

Forward construction uses the actual joint support and operational state.
Backward order uses remaining clock plus the finite service/choice phase rank:
- services have strictly positive duration;
- an instantaneous paid selection consumes its ticket and must schedule a
  positive-duration service or terminate;
- no zero-time cycle, repeated refine or repeat payment of a side is permitted;
- same-law positive child multiplicities precede the held-P flow;
- continuation never reads unseen feature/task/prediction fields;
- all score choices are from the complete legal menu.

Emit0 and Emit1 are separate ordered services. If the latter fails, retain the
first completed output and all paid charges.
Terminal algebra covers completed masks 00,01,10,11. In the primary fixed
Emit0->Emit1 grammar, 10 is unreachable and must be labelled as such; a
standalone algebra check is not evidence that the program produced it.
Missing/failed outputs have error 1; a completed output retains its prediction
and its actual error. No later failure clears an existing output.
This is the explicitly proposed partial-output terminal contract, not a claim
that the old atomic catalogue already included it.
Unknown resource settlement does not produce a successful terminal assessment.

For the nominal-success data graph, a conservative per-atom flow count is:
queried grammar: 14 query-target flows + 4 adaptive Refine + 4 P services
+ 8 child Emit heads + 4 root compiled-LR services = 34;
ten independent fixed programs: 22 service flows in total.
For 64 atoms the bound is 3,584. Observable-group sharing can reduce work but
does not authorize deleting structural feasibility constraints or changing law.
The core's provisional caps allow 4,096 flow calls, 196,608 Taylor terms,
262,144 child entries, 32,768 state transitions, 4,096 selectors,
2,000,000 bounded rational values and 4,000,000 guards, at 8,192-bit results.
The full adapter must verify this enumeration before a fit. Additional failure
profiles or other program grammars need a new count; no silent truncation.

Risk follows the actual same policy and child probabilities WITHOUT Riccati
secant weights. Do not change mu separately at different nodes.
This proposed empirical fit experiment does not establish general recursive
robustness by checking a few root-law vertices.

## 5. Fees and exact break-even conditions

Counts mean attempted nominal service invocations; partial accounting is kept.
C = E/32 + H/1024 + (R+Cq+Np)/4096,
where R is router, Cq critic query and Np P observation.
G=-(eL+eR)-C. The caps imply G in [-8717/4096,0], inside [-4,0].
The common prefix encoder count E=2 remains in both records.
Fees enter terminal G ONCE; the Riccati driver is not a second physical charge.

For f=0 and the same atom:
Delta U =
 (e_beta,L+e_beta,R-e_pi,L-e_pi,R)
 +(E_beta-E_pi)/32 +(H_beta-H_pi)/1024
 -(R_pi+Cq_pi-R_beta-Cq_beta+Np_pi-Np_beta)/4096.

A gate that eventually takes the otherwise identical cheap route still loses
its query fee, 1/4096. Saving a refine must pay for every additional query/P/head
or error difference. A branch called "baseline" is not a cost refund.

For a held-P, no-intermediate-revelation gate stage:
Q_gate(s)=F_Eg(sum_z p_z V_post(s,z)).
The post value already includes the gate fee in its terminal ledger.
Since F is strictly increasing and F_(1/Eg) is its inverse on [-4,0],

Q_gate(s)>V_beta(s)
iff sum_z p_z V_post(s,z)>F_(1/Eg)(V_beta(s)).

This is the exact nonzero break-even test. Root gains and both risks must then
be combined under the SAME root law.
Only the special case with constant P and no further revelation before terminal
can be collapsed to comparing
F_exp(4aT_pi)(-L_pi-C_pi) against F_exp(4aT_beta)(-L_beta-C_beta).
Do not use that simplification for a general branching/held-P tree or just
subtract a constant fee from an old nonzero gain.

Physical offline CPU/reader/operations/read bytes are recorded separately.
Cached replay is not a live encoder, task or P call. Zero critic/P baseline does
not mean zero scheduler/bookkeeping CPU. No service unit is advertised as a
measured second, energy or monetary price; no HIA/FMA/native speed claim.

## 6. Before the two common prefix encoders

The present root is post-prefix. Full Episode comparison needs the actual
common prefix stopped operator, not just E=2 in terminal cost.

For a held-P late-reveal prefix node define
m_pi=sum p V_pi,child and m_beta=sum p V_beta,child. Exactly,

F_E(m_pi)-F_E(m_beta)
 = kappa_E(m_pi,m_beta)*sum p*(V_pi,child-V_beta,child),

kappa_E(x,y)=16E/[(4+(1-E)x)(4+(1-E)y)] > 0.

Propagate p*kappa along the actual common prefix tree. General intervening
information needs the correct single positive Gamma transport.
A positive UNWEIGHTED post-prefix mean alone is insufficient.

Analytic counterexample: two equal-probability boundaries have
(beta,pi)=(-1,-11/10), (-3,-289/100). Their after mean gain is 1/200.
Passing each through the same F_(3/2) gives mean gain -160/11011.
This E is an analytic example, not a claimed measured prefix parameter.

An implementation needs the true pre-prefix observable root groups, request
information, prefix ordering/durations/returns and failure law. It cannot infer
that kernel from the current 320-row post-prefix table alone.
Statewise nonnegative differences can pass through a positive common operator;
a merely positive unweighted mean requires the actual weighting audit.

## 7. Numerical enclosure and finite explosion boundary

For y in [-4,0], a in [1/128,3/128], h>=0:
d=4+(1-E)y>=4. F preserves the box; F'=16E/d^2>0,
F''=32E(E-1)/d^3>=0, and F_E1 composed with F_E2 is F_(E1E2).
There is no finite explosion in this direction/box. Outside it, y>0 has a pole
at log(1+4/y)/(4a). Reject out-of-domain values instead of clipping a pole away.

The draft uses no floating exp. u=4ah<=27/32; sum terms 0 through 48, with
tail <= term49/(1-u/50) < 2^-192.
For an interval [ylo,yhi] and E interval [Elo,Ehi], F increases in y and decreases
in E on this box. Hence use [F_Ehi(ylo),F_Elo(yhi)] and round OUTWARD to Q96.
This is a certified enclosure, not an exact finite-Fraction representation of exp.

A stage-width bound is Ehi*input_width+(Ehi-Elo)+2*2^-96.
Transport errors on the same actual clock, at most nine units on any path.
Do not sum different worst-duration paths and then claim their sum is <=9.
The source caps are proposed finite limits, not measured wall-time guarantees.

## 8. Data, targets, training and exposure-aware evaluation

1. Freeze the clock/P/program profile, same-law conditional construction, fee
   units, numerical enclosure and all baselines before any new CAL/TEST read.
   Candidate P table comes only from the accepted fit history evidence.
2. Use original FIT64 packets with full 384-dimensional vectors, fixed task
   scores, training labels and saved P evidence. No encoder/task/P training or
   old scientific rerun. Labels belong only to supervised targets/offline
   assessment, never to actor features or routing registers.
3. Group over the whole root law by genuinely visible transcript and complete
   program state. Do not group by secret family ID/outcome or independently
   normalize/paste different mu at children.
4. Construct a NEW continuous common-clock teacher on the phase graph.
   Learned query boundaries still give 320 by 800 features and 896 legal targets,
   now with the new root program semantics. Use complete unshifted utility.
   Divide a chosen target by 64 exactly ONCE at the fitting interface.
   Save operator enclosure, chosen rational representative and binary64
   conversion separately.
5. The next actual experiment may contain exactly one preregistered 200-update
   critic fit, eight typed exports and its fixed saved readout. The accepted
   old task/P/encoder weights remain unchanged. No implicit second fit or
   old 640-forward replay.
6. A fit on all 320 states has the same typed readout dimensions as the old
   API, but new objective/action-map identities and new weights. Actual integer
   readout counts and nominal per-episode calls are distinct ledgers.
7. Compare the fixed queried policy with all ten fixed complete programs and
   the primary cheap LR under the same root law, clock and true-P transition.
   Save every state/trajectory, partial outcome, budget, fee, risk and negative
   result. A DP optimum is a theoretical benchmark, never the execution policy.
8. CAL32/TEST32 have already been exposed. They can only be fixed
   exposure-aware diagnostics. Recommitting predictions cannot restore
   unseen-IID status; their outcomes must not select clock/menu/loss/threshold.
9. A genuine prospective synthetic test needs a separately frozen
   family-disjoint heldout manifest/renderer and labels escrow. Freeze
   weights/profile first, commit all predictions before labels, and separately
   count any needed fresh encoder calls. No natural-population claim follows.
   That new-data experiment is not included in this draft's authorization.

Typed bundle must bind: objective/flow profile, post-prefix root, service clock,
deadline, true-P transition table, root action map and child action map,
legal/clip/tie profile, resource/fee profile, complete baseline catalogue,
target scale and target enclosures, training algorithm/step/constraints,
eight head/control pins and full input provenance. Unknown new values remain
null; merely accepting a constructor is not numerical qualification.

## 9. New anchored-contrast loss is a separate algorithm decision

The companion affine_coupled_objective.py and COUPLED_OBJECTIVE_PROOF.md define
a proposed new objective on UNCUT REAL AFFINE predictions, not clipped Q32:

e_ia = theta_a^T z_i - y_ia,
F = (1/N) sum_i [sum_a(e_ia-mean_A e_i)^2
                 + kappa*|A_i|*(mean_A e_i)^2]
    + lambda ||nonbias weights||^2.

Candidate kappa is fixed at 1/4, positive. This changes the fitting loss and
normalization to uniform row weight 1/N; it is not the accepted old
per-column n_j-normalized objective. It leaves true NDU targets/utility unshifted.

The exact joint Hessian, sum-of-operator-norms bound, Gershgorin bound, product
constraint checks and actual rounded full-objective nonincrease are in the
companion. No old separate L_j is used for the new joint gradient.
The companion does not claim a generated proposal is verified as a gradient
step, and does not include a full fit loop. The frozen future proposal routine
must supply that linkage and finite work plan.

Actual teacher -> binary64 target -> affine prediction -> typed export/readout
-> original clip/scale/Q32 -> tie selector remains a separate error chain.
Common offset invariance of uncut ranks is not execution invariance through clip.
Never recenter true recursive values or silently change the original scorer.

This proposed coupled-loss fit is NOT automatically an additional fit after an
unchanged-loss fit. Root must select one explicit registered algorithm for the
next experiment. No comparison sweep on CAL/TEST is authorized.

## 10. Fixed analytic boundary plan (not executed)

These are independent exact expectations for a small future pure check.
They are not synthetic model results or substitutes for actual qualification.

A. Mobius algebra:
F_1(-1)=-1; F_(3/2) composed with F_(5/4) at -1 equals -20/13;
F_(2/3)(F_(3/2)(-1))=-1; endpoints -4 and 0 are fixed.

B. Filtration:
atomic early/late values -33/32 and -67/64, difference 1/64;
exact E=3/2 early/late difference 2/15.

C. Exponential enclosure:
u=0 returns [1,1]; u=27/32 enclosure lies in [1,3), tail <2^-192;
flow maps the endpoint box to itself without rounding outside it.

D. Complete baseline/query fees, using fixed protocol prediction tokens:
independent LR finishes at t=4 with E4,H2,R0,C0,P0,
zero-error G=-65/512;
query->compiled LR finishes at t=5, same outputs, G=-521/4096;
difference exactly -1/4096. Reader/control resources differ by 8/4.

E. Full queried LR:
root/L/child/R/child/Emit chronology finishes at t=9, masks=3,
E4,H2,R1,C2,P2. Zero-error G=-525/4096; compared with identical
cheap outputs its f0 difference is -5/4096. All three query reservations fit.

F. Second-head failure:
after left completion, right start gives paid=3, completed=1.
Known full settlement retains the left prediction, head count2 and G=-577/512
if left was correct and right is missing. Unknown settlement preserves held
and fails terminal-assessment admission instead of inventing success.

G. Four completed-mask terminal algebra:
check 00/01/10/11 separately; main Emit0->Emit1 right-only state is explicitly
unreachable. A generic terminal record for it is only an algebra fixture.

H. Limits:
reject y outside [-4,0], P outside its box, duration>9, a fourth query,
or a mismatching held reservation. No component is repaired/zeroed silently.

I. Common prefix:
after mean gain 1/200 versus -160/11011 after the two F_(3/2) branches;
positive secants reproduce both differences exactly.

J. Coupled objective:
N1,d1,x1,all actions,lambda0,kappa1/4 gives L_op4,
Gershgorin11/2,trace13,eta1/4, same-action H entry13/8,
different-action entry -3/8. Starting weights0,bias1/32 gives
loss1/1024; exact update weights -1/256,bias7/256 gives 9/16384.
This checks a JOINT objective, not four independent updates or clipped loss.

## 11. Current deliverables and explicit remaining work

Cached callable pure source: common_clock_reference.py.
It implements interval flow, exact common-prefix secants, paid service phases,
five-dimensional reservation/settlement, query tickets/selection, fixed and
queried complete programs, partial-output/failure accounting and terminal G.
It does not import a model or read data.

Cached objective source: affine_coupled_objective.py.
It evaluates exact unclipped affine loss/gradient, selected Hessian entries,
joint bounds and actual rounded-candidate acceptance. No fit loop or clip.

The pure phase state currently records program/history/clock/accounting, not full
feature payloads or the entire returned-word transcript. The future adapter must
retain those original events and use them for conditional grouping; it must not
merge states using only the compact phase state.

The actual whole-data graph/teacher adapter, a chosen complete fit proposal
routine, parent constraint/ridge source linkage, raw input bindings,
once-only boundary check runner and experiment materializer remain future
source work. The old original helper body/pin must be read at an authorized
window before declaring those API joins complete.

Before a complete Episode claim, the actual common prefix kernel/clock/failure
contract must also be supplied. Before a physical live claim, measure and bind
the real services/Owner/return prefixes. Before production or population claims,
supply the corresponding actual data and approval; this draft creates none.

All new teacher/fit/model/readout/H/quality/adoption fields are null or false.
Old accepted and negative results stay unchanged. Root alone selects the next
experiment and schedules any source publication or execution.
