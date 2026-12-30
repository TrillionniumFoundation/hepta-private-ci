# Granite97 V3 shadow CLI: original-source and independent-review admission

**Research only · DENY_ALL · No selected model, no FinalUse, no network, no effects.**

This adds an executable **native Rust command** on top of the existing
producer [#2388](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/2388),
independent physical review [#2392](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/2392)
and imported V3 multi-Cell Reader [#2393](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/2393).

The CLI is deliberately **not** another model loader. Given four
*independently admitted* absolute-path files, it checks exact source/model/review
bytes, loads immutable V3 Q24 token rows into the real Rust Cell Reader, then
prints a bounded **source-free** JSON response. The file names and the CLI
are not proof that any model was run. Review JSON's forward/timing numbers are
still labeled as **claimed**.

## Required inputs, separated by owner

The original source is one complete UTF-8 file containing the *entire*
question, all ordered options and admitted context. The producer export is the
exact create-only file from the genuine pretrained Python encoder. The physical
review is the exact create-only, separately executed output of
`granite97_v3_independent_review.py`. An independent data/model owner must
freeze and attest both file SHA-256s, original source SHA-256, the model
material SHA-256 and **all** model preprocessing/adapter identities *before*
the Rust program consumes any inputs. Do not build or "approve" the
admission using values copied from untrusted export/review bytes.

The fourth file is this external owner's **data-only** JSON admission.
Its fields, all mandatory and no unregistered extensions allowed:

```json
{
  "schema": "hepta.stem.granite-v3-local-admission.v7",
  "principal_id": "research:principal-a",
  "purpose_id": "stem-reasoning",
  "scope_id": "research:granite97-public-v9-cache",
  "preprocessor_digest": "<independent research policy record SHA256>",
  "source_frontier_digest": "<independent research frontier record SHA256>",
  "generation": 7,
  "authority_epoch": 2,
  "material_digest": "<independently pinned 64-digit lowercase SHA256>",
  "source_digest": "<independently pinned original bytes SHA256>",
  "complete_input_digest": "<independently pinned complete original tokens SHA256>",
  "tokenizer_digest": "<original tokenizer asset profile SHA256>",
  "normalizer_digest": "<original normalizer profile SHA256>",
  "quantization_digest": "<original FP32-Q24 profile SHA256>",
  "preprocessing_digest": "<original full preprocessor profile SHA256>",
  "adapter_digest": "<identity/modality adapter profile SHA256>",
  "export_bytes_digest": "<the exact create-only export-file SHA256>",
  "independent_review_bytes_digest": "<the exact separate review-file SHA256>",
  "maximum_expires_at_ms": 1790000000000,
  "maximum_attention_pairs": 500000,
  "heads": [
    {
      "cell_id": "cell:a",
      "attention": "causal",
      "query_q24": [0],
      "key_q24": [0],
      "value_q24": [0],
      "local_q24": [0],
      "bias_q24": 0
    }
  ]
}
```

The above is **schema illustration, not valid physical admission**:
all SHA placeholders must be independently verified exact digests,
`maximum_expires_at_ms` must be in the *current* source owner TTL,
and each listed weight array must have **384** Q24 coefficients rather than
the one-element abbreviations above. Up to 32 independently parameterized
Heads may be activated at once. Each Head candidate's materialized digest
includes its Cell name, all frozen model/preprocess identifiers, attention
policy and every coefficient. The scalar Q24 Reader must not be called an
actual trained Transformer Head or claim reasoning generalization.

## Execute at the frozen real source

```bash
# On a prepared host with the original exact source, export and reviewer files:
cargo run --locked --manifest-path codex-rs/Cargo.toml \
  -p codex-hepta-infer-worker-host --bin hepta-granite-v3-shadow -- \
  --admission "$OWNER_MANIFEST_ABSOLUTE_JSON" \
  --original-source "$ORIGINAL_SOURCE_ABSOLUTE_FILE" \
  --export "$CREATE_ONLY_EXPORT_ABSOLUTE_JSON" \
  --review "$CREATE_ONLY_REVIEW_ABSOLUTE_JSON"
```

The Rust entry point takes its current epoch time from the **host clock**, not
from command-line JSON. It refuses missing, relative, symlinked, oversized and
non-regular paths. Each file read is capped independently (owner 1MB, source
64KiB, export 2.5MB and review 64KiB). The input-source digest, frozen model,
expiry, independent review digest, Q24 tensor values and Head resources must
pass the unchanged native V5+V6+V3 gates. No original source, raw tokens,
hidden features or large model tensors appear in stdout. A failing gate
exits nonzero without printing a successful model or Cell result.

A valid research-only stdout has schema
`hepta.stem.granite-v3-local-shadow-result.v7` and
`authority="DENY_ALL"`, `model_selected=false`,
`production_authorized=false`. The gate receipt binds the exact owner
admission bytes, independently admitted review/export/source/model/feature
and each Cell's Q24 output and resource-accounting digest.

## What can be proven now versus later

**Source-only Rust tests** exercise constructed fake feature/review JSON,
record-binding, output redaction, two actual CPU Q24 Head operations and
adversarial admission; these are not real Granite97 pretrained forwards.
The existing shared-feature native check workflow includes
`cargo check --all-targets` and `cargo test --lib` for this crate, which
must finish successfully for an exact branch HEAD before any merge.
No `cargo` toolchain, pinned real pretrained safetensors or supported
Transformers are available in the present isolated author container.

A real qualification still requires source-authorized pinned weights, a
separate physically executed producer and reviewer, the exact native command
above, original outcome labeling with independent future/source groups,
matched shared/independent-421M and cheap model controls,
actual process/cold-load/memory/latency/energy accounting, retention,
and marginal NDU-System2 utility. This CLI never constructs a signed owner
token, production grant, external tool executor or native executable memory.


## V8 read-only file-descriptor intake hardening (research-only child)

The V7 CLI used `symlink_metadata(path)` and then `File::open(path)`.
An attacker able to replace a pathname between those calls could change
which filesystem object was opened; swapping a regular file for a FIFO
could also stall at open. V8 corrects this admission gap, but does **not**
claim the local input is signed by an independent owner.

The Unix native CLI now validates absolute normalized paths, disallows
symlinked ancestors/direct-file symlinks and multi-link regular files,
and opens the final entry with `O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC`.
It checks the actual opened file descriptor's device, inode, file type,
link count, length and modification timestamp against the path preflight,
then checks the same descriptor after a bounded read. Unsupported
non-Unix hosts reject with no weaker open fallback. Three unit tests
cover bounded exact files, symlink/parent/hardlink denial and normalized
path admission. This hardening remains **no stronger** than its
immutable-source and trust boundary: independently staged input
directories, ownership, precommitted digests and actual reviewer
authentication are still required, and no general multi-component
directory rename or adversarial host filesystem race proof is claimed.

Run locked native qualification on the **exact child SHA**:

```bash
cd codex-rs
cargo test --locked -p codex-hepta-infer-worker-host \
  --bin hepta-granite-v3-shadow -- --nocapture
cargo check --locked -p codex-hepta-infer-worker-host --all-targets
cargo clippy --locked -p codex-hepta-infer-worker-host --all-targets -- -D warnings
```

No native target host, original pinned weights, independent signatures,
live Granite97 forward, 64–4096 Cell scaling or task-quality gain was
measured by the source patch. Existing V7 semantics and
`DENY_ALL / model_selected=false / production_authorized=false`
remain unchanged.


## Current integration: explicit cache context

The source below is a migration of the V8 and V9 research branches to the
current Worker and Core interfaces. Historical run links, local residency
reports, example counts and author-environment statements remain historical
evidence. They are not results from this integration. Current source review,
formatting, ordinary Python tests, native tests and pretrained physical runs
have separate receipts; no absent receipt is a pass.

V5 producer export and V6 independent-review wire formats stay unchanged.
The V7 data admission now requires three additional independent fields:

| Field | Explicit input and meaning |
| --- | --- |
| `scope_id` | A nonempty cache namespace with no leading or trailing whitespace, supplied by the research-data owner. It is distinct from `purpose_id`; it is not automatically normalized. |
| `preprocessor_digest` | A nonzero lowercase SHA256 of the complete research preprocessor-policy record. This is separate from the existing `preprocessing_digest` and `normalizer_digest`. |
| `source_frontier_digest` | A nonzero lowercase SHA256 of the complete research source-frontier record for this data session. It is separate from the raw `source_digest`. |

The restored research CLI has no authenticated production owner. Its
`cache-context` command seals ordinary UTF-8 policy and frontier records in a
new directory. The policy records the exact exporter, reviewer, admission
producer and native V7 implementation bytes. The frontier records the
observed checkout commit, source, material lock, principal, purpose,
generation, epoch and expiry. The resulting digests identify those complete
records; they do not turn them into signatures, production grants, proof of
physical inference or attestations of independent custody. Both records
explicitly keep `independent_owner_authenticated=false`,
`production_authorized=false` and `authority="DENY_ALL"`.

The workflow supplies the explicit scope
`research:granite97-public-v9-cache`. It writes and retains
`preprocessor-policy.json`, `source-frontier.json` and `context.json`, then
passes the three separate values to `admit`. The ordinary and fresh-session
lanes each use their own material lock and a new context directory. The
existing restage checks, expiry limits and independent physical review still
apply. A missing field or an invalid digest rejects; there is no fallback
mapping from purpose, normalization or raw-source fields. Existing old V7
admissions without these fields must be reissued by their research-data owner.

For a prepared ordinary research checkout, the context step is:

```bash
python3 qualification/stem-cell-v1/granite97_v9_public_physical.py cache-context \
  --lock "$WORK/lock.json" --source "$WORK/source.txt" \
  --repository "$PWD" --output-directory "$WORK/cache-context" \
  --scope-id research:granite97-public-v9-cache \
  --checkout "$(git rev-parse HEAD)"
```

Read the three named fields from the resulting `context.json` and provide
them as `admit --scope-id`, `--preprocessor-digest` and
`--source-frontier-digest`. Keep all original `--lock`, `--source`, `--export`,
`--review` and `--output` inputs. The Python path checks remain ordinary
research-file checks; they do not claim the Unix native CLI's same-file-
descriptor replacement protection.

The native workflows now select the repository's Rust 1.96 toolchain.
V3 export and independent-review workflows retain their explicit submitted
head checkout. The historical shadow-FD and V9 files used the checkout
action's default PR merge checkout. Their migrated versions now explicitly
select the PR head (or dispatch commit) and check that exact identity and
tracked-source cleanliness before and after each job. The three native jobs
reuse the current setup-ci and verified sandbox V8 action and install their
Linux build prerequisites, including an explicit Protobuf compiler. All
original offline negative tests, native target
commands, strict Clippy requirements and bounded physical jobs remain
separate. The V9 workflow still contains real pinned model acquisition and
two physical software forwards; this migration did not execute that chain.

The historical trigger checker named the now-absent
`hepta-neuron-shared-feature-batch.yml`. Its default target is explicitly
migrated to the restored `hepta-granite-v3-shadow-fd-intake.yml`; the parser,
Cargo alias resolution and five original regression cases stay unchanged.
The new target declares all 24 current direct local inputs of Core and
Worker, their policy files, and the actual build controls. Broad Rust input
coverage additionally includes transitive source changes. The checker still
requires the explicit direct-input declarations even where a broader glob
also matches. This proves trigger coverage for the new target, not execution
of the retired workflow or completion of the separate Core/Worker owning
test gates. The V9 workflow gains the same source and build-input triggers;
those PR triggers retain its real model-download and physical-run scope.

The original expiry regression retains all ten assertions against the
current complete cache identity. The existing frozen Reader, memory and
lease checks, V5/V6 interfaces and production authority paths are preserved.
The historical residency experiment allocates and retains four physical
weight banks; its Cell objects still select bank zero. That demonstrates
allocation/residency measurements, not independent per-Cell model forwards.
