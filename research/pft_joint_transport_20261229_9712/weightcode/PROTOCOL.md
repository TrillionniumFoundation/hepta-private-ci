# WeightCode SCAN reproduction and coordinate controls

Frozen for this audit on 2026-12-29 (America/New_York).

## Objective and source identity

The experiment replays an already released weight-edit program on its published 803,975-parameter Transformer, then measures which parts of its joint representation/readout edit are necessary and how an edit depends on parameter coordinates. `source_manifest.json` fixes the upstream Git commit, dataset revisions, byte hashes, test-split identity, and expected edited-model identity. The source package's MIT license is retained in `UPSTREAM_MIT_LICENSE.txt`.

The upstream replay checks the downloaded checksum manifest, every selected model/program/evidence file, every SCAN source file, reconstructed split hashes, and the edited model's parameter hash. The exact-match readout covers 2,568 new command compositions and 1,000 retained commands. The input grammar and one primitive example, plus 64 old training examples, are part of the published task knowledge. The program also evaluates unlabeled commands generated from that grammar.

## Frozen controls

| Variant | Construction |
|---|---|
| `base` | Published unedited model |
| `embedding_only` | Keep only the published jump-token embedding change |
| `head_only` | Keep only the published output weight-row and bias changes |
| `full_without_bias` | Keep the embedding and output weight-row changes, with the original bias |
| `full` | Complete published program's edited model |
| `gauge_base` | Original model after a fixed residual-coordinate permutation |
| `gauge_transformed_full` | Transport the complete edited model through the same permutation |
| `gauge_blindly_copied_delta` | Add the original numerical checkpoint difference directly to the permuted base |
| `gauge_reexecuted_program` | Execute the same published update program on the permuted base |

The coordinate permutation uses seed `20261229`, fixed before reading any control outcomes. All nine variants use the same held-out rows. The original and full-edited readouts are checked against the upstream replay. Exact-match counts, token accuracy, parameter identities, and changed-entry counts are retained for every completed variant.

## Coordinate transformation

The reference model is a pre-LayerNorm Transformer with learned position embeddings. The transformation consistently permutes its residual channels:

| Tensor role | Array transformation |
|---|---|
| Token and position embeddings | Permute feature columns |
| LayerNorm weights and biases | Permute vector entries |
| Attention Q/K/V and MLP first projection | Permute input columns |
| Attention output and MLP second projection | Permute output rows and output biases |
| Final output head | Permute input columns |

Q/K/V output coordinates and MLP hidden coordinates stay fixed. In exact arithmetic, LayerNorm commutes with this permutation; transformed input columns make Q/K/V and first-projection outputs equal to their original values, and transformed output rows restore the permuted residual state. The final head returns the original logits. The experiment separately records finite-precision prediction agreement and the maximum difference between a reexecuted program's weights and the transported edited weights.

This is a controlled change of coordinates within one trained model. It isolates why reusable update programs or explicitly transported deltas can be preferable to copying a tensor difference between parameter charts. Independent training and unrelated architectures require additional correspondence assumptions.

## Reproduction

The scripts require Python 3.12 or newer and NumPy 2.3 or newer. They call the public upstream Python implementation and perform no model API calls.

```bash
git clone https://github.com/Gen-Verse/Weight-Intelligence.git
cd Weight-Intelligence
git checkout 1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b
```

Place the two supplied scripts in the checkout's `out` directory. Run:

```bash
python out/run_reference_single_thread.py --program-wall-seconds 300
python out/audit_scan_ablation.py
```

If the scripts are stored elsewhere, set `WEIGHTCODE_CHECKOUT` to the checkout directory. The replay writes a separate cost receipt for the selected runtime cap. The second script starts only after a replay with `matches_paper=true`; it reconstructs and hash-checks the edited weights before scoring controls.

## Runtime evidence and interpretation

`local_attempts.json` preserves the three incomplete local CPU attempts and their observed costs. Two exceeded their 300-second program limits; the extended-budget attempt ended with signal 9 and no result. Its termination cause was not established.

The task-owned Colab CPU replay subsequently matched the published child parameters exactly and reproduced the official held-out scores. `official_replay.json` records that result. `scan_controls_completed.json` contains all nine controls. The first bounded cloud window completed the official replay and eight controls, then stopped during the ninth program execution; its partial result and timeout cost remain in `scan_controls_first_window.json` and `cloud_window_1.json`. A second bounded window on the same owned runtime executed only the unfinished ninth control with `resume_scan_gauge_only.py`. Because the first window saved metrics but not predictions, the continuation also reread the full model once for the originally specified prediction-equality comparison. It preserved all eight previous records, including their timings, and wrote a separate completed result. The continuation wrapper checks the byte hashes of the exact prior partial result and official result; it is a forensic continuation of this run, not a generic resume interface for arbitrary results.

`cloud_window_2.json` records the successful continuation, `cost_summary.json` separates measured whole-window costs from overlapping subtasks, and `README.md` interprets the complete table. Original local and cloud failures have not been discarded. No paid model API was invoked by these replay or control scripts.

The published Python files omit unused `__future__.annotations` imports to satisfy the destination repository's Python 3 convention. `script_equivalence.json` preserves both executed and published source hashes and verifies AST identity after removal, with no annotation nodes. The original executed hashes remain unchanged in the cloud receipts. The forensic continuation's original identity checks are retained; the normal two-script workflow above reproduces the experiment from the beginning.

The measured work is replay and validation of a released edit program. Its synthesis by the original editor and the model's original pretraining are upstream costs. Per-variant inference timing on shared hardware is not an end-to-end comparison with gradient training. Joint edits can establish a constructive method for a specified model and task; extending this mechanism to HCSN foundation learning requires its own representation, data, retention, and execution evidence.
