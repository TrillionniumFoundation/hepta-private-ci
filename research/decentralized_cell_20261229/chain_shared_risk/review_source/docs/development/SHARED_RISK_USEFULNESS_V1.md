# Shared-owner conditional risk accounting

Date: 2026-12-29, America/New_York. This is a bounded research component.
Its baseline is Chain commit `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`.
The original [multicontrol component](MULTICONTROL_NET_USEFULNESS_V1.md)
supplies the exact capital process and original SQLite transaction owner.

## Scope and ownership

A worker's local experiment database previously defined its own alpha sequence
and member-exposure table. Copying or independently opening such ledgers cannot
establish one shared campaign budget. This component closes the coordinated
accounting gap **only for participating views of one preserved owner database**.

The new `SharedRiskOwner` extends the original multicontrol ledger schema.
It reuses its existing `budget`, `trials`, `clusters`,
`members` and `control_state` tables, original allocation rule, prospective cluster
writer, exact arithmetic and comparison transaction. It adds an explicit owner
binding and a bounded roster of participating worker views. It does not create a
second operation journal, dispatcher, reward owner or installation owner.
Hepta's existing `kernel.operations` remains responsible for real operation
intents, outboxes and reconciliation. M11/learning.eval retains its integration
and evaluation responsibilities.

Each `WorkerRiskView` stores only derived historical observations. It accepts
no alpha parameter. Reservations, member exposure and evidence completion always
go through the preserved owner. Copying, replacing or evicting the worker cache
cannot create another allocation or erase the owner's exposure history.
The count of cached trials is bounded by 256; view identities are bounded by
65,536. These are count bounds, not claims about a small byte footprint.

Stored identities use fresh namespaces:

| Record | Namespace |
| --- | --- |
| Owner ledger and trial terms | `trnm-shared-owner-multicontrol-usefulness-v1` |
| Worker observation cache | `trnm-shared-risk-observation-cache-v1` |

The owner identity is included in canonical candidate terms; worker identity is
not. Thus identical terms submitted by two views name the same trial, while
changed candidate/control/sampling/cost terms require the next owner ordinal.
Distinct owner strings or view strings do not prove independent parties.
Old V1, V2 and multicontrol ledgers are refused, without migration or resetting
their budgets. Funding this fresh namespace requires accounting for earlier
expenditure outside this component; it must not silently reuse an already-spent
campaign alpha.

## Failure and reconciliation contract

The owner transaction is the authoritative commit. Cache refresh is a second,
disposable transaction. No distributed atomic-commit guarantee is claimed.

| Event | Durable meaning | Recovery |
| --- | --- | --- |
| Owner transaction fails before commit | All original comparator/trial updates roll back together; the prospective pending cluster remains | Retry the same trial and cluster |
| Process exits after owner reserve but before cache refresh | Trial and its alpha are already reserved | Reserve identical terms to recover the same trial |
| Cache write fails after evidence completion | Evidence is already committed; `CacheRefreshError.owner_committed` is true | Reconcile the original trial and cluster; identical completion is idempotent |
| Copied cache contains older evidence | Historical observation only | Query the owner, then refresh |
| Worker cache is missing | No automatic owner creation | Explicitly create a replacement cache bound to the existing owner |
| Owner database is missing or has the wrong binding/schema | Refusal | Restore the actual owner through its owner-managed recovery policy |

`cached_observation` explicitly returns `authoritative=False` and
`currentness_verified=False`. A current observation requires an owner read.
A caller losing an acknowledgement must not create a new candidate, risk owner,
or campaign identity merely to retry. The original cluster identity, ordered
member roster and completion payload are reconciled by the existing writer.

## Conditional familywise risk bound

This argument concerns conditional statistical rejection, not authenticated
utility, consent, physical work, economic profit or payment.

Let the preserved owner fund total risk \(a\in(0,1)\). It assigns ordinal
\(j=1,2,\ldots\) to each new canonical trial, atomically, and allocates

\[
\alpha_j=\frac{a}{j(j+1)},\qquad
\sum_{j=1}^{J}\alpha_j
=a\left(1-\frac{1}{J+1}\right)\le a.
\]

There is one such sequence for all participating views. An exact retry is the
same \(j\), not a newly funded test. The implementation's finite candidate cap
only reduces this sum.

For trial \(j\), let \(\mathcal F_{j,t-1}\) contain **all previously observed
information across the participating campaign**, including other candidate
outcomes, routing choices and scheduling decisions. The candidate, complete
controls, costs, margin and cluster rule are frozen before qualification. Under
the trial's composite null, assume there exists one fixed preregistered control
\(k_j\) such that at every evaluated cluster the candidate's conditional expected
net gain relative to that control is at most its margin \(m_j\).
The condition must hold with respect to this global information, including when
a candidate is selected adaptively from earlier results. A control selected
after looking at future qualification outcomes does not satisfy this premise.

For supplied enclosing measurement intervals the implemented conservative lower
gain \(L_{j,t,k}\) is no larger than the true gain. With loss in \([0,1]\), cost
in \([0,c_j]\), and cost weight \(\rho_j\ge0\), set \(b_j=1+\rho_j c_j\). The score

\[
X_{j,t,k}=\frac{L_{j,t,k}-m_j}{b_j+m_j}
\]

lies in \([-1,1]\), and its conditional mean is nonpositive under the corresponding
null. Each fixed or past-measurable stake \(\lambda_{j,t,\ell}\in[0,1/2]\) therefore
gives nonnegative capital

\[
M_{j,t,k,\ell}
=\prod_{s=1}^{t}(1+\lambda_{j,s,\ell}X_{j,s,k}),
\quad M_{j,0,k,\ell}=1,
\]

with conditional expected next capital no larger than the current capital.
The original implementation uses a fixed weighted mixture of seven dyadic
stakes and one stake computed from past completed scores. Its mixture \(E_{j,t,k}\)
has initial value one and the same nonnegative supermartingale property for a
null comparator. Stopping, interleaving views or inspecting earlier observations
does not remove the stated conditional-mean requirement.

The acceptance event \(A_j\) requires every frozen comparator to cross
\(1/\alpha_j\) at the same prefix. Consequently

\[
A_j\subseteq
\left\{\sup_t E_{j,t,k_j}\ge1/\alpha_j\right\},
\qquad
\Pr(A_j\mid\mathcal F_{\mathrm{reservation},j})\le\alpha_j.
\]

The minimum of comparator capitals is a simultaneous test statistic; it is
**not** asserted to be a supermartingale under the composite null. No
independence between comparators is required for the event inclusion.
For adaptive candidates the displayed conditional guarantee is an assumption
at their reservation histories, not a conclusion supplied by the database.
Conditional expectation followed by a union bound gives

\[
\Pr(\text{at least one false qualification among participating trials})
\le \sum_{j\ge1}\alpha_j\le a.
\]

No independence between candidates is used. The owner enforces a necessary
accounting premise: one non-restarted sequence and one retained exposure roster.
It cannot establish the probability model, honest labels, enclosing physical
costs, prospective sampling, truthful member identities, or absence of omitted
trials outside its scope.

## Behavioral evidence

The rebuilt source has eleven new SQLite controls, with final byte identities
and actual results in [VALIDATION.json](../audit/20261229-shared-risk-usefulness/VALIDATION.json).
They exercise shared candidate allocation, member exposure across views,
copied stale caches, an actual subprocess exit after owner commit, cache-write
failure after completion, rollback of all comparators before owner commit,
eighteen candidate reservations on six threads with separate SQLite connections,
cold reopen and missing files, schema/owner/view/type mismatch and view cap,
cache eviction, and all external-authority refusals after a statistical crossing.
Threaded reservations are not described as eighteen independent processes or
independent users.

The prior multicontrol and clustered suites, source-integrity controls and
project-boundary controls are run on this reconstructed checkout. They are
selected behavioral verification, not whole-workspace Rust/Clippy qualification.
No Rust/native file is changed.

The first transient executor and its unexported new files were lost during the
session. Historical initial eleven-test success, a missing sparse helper in the
first integrity invocation, and a timed-out boundary harness are retained as
historical observations only. The new source was rebuilt, separately identified,
and rerun. A missing final old boundary result is not upgraded to a pass.
See [EXECUTOR_RECOVERY.json](../audit/20261229-shared-risk-usefulness/EXECUTOR_RECOVERY.json).

## Remaining blockers

Whole-owner rollback, cloning an entire owner database, independent remote
custody and authentication, secure ordinary-product routing to that owner, and
reconciliation across separately funded owners remain outside this component.
The current owner is local SQLite; an owner string is a binding label, not
remote authorization. Participating views of one intact owner have a shared
budget; the entire decentralized network does not automatically inherit it.

All sampling, source/control authenticity, complete physical cost, Sybil
independence, permission issuance, adoption, useful-work authorization and
settlement flags remain false. Synthetic identities in tests are not users.

The unchanged Chain integration candidate fails its existing staged-publication
lineage gate. That same gate is rerun after the changes; no gate is weakened and
no reviewer authority is invented. The [publication record](../audit/20261229-shared-risk-usefulness/PUBLICATION_BLOCKER.json)
retains the observed refusal. This research patch is an uncommitted review
artifact until the actual source-lineage owner supplies a permissible path.
