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
  "scope_id": "research:granite-source-scope",
  "generation": 7,
  "authority_epoch": 2,
  "material_digest": "<independently pinned 64-digit lowercase SHA256>",
  "source_digest": "<independently pinned original bytes SHA256>",
  "complete_input_digest": "<independently pinned complete original tokens SHA256>",
  "source_frontier_digest": "<independently pinned current source frontier SHA256>",
  "tokenizer_digest": "<original tokenizer asset profile SHA256>",
  "preprocessor_digest": "<independently pinned base preprocessor version SHA256>",
  "normalizer_digest": "<original normalizer profile SHA256>",
  "quantization_digest": "<original FP32-Q24 profile SHA256>",
  "preprocessing_digest": "<original sequence preprocessing profile SHA256>",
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

`scope_id`, `preprocessor_digest` and `source_frontier_digest` are mandatory
owner inputs required by the current shared-feature identity. The scope is
validated as a `StableId` and is not inferred from the principal. The two new
digests must be canonical, nonzero SHA-256 values pinned by the owner. The
source frontier identifies the admitted source version even when input bytes
are unchanged. The base `preprocessor_digest` remains distinct from the
sequence `preprocessing_digest`; both participate in the complete feature
identity. V5 producer and V6 review JSON formats remain unchanged. Older V7
owner documents that omit any of these three fields are rejected, with no
implicit defaults.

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
from command-line JSON. Its initial path check rejects missing, relative,
symlinked, oversized and non-regular inputs. This check and the later open are
separate operations; the CLI does not establish race-free path confinement,
ancestor ownership or an immutable filesystem snapshot. Each actual file read
is capped independently (owner 1MB, source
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
The current consolidated Rust and Bazel validation must cover the restored
library modules and CLI on the exact integration commit before merge. Static
source review and preserved historical test bodies do not establish that
those commands passed. This source restoration does not run a pretrained
model, physical producer or independent reviewer, and does not inherit any
execution or performance result from the historical branch.

A real qualification still requires source-authorized pinned weights, a
separate physically executed producer and reviewer, the exact native command
above, original outcome labeling with independent future/source groups,
matched shared/independent-421M and cheap model controls,
actual process/cold-load/memory/latency/energy accounting, retention,
and marginal NDU-System2 utility. This CLI never constructs a signed owner
token, production grant, external tool executor or native executable memory.
