# Normal regression plan — SOURCE_ONLY

Fixed preimage: 1dcf16b1e5c05787ab189c563d4bf74d0392bbef.
The exact before/after and new-file absence contract are in SOURCE_MANIFEST.json.

## Five new tests

1. auxiliary_values_change_owned_selection_and_survive_cold_replay:
   uses the existing feature receipt producer and real Cell owner pipeline.
   Original activation selects a. The declared all-negative table selects b.
   A forged a proposal is passed through the real durable commit API, must be
   rejected, and must leave journal bytes, witness and pending admission
   unchanged. The good b decision commits, cold-reopens and replays exactly.
   Changed upper-only table identity must fail the old journal header join.
2. auxiliary_context_and_complete_signed_table_are_bound_before_inference:
   a panic-on-call encoder demonstrates different observation, mask or
   checkpoint is refused before encoding. Missing/reversed intervals,
   zero rate and nested binding are rejected. Mutating a frozen definition's
   runtime budget invalidates its seal.
3. auxiliary_values_use_the_frozen_mask_canonical_ties_and_real_abstain_value:
   equal negative lower bounds follow canonical order; a masked action cannot
   win; an explicitly better negative Abstain value wins without an invented
   zero baseline.
4. auxiliary_late_readback_preserves_cost_and_forces_abstention_without_redispatch:
   an original successful feature return is left pending, then the journal
   cold-reopens. Recovery reads that same feature result once, without another
   execution. The late receipt is Abstain, keeps the original cost and survives
   another cold reopen.
5. auxiliary_role_binding_keeps_committed_observer_evidence:
   reuses the real role/profile fixture, applies the new auxiliary wrapper,
   commits b and obtains the original role observation digest. Cold reopen
   yields the same evidence; a proposal alone is insufficient.

These are controlled feature-interface fixtures plus real owner/journal/file
witness calls. They are not fresh neural-model runs or physical payoff tests.
None has been executed in this packet.

## Normal gate after root staging

Use the repository's real justfile and current locked toolchain. The exact
justfile is retained as support/justfile (Git 619dd8663edee70e2511edbaddcee80ebd811145).

- just test --locked -p codex-hepta-neuron
- just fix --locked -p codex-hepta-neuron
- just fmt --base <the actual parent immediately before these source commits>

Preserve standard default features, nextest filters/retries, cwd and fixtures.
Do not substitute a tiny custom harness. Record full stdout/stderr, exits,
source before TEST / after TEST / after FIX / after FMT and normal JUnit path.
A missing report is not reconstructed. A changed FIX/FMT postimage is not
called tested after formatting. Do not rerun existing scientific menus.

The new production portion is <500 changed lines and can be one source unit;
the sibling test/hook portion is a separate <500 changed-line unit. There are
no Cargo.toml, Cargo.lock, feature, dependency, HIA or protocol-wire changes.
Root owns ordinary branch refs, the concrete stage identity and the launch.
