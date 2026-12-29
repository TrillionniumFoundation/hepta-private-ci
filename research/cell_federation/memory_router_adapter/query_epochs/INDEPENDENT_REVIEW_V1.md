# Independent review of QUERY_EPOCHS_V1

Reviewer: hcsn_circuit. Complete mathematical/lifecycle text review; no
arithmetic checker, Memory call, Cell update, native experiment or owner
transition was executed.

## Exact read binding

Source: /Users/qianqi/hepta-f83-continuation-20261227/query-epoch-design-v1/QUERY_EPOCHS_V1.md
Bytes: 13440.
SHA-256: e8960d1c8dfe5133e3b1b11777dae0f863156b8b064b34409685b9c93d0ee9ea.
Read job: 1a2bbede720-49c7-6378, exit 0. The complete 13777-byte JSON stdout
containing the source text was read; no missing output range.
The baseline mixed-read BOUND.md cited by the note is
ba1a85e6649134dcbc8b741844a5839988783d5e82d253e3d69103484f06f75e.
The preserved query-change draft is
81b2fecd203d7681a504506dc79a4078b2dd60c41dda5b6f230c38659626ed57.

## Mathematical result

The stated theorem is valid under its fixed-map, product-domain, joint
mixed-read gain, physical-error, coverage and age assumptions. Feature
reads need not equal value reads.

Center initialization gives E0 <= 1/2. The invariant physical floor is
epsilon/(1-alpha)=8/Q. For M >= that floor, alpha*M+epsilon <= M.
With x^t the prestate of transition t, its update publishes x^(t+1).
The first H-transition cover therefore improves the bound at T1=H.
From a bound holding at every time >= T_k, updates starting at T_k+D
read only bounded states. The next H-transition cover finishes at
T_(k+1)=T_k+D+H. Hence T_k=kH+(k-1)D is correctly indexed; the more
conservative k(H+D) is also valid.

The exact integer inequalities at k=12 and k=13 establish the first
crossing of this sufficient envelope. They do not establish a lower
bound on actual inference latency. The distinction between 78/52
logical transitions and 78/104 Cell updates is correct. The note
correctly avoids claiming contraction of the rounded map, semantic
task correctness, or continuity of tracking across query jumps.

## R1: context clock and global accounting

The phrase "completed global transitions" needs clarification before an
executable interpretation. If H4/H2 and D2 count this context's own
completed transitions, define a local tau_e with monotone embedding into
the global event/accounting sequence. Global source, risk and cost
history must not rewind. If a global clock across all contexts is used
instead, the actual per-context H must be re-established; arbitrary
interleaving does not preserve H4/H2 or its count.

## R2: observed failure and quiescence

In section 6.5, "fail" must mean observed terminal failure with governed
use confirmed quiescent. An error return, lost response or transport
exception alone does not establish cessation of the operation.
Unresolved workers and their relevant descendants/remote uses remain
accounted for and cannot authorize state reuse or completed revocation.

## Review disposition

No modification to the mathematical constants or conditional recurrence
is requested. R1/R2 are clock and lifecycle clarifications. Root accepted
both and will preserve V1 with a separately bound V2. V2 has not been read
as part of this report.

The current sixteen-transition adapter protocol and all old experiments
remain unchanged. This review does not establish that a query-epoch
entry point has been implemented or executed.
