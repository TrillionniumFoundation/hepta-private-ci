# V1 review clarifications: mode-specific refusal and guarded use

This additive clarification preserves all original V1 plan files at
350b71d18371f5c654087056c7973e968794068e and the nine arithmetic cases/code at
4799be704088a42c32e3ddce179ac0f0e8b32b9b. No thresholds, inputs, ideal maps,
integer algorithms, or earlier experiment outcomes change. The companion
PROTOCOL_CLARIFICATION.json refines future case B07 and the proposed local
authority timeline. No bridge/owner experiment has run under either version.

## 1. B07 has three different paths

The original future B07 shorthand combined saturation and unselected-head
edits. Its no_functional_change outcome must be read by explicit mode:

| Case | Exact construction | Expected first applicable refusal | Candidate predict calls |
|---|---|---|---|
| B07u | Four head bias words 8192 to 12288; same query; uniform mode | Uniform head budget exceeded | 0 |
| B07f | Same four-head construction; fixed-drive mode | no_functional_change after actual readout | 1 |
| B07x | Five real heads; edit only head 4; same query; uniform mode selects 0--3 | no_functional_change after actual readout | 1 |

For B07u the actual head API returns B=Q, so kappa B/Q=3/64 exceeds both
budgets. The planned early bound refusal occurs before candidate readout.
The mathematically true equality of the clipped frozen drives does not
require that this earlier validation path return an alias reason.

For B07f the head comparison still checks dimensions/feature compatibility,
but its numerical bound does not gate fixed-drive mode. One actual candidate
readout confirms u is unchanged; the canonical check refuses it and retains
the exact old pending record. For B07x the maximum bound over SELECTED real
heads is zero despite a changed complete artifact. The prototype's declared
passing-build path obtains one readout and then refuses the unchanged map.
The active readout is reused in all three paths; no new active call occurs.

A caller cannot use one mode's refusal to silently retry in another mode
and describe a single successful attempt. Explicit later requests retain
their separate modes, evaluation costs, and outcomes. A05 remains a hand
arithmetic statement about saturation, not a claim that uniform mode reaches
the alias branch. No new arithmetic case or retry is needed for this fix.

## 2. Authority guard begins before use, not only before publication

The current Memory port supplies no such guard. The following is the
proposed controlled harness contract, requiring all local authority changes
to use the same registry synchronization. It is not a production lease.

1. **Build.** Pin the requested active snapshot and immutable input bytes,
   then acquire the registry read guard before the artifact/port/model-use
   operations governed by that registry. Check both endpoint origins and
   the candidate input/source cut. Keep the guard through owned head-bound
   computation and any actual candidate predict_q12 call, output validation,
   clipping, and immutable origin assembly. An early uniform-budget refusal
   makes no candidate predict call. Release only after these operations have
   completed. This observation authorizes that build interval, not a later
   stage. A stale or later-revoked result remains an audit record; it cannot
   authorize adoption by itself.

2. **Initial owner construction or stage.** Acquire owner lock, then registry
   read guard. Check the current exact snapshot/active anchor and applicable
   origins under both locks. Hold them through the initial version binding,
   pending publication, idempotent response, or refusal. No out-of-lock build
   can silently rebase its parent. A fresh owner with a previously built
   origin also requires this new current check.

3. **Advance.** Acquire owner lock, then registry read guard BEFORE the first
   backend dispatch. Resolve/check the logical version, each actually used
   historical version, and used-origin state lineage. Keep both locks through
   every model-using call, complete return validation, final current checks,
   and the single state/version/history/lineage publication or poison
   outcome. A registry denial before dispatch records zero new backend calls.
   Checks limited to the end of a running batch do not satisfy this contract.

4. **Quiescence and release.** Backend work cannot outlive the use guard.
   Synchronous calls must complete; delegated local workers must acknowledge
   that the requested model work has finished, or have termination/reaping
   confirmed, before release. Failed or timed-out work keeps all actual
   prefixes and the old live values plus poison. If completion/termination
   cannot be established, use remains unresolved: no successful revocation
   completion or safe handoff is claimed. The first finite profile does not
   admit an opaque asynchronous backend with untracked continuing work.

Registry writers acquire only the registry write guard and never the owner
lock. They cannot update its authority revision during a protected use
interval. A local revocation therefore linearizes before the guarded checks
or after the finished model use and owner publication. A pending revocation
request is not recorded as completed while a use guard still blocks it.
The owner/source relationship and these synchronization rules must actually
be implemented and tested; a revision number alone is insufficient.

Build failure or stage refusal leaves live state untouched. Once advance
has opened its execution transaction, authorization/validation/backend failure
preserves old state, clock, active/pending versions and histories and records
poison. The monotone used-origin lineage remains separate from the P-window;
reader quiescence does not erase prior numerical influence.

This restriction supplies no global revocation latency or hard real-time
claim. Loss of the controlling process or an external authority service is
outside the controlled local registry guarantee. Production integration
requires a real owner/authority protocol covering those failures.
