# Cell and physical prompt state binding follow-up

Base: `18ea0b5a72293dd3614c15cf51e92516dec8a956`. This is a follow-up to the
normal two-parent #8802 merge `ce5e381c361ef9de9af9cfabea5a2524b0292869`.
The earlier merge review correctly recorded the Cell/physical state contract
as unresolved at that commit. This change addresses that contract in the active
source path; it does not retroactively change the earlier validation record.

## Original conflict

The committed Cell completion required the policy state to equal the witnessed
checkpoint/readset state. The physical prompt route independently required the
policy state to equal `prompt_conditioned_state_digest_v1(actual neural output,
actual prompt stage)`. Enabling both routes therefore failed their incompatible
state checks. Editing an already returned policy, skipping either check, or
quietly selecting the supplied sparse policy would not preserve either contract.

## Implemented composition

`AgentdCellPolicyStateBindingV2` explicitly distinguishes `Committed` from
`PromptConditioned`. The actual canonical owner derives the latter from its
retained, validated prompt delivery, before invoking the Cell stage. This value
is descriptive binding data and grants no signer trust, commit authority or
external effect permission.

Sparse, MEM, and fixed Sparse/MEM scorers receive the state contract through
`score_committed_v2`. Their completion constructors derive the required state
from the actual witnessed checkpoint/readset and the actual neural feature
digest, and require the returned request to contain that exact value. They still
check original input/template identity, candidate identity, assignment
distribution, feature commitment, and the original runtime commitment payload.
Returned requests and signatures are never rewritten.

Each opaque completion privately records the state contract. The canonical
consumer requires that contract to match the retained prompt that it selected,
in addition to the existing scope, input, and template checks. The existing
physical predecessor and prompt-conditioned state checks remain unchanged.
The final predecision boundary still captures and binds semantics against the
actual completed policy before the Intuition decision.

Existing V1 scorer and stage implementations continue through `Committed`.
Their default V2 methods explicitly refuse physical composition. A caller cannot
silently downgrade a physical request to an old scorer or substitute a
completion produced for another prompt. The real Sequence Cell worker forwards
the explicit contract through its original dispatch/readback and completion
path; its parameter/currentness checks remain in place.

The existing frozen preparation deadline, context deadline, stage deadline,
writer custody and bounded worker are retained. No new deadline is taken from a
later I/O boundary. Physical Sparse owner execution is driven to its original
terminal result in the managed worker and a late result is rejected without
dropping the owner work prematurely.

## Added regression coverage

`physical_cell_requires_original_prompt_bound_completion_and_cutoff` constructs
actual registry admission, context compilation and prompt delivery using an
isolated test authority. It generates a fresh ProductQualification and use
attestation bound to that actual context. Its four cases exercise successful
composition, legacy-stage refusal before dispatch, rejection of a real
completion for another prompt, and rejection of an expired frozen cutoff even
while the provider context remains live. Success checks the consumed original
qualification, physical context attachment, original RunStart, and deny-all
authority posture.

`legacy_scorer_refuses_physical_evidence_without_entering_old_scoring` uses real
committed features, verifies that the V1 default does not call old scoring for
a physical contract, and verifies the old committed entry still calls it.

`physical_mem_policy_binds_original_checkpoint_and_prompt_across_cold_readback`
checks the real retained MEM result, exact prompt binding, rejection of another
prompt/committed label, unchanged cold-read policy/checkpoint, no additional
native fixture calls, and no additional owner writes on replay.

`physical_composite_policy_binds_fixed_readset_without_writing_original_owner`
checks the actual fixed current readset, exact prompt binding, rejection of
another prompt/committed label, repeat stability, unchanged journal/witness
bytes, and no additional native fixture calls.

All pre-existing deadline, pending-owner, currentness, template, scoring, and
ordinary committed-path regressions remain registered. Test scorers still use
explicit unqualified placeholder learning evidence; these tests establish no V3
production qualification. Test-only prompt admission keys and grants apply only
to the synthetic local fixture, not to any production owner or external use.

## Validation status and commands

Local `git diff --check` passed. A limited Pygments-based scan found balanced
Rust delimiters and existing registered module paths across the 23 changed/new
Rust files. This is not a Rust compiler or type-checking result.

`just fmt` and the targeted `just test` command could not run: this cloud
executor has no `just`, `rustc`, `cargo`, or `rustfmt`. Both attempted `just`
commands exited 127. Compilation, formatter output, Clippy and actual Rust
regressions remain pending on the root agent's capable validation host.

Run the new tests on the final combined candidate:

```sh
just test -p codex-hepta-agentd --lib -E 'test(physical_cell_requires_original_prompt_bound_completion_and_cutoff) | test(legacy_scorer_refuses_physical_evidence_without_entering_old_scoring) | test(physical_mem_policy_binds_original_checkpoint_and_prompt_across_cold_readback) | test(physical_composite_policy_binds_fixed_readset_without_writing_original_owner)'
```

Run the affected existing boundary and compatibility suites:

```sh
just test -p codex-hepta-agentd --lib -E 'test(intelligence_product::tests::cell::) | test(intelligence_product::tests::selected_evaluation::memory::) | test(intelligence_product::tests::selected_evaluation::composite::)'
just test -p codex-hepta-infer-worker-host --test sequence_agentd
just fix -p codex-hepta-agentd -p codex-hepta-infer-worker-host
just fmt
```

No Cargo manifest, lockfile, HIA source/ref, NDU integration module, permission
gate, production signing key, or deployment configuration was changed by this
follow-up. Existing integration-wide Rust and Bazel gates remain required; the
source implementation alone is not a claim that those gates have passed.
