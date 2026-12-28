# Fixed-feature functional KL: four-arm actual-model development protocol

This source prepares one bounded, fully reported experiment on the pinned
EleutherAI Pythia-14m checkpoint. It does not report an actual execution.
The four fixed coefficients are 0, 0.1, 1, and 10. Coefficient 10 is the
registered primary arm; another arm cannot replace it after observation.

## What is being measured

The backbone stays fixed. An update U affects only the 28 writable output-head
rows of the exposed Alice case03 target. The independent solver minimizes
identity-metric head energy plus kappa times the exact forward KL on 64
previously exposed development contexts, subject to complete target-path
probability at least 0.95 and exact linear protection constraints. The
published solver and its source freeze are bound without modification:

- Solver source commit: c1a2aeec7be66c5726191df978905799face5cf8.
- Solver freeze SHA256: d966fd6a3be09ef70d1e3829c5ab5c60fa99685df9b8a858aa74562f6a46a3be.
- Original fixed data protocol commit: aad17b032561d5a5eeac15e7b164dbdf8ab6621c.
- Prepared-data originals commit: aa51380339575dbef894c63d8d729740f4d92d85.

The old 64 contexts now constitute development KL calibration. Their labels
are used only for later metrics and are never passed to the solver. Current
study roles are defined by this protocol; the inherited input-selection JSON
supplies byte identities, and its historical retention-role flag describes
the earlier experiment, not this development calibration.
Current
parent forward features H, P, and R are obtained before any solve. Proxy
baselines are H64 times the sealed parent head promoted to F64 and R64 times
that same head. These proxy logits are distinguished from actual F32 model
outputs; actual F32 probability and preservation gates are measured separately.

The new transfer panel has 32 predetermined 128-token contexts from the
frozen official TinyShakespeare prefix. Token starts, tokenized inputs, source
bytes, tokenizer files, thresholds, and primary arm are fixed before candidate
evaluation. The panel is a deterministic transfer observation. No iid,
pretraining-unseen, broad language-model quality, complete-weight recovery,
physical decentralized training, or HIA-native claim follows from this test.

## Irreversible observation order

1. Verify every source, old input, transfer archive, and checkpoint file hash.
   Before candidate sealing, the transfer NPZ file may be hashed, but its
   members are not opened.
2. Load the fixed F32 CPU eager model and snapshot every named parameter and
   buffer. Verify the 77-entry complete-state identity and the full output head.
3. Obtain fresh teacher-prefix H33, protection P16, and calibration R64.
   Construct the two F64 proxy baselines from the same sealed full parent head.
4. Run all four coefficients independently from zero. Preserve every full
   solver report, retained proposal, original-coordinate primal check, cost,
   exception, and rejection. No cross-coefficient warm start is supplied.
5. Seal all four reports and proposals, including rejected attempts. The seal
   binds caller records as well as disk bytes. A changed acceptance flag,
   report, proposal, or seal prevents transfer-member access.
6. If all four numerical proposals are rejected, record that completed
   rejection outcome with zero installations and zero transfer-member reads.
   Otherwise independently forward the parent H/P/R panels again and require
   exact feature and logit words before opening the transfer archive.
7. Read the new transfer members once and obtain its parent baseline once.
   Save complete parent logits, features, labels, and contexts in shared evidence.
8. Evaluate each numerically accepted coefficient in the original order.
   Before each installation, reverify the seal and complete parent state.
   Every arm restores the whole snapshot before the next arm. Numerical
   rejection skips installation and remains visible in the results.
9. Recheck every source/input/model file and perform unconditional outer
   complete-state restoration. Execution completion and scientific success
   have separate fields.

The source deliberately distinguishes an ordinary recoverable arm rejection
from a timeout or failed restoration/evidence write. TimeoutError,
KeyboardInterrupt, and SystemExit propagate after restoration and evidence
attempts; no subsequent arm starts. Complete-restoration failure and evidence
persistence failure are fatal to later arms. Already-created solver traces
are copied from matching exception frames solely for evidence, without
resuming numerical work.

## Actual acceptance and exact evidence

Actual teacher-path log probability and its exponentiated probability must
both meet the original 0.95 floor, without a tolerance or buffer. Greedy
decoding must reproduce the complete fixed target through EOS. Protection
requires all 16 rows, maximum logit drift at most 1e-5, maximum absolute NLL
change at most 2e-5, and zero top-1 changes.

Teacher, protection, calibration, and transfer hidden features must have
exactly the parent F32 words. The full head and every non-head parameter and
buffer are checked. The primary coefficient 10 also requires transfer mean
NLL increase at most 0.01. All four coefficients are reported regardless of
these outcomes; transfer observations never choose a coefficient.

Candidate evidence stores only writable logit columns if every frozen F32
word is unchanged and a complete reconstructed SHA256 equals the actual
candidate SHA256. Numerical equality of signed zero is insufficient. If any
word differs, the complete candidate logits are retained as failure evidence.
A later metric failure retains both already-produced encoding receipts and
unprocessed complete forward arrays. Shared parent logits make each compact
candidate reconstruction exact.

Planned installation rows retain their original field name but are explicitly
identified as planned values. Whenever installation starts, the runner also
reads and stores actual writable head rows independently before restoration.
These bounded rows preserve a partial write even when installation raises.
A readback error is recorded and does not prevent complete-state restoration.
The partial-install mock writes only one coordinate of a row whose other
planned coordinate is nonzero, then verifies that the observed bytes differ
from both the complete plan and the parent before rollback completes.

## Runtime and resource registration

The actual selected environment is Python 3.12.3, NumPy 2.3.5, SciPy 1.17.0,
Torch 2.10.0+cpu, Transformers 4.57.3, and threadpoolctl 3.6.0. Torch and BLAS
thread counts are both 2, and interop is 1. No precision mode is changed.
The runner records CPU precision flags as diagnostics.

The whole-process limit is 1200 seconds, with a soft stop at 1185 seconds.
The coordinator supplies CPU quota 200 percent, memory limit 2 GiB, and nice
15. Output is bounded at 160 MiB, including exceptional full-logit fallbacks.
The wrapper preserves raw stdout/stderr, source identities, terminal status,
scientific outcome, and wall time. No timeout retry or silent replay exists.

## Commands after publication and coordinator review

A complete source/input/model hash preflight loads no model and opens no NPZ
members:

    python run_actual_model.py --model MODEL --source-commit COMMIT \
      --expected-freeze-sha256 SHA256 --check-only

The single registered actual execution is:

    python execute_registered_actual.py --model MODEL --output NEW_OUTPUT \
      --source-commit COMMIT --expected-freeze-sha256 SHA256

The coordinator, not this implementation task, authorizes and launches the
actual experiment.

## Targeted mock plan

The 20 fixed groups in MOCK_PROTOCOL.json exercise real orchestration,
installation/restoration helpers, full-vocabulary metric code, and evidence
encoding with tiny fake tensors and predetermined proposals. They import no
Torch, actual solver, checkpoint, or real transfer panel. They cover ordering,
all-four rejection, malformed proposals, interruption propagation, partial
installation, non-head and buffer mutation, feature drift, signed-zero logit
changes, partial metric evidence, restoration/evidence failures, memory and
disk seal mutation, interrupted solver trace preservation, and changed input
bytes.

Run exactly once after source publication/review in a new output directory:

    python run_mock_review.py --output NEW_MOCK_OUTPUT \
      --expected-freeze-sha256 SHA256

The harness records every group, including failures, and never retries a
group. Passing mock controls would establish control-flow and evidence
properties only. They do not establish actual model or solver performance.

