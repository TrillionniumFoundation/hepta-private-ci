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

