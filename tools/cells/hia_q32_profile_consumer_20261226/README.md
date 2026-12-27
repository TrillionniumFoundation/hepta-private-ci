# Fixed private consumer: complete V3 profile qualification

This bounded integration connects the actual fixed HIA service consumer to
**production Rust V3 validation and whole-candidate verification**. The frozen
17-profile batch passed: four coverage terminals, policy/context rejections,
numeric rejection paths, complete candidate identities/digests, sorting,
deduplication and coverage receipts were checked. This is a numeric research
qualification. It grants no production owner, Generator/Observer signature,
selection, model-mutation or adoption authority.

## Exact source and execution

The production revision is
`fb4f2d505a8c58edb96bdec8c684ca86bce675c2`, which includes the unconditional
empty-signal mutation-policy context check. The compiled generator source blob
is `dd301003fe18a0ccc7df2e946193eb47d5f50879`, SHA256
`964f1fc9ba5085871b17e3fad361f89aaad1ec4d9d6f2b6fa93d4400eb898d82`.
All 64 materialized production source/manifest files were checked against the
fixed Git blobs after compilation. Production files were not edited.

`prepare_runner.py` creates an isolated workspace from the exact production
crates and overlays only the research transport. `submitted.rs` parses the
returned candidate/coverage objects into the real Rust types and calls
`verify_generated_parameter_candidates_v3` and
`verify_generator_coverage_receipt_v1`. Generation/coverage rejection routes are
also re-evaluated through the actual production functions.

Actual toolchain: Rust 1.96.0, Linux x86_64. The recorded release executable has
SHA256 `26fc1d537720988b84cc7e41f555c8549c7c55372cb7abc129938ed793b4a233`.
`just fmt` and the locked offline build ran on `ai395`. Full argv, stdout,
stderr, terminal state and source manifest are retained under `evidence/`.
No old 102-profile result was used as an oracle for the new semantics.

The HIA side uses the previously qualified private consumer unchanged, source
SHA256 `0d482f405465bc42b7091f5b0f3b7ece8819dd43d86c3ddc4518162817d8c10b`,
against its task-owned slot and image
`89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.
Its fixed installation identity, exact ABI, retained build receipt, expected
generation and private journal are checked by that consumer. No caller-selected
executable or generic native function pointer is exposed.

## Host pipeline

1. The administrator pins the host source, Rust executable/source manifest,
   Python interpreter, consumer source/configuration and complete frozen input.
   The host verifies these bytes and snapshots the input before invoking Rust.
2. The first real Rust process validates/recomputes every profile. Non-arithmetic
   profile or policy errors stop that case before any native call. The two
   arithmetic rejection cases are deliberately exercised only as part of this
   frozen research protocol.
3. Canonical scale order and `(layer_id, parameter_id)` order determine the exact
   integer calls. The full profile digest and complete call list bind the
   consumer request. Empty signals/scales require no service invocation.
4. A fixed subprocess invokes the real private consumer. Its returned rows,
   exact arguments/order, image/generation/ABI, request digest, journal terminal
   entry and confirmed release are checked before numerical use.
5. The pinned research host reconstruction consumes only these actual rows.
   Its internal callback is an ordered observation reader, not an execution or
   authority callback. It recomputes trust-region filtering, deduplication,
   canonical candidate order, identities/digest and coverage. Entire objects or
   exact rejection variants are compared with the actual Rust result.
6. A second real Rust process parses the submitted reconstructed objects and
   runs the production verifiers. It also rejects candidate-identity tampering,
   changed artifact context and coverage-digest tampering where applicable.

The pre-existing research `canonical.py`/`host_generator.py` files are byte-pinned
dependencies reused for encoding and reconstruction. Their older empty-signal
policy behavior is **not** used as the new policy decision: the fixed production
Rust preflight rejects such mismatches before reconstruction. The old frozen
102-profile package is unchanged. Both Rust executions in this package use the
new fixed production source.

## Frozen cases and observed result

Before either the new Rust reference execution or native profile execution,
`freeze_profiles.py` wrote 17 cases. The exact `PROFILES.json` SHA256 is
`20523300999c1b454548d8d975fd689b68fa076445bb6ffc99bb4379965f6769`.
All integer transport is decimal text; source files and receipts retain exact
UTF-8 bytes without JavaScript integer conversion.

| Cases | Observed result | New native calls |
|---|---|---:|
| `update_unsorted`, `update_permuted` | Full generated/coverage objects equal despite independent input reordering | 8 |
| `clamp_deduplicates` | Three scales collapse to one update plus the explicit no-change candidate | 3 |
| `zero_eligible` | `ZeroEligibleSignals` with an explicit research gap label | 0 |
| `policy_disables_scales` | `PolicyDisabledUpdates` | 0 |
| `trust_region_rejects` | `NoAdmissibleUpdate` after an actual nonzero returned delta | 1 |
| `negative_subquantum_zero` | `NoAdmissibleUpdate` after actual toward-zero truncation | 1 |
| `native_overflow_before_zero_eta` | Actual native trap; Rust `Arithmetic` rejection | 1 |
| `host_trust_product_overflow` | Actual native `i64::MAX` return; host checked-u128 trust arithmetic and Rust reject | 1 |
| `duplicate_scale` | Actual Rust `DuplicateScale` before native work | 0 |
| Four policy-context substitutions, including three empty-signal cases | Actual Rust artifact/window mismatch before native work | 0 |
| `coherent_new_context` | `UpdateCandidates` for mutually consistent research profile/policy fields | 2 |
| `unexplained_coverage_gap` | Matching complete generated set; actual coverage rejection | 2 |
| `protected_parameter_surface` | Actual protected-surface rejection | 0 |

There were **19 new native calls: 18 returns and one trap**, across nine acquired
and released leases. One fresh-process replay delivered four stored observations;
those four are reported separately and are not counted as new native calls.
All nine released leases were subsequently passed to the actual service, which
rejected each with `E_HIA_LEASE`; these checks executed no native function.

The two arithmetic cases retain distinct traces. A generic `Arithmetic` label
does not identify the failure stage; the native trap versus successful native
return followed by host rejection supplies that distinction. The trapped
process's signal alone does not identify its internal trap cause.

The final report records 17 complete-result/rejection matches and 17 actual Rust
submitted-verification outcomes. Category assertions supplement these whole-object
checks; labels alone are not the pass condition. In particular, permutation
equality and the two-candidate deduplication result are explicitly checked.

## Replay, unknown outcomes and concurrency scope

Before each fresh case, the host requires the fixed consumer journal to have no
entry for its deterministic batch/case key. After the process returns, the exact
request and terminal observation must appear in the real SQLite journal. Only
the named replay control is allowed to reuse an existing complete key.

The private `profile-host.lock` serializes this host adapter. Fresh-run attribution
also assumes the task's private request namespace has no concurrent writer using
another consumer entrypoint. It is not a global atomic fresh-invocation proof
across every possible service caller. The actual finite run used its exclusive
task-owned namespace.

Each process intent is fsynced before launch. A timeout, unknown subprocess
outcome, nonzero exit or mismatched observation fails the host and is never
automatically retried. The underlying consumer fences unresolved acquisition,
invocation and release. No new key is silently generated to bypass that fence.
Failed/unknown runs retain raw transport events even when terminal summary
counts have not been populated; the event log is the evidence source for partial
work. Existing keys cannot be relabeled as a fresh qualification by rerunning
the same configuration into another output directory.

## Cost accounting and budget

The 60-second budget applies to the host execution phase after fixed-source/config
validation. It is cooperative and checked on successful completion; a final
45-second subprocess can exceed the remaining time, and failure paths may exceed
60 seconds. It is not a hard whole-process kill deadline or a bound on source
checkout, compilation, prior slot provisioning, artifact export or model work.

Each actual Rust/native/replay process records wall time, child user/system CPU
and cumulative child maximum RSS. Host wall/CPU measurements have explicit
scope. `COST_SOURCES.json` retains exact hashed source-setup, compile and inherited
service-provisioning receipts, including the earlier service attempt. The
service cost ledger is inclusive and overlaps its enclosing command wall time;
these intervals must not be summed twice. The separate lease-release audit also
records its cost.

External model/discovery costs are unavailable and explicitly marked incomplete.
There is no speedup, amortized net-benefit, learning or RSI claim. Reusing an
already provisioned service slot does not make its preparation cost zero.

## Reproduce and review

Use the exact repository revision above, the existing qualified private consumer
package and a new task-owned service state/namespace. Build the research runner:

```sh
python3 -B prepare_runner.py --repo /absolute/pinned/repo \
  --destination /absolute/new/workspace
cd /absolute/new/workspace
just fmt
cargo +1.96.0 build --locked --offline --release -p hepta-generator-v3-reference
```

The isolated workspace uses the recorded existing dependency lock. Production
Cargo/Bazel manifests are unchanged. The delivered `submitted.rs` is the actual
formatted compilation input; `BUILD_INPUTS_V1.tar.gz` preserves the original
pre-format transport inputs and frozen protocol. The runner source and source
manifest are also retained individually.

Provision and pin an administrator configuration with the new workspace/binary,
fixed consumer configuration and frozen batch digest. The observed configuration
and exact creation/run script are in `evidence/HOST_CONFIG_V1.json` and
`evidence/RUN_SCRIPT.py`; their historical absolute paths and service IDs must not
be treated as portable deployment configuration. Then run the fixed host:

```sh
python3 -I -B /absolute/package/profile_consumer.py \
  --admin-config /absolute/private/host-config.json \
  --expected-config-sha256 <pinned-config-sha256> \
  --profiles /absolute/package/frozen/PROFILES.json \
  --out /absolute/new/qualification
```

The actual main job was `1a2b6e17ebb-d253-3c88a`, terminal succeeded, exit 0,
complete output and no timeout/truncation. Final result SHA256:
`f9d345e5f3ed72a319b51639fe416785e581410ec80c4bfd3180014bb81eaf05`.
Release-audit result SHA256:
`dddaa6ffa4b9fd78d6fb281b95d0ae048868287de2f965251f254c40a5331d41`.

The change can be reviewed in two parts: protocol/source materialization and
typed Rust verifier transport, followed by the fixed private host and actual
qualification evidence. No existing production file or default backend changes.

## Remaining authority boundary

`numeric_profile_to_call_binding_verified=true` describes this frozen numeric
transport and verification. `production_admission_verified=false` and
`signatures_created=false` remain explicit. Synthetic signal, gap and frontier
labels exercise data consistency; they are not real owner observations or
continuity evidence. The coherent-context case proves field consistency only.

Agentd still needs an authoritative live profile/coverage producer, fixed private
transport registration, current owner/frontier admission and separate real
Generator/Observer attestations before its existing proposal/selection/adoption
chain can consume these observations. Neither the earlier standalone consumer
qualification nor this full-profile qualification supplies those missing inputs.
