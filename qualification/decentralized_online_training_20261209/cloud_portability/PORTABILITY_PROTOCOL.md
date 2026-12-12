# Frozen HCSN candidate CUDA portability, 2026-12-09

This run resumes the uncompleted qualification of the four existing candidates.
It changes only delivery of the already frozen source archive to the supported
cloud runner. It is not a new fitting experiment or a semantic holdout test.

## Immutable inputs

- Original science archive: 4,650,456 bytes; SHA-256
  `46a43dd35318eaaf59ff89fe32bac0e2f001a275333228a7fc08c9b593967d00`.
- Original `EXECUTION_LOCK.json`: SHA-256
  `ef03a42898f790111417f59fe45dbdfcbc67ba0607e75d0dda6e28c548fd3afe`.
- Exact archive inventory: 174 files, including the lock.
- Public delivery commit: `5782a129a4bbd5286958e3ebe3505b0860424898` in
  `TrillionniumFoundation/hepta-private-ci`.
- Delivery directory:
  `qualification/decentralized_online_training_20261209/portability_inputs/`.
- New wrapper: `colab_portability_20261209.py`, 12,007 bytes, SHA-256
  `d3493f9690a8fcfe83089a338ae213386b36dad9b9900418a00e144fb68e30ee`.
- Public base model: `EleutherAI/pythia-70m`, immutable revision
  `2ab25ed47af79376eed2baaf8bbb7a192a0c73ff`; exact asset hashes remain in the
  original `data/PUBLIC_ASSET_PINS.json` and source lock.

The wrapper downloads nine immutable, separately length/hash checked chunks,
checks the concatenated archive, rejects duplicate/escaping/symlink members,
and verifies every original source and candidate before importing it. Existing
input files cannot be overwritten. Five local transport checks passed; they
executed no native model, parent model, or new semantic examples.

## Unchanged scientific comparison

Use all 176 original contexts and all four original candidates: `pure_KL`,
`minnorm_numeric`, `minnorm_95_pureKL_05`, and `margin_preservation`. Preserve
the known failure of the numeric minimum-norm candidate. Do not fit, select new
weights, draw new prompts, or tune thresholds during this qualification.

The frozen runner requires a Tesla T4, torch `2.14.1+cu130`, CUDA `13.0`, and no
HIP. Parent evaluation is FP32, batch one, no KV cache and no TF32. Model tensor
hashes and the native executable are checked. The old fixed-weight native shift
replay must agree before evaluating CUDA-derived features. The original science
wall budget is 180 seconds inside the existing 600-second job profile.

Original candidate gates remain: target minimum log-odds at least 2.0;
calibration mean KL at most 0.001; maximum protected guard shift at most 1e-6.
All three candidates other than the deliberately retained known-failing
`minnorm_numeric` must qualify to admit the later semantic evaluation under the
old protocol. A completed run with `integrity_passed=true` need not have passed
the numerical gates. Hardware/software drift is a qualification failure, not
permission to silently weaken the recorded contract.

## Execution and evidence

Use the installed, supported `hepta-colab-account sunfo` channel, provisioning
key `hepta-decentralized-0910-portability-v1`, resource profile
`legacy-600s-32m-v1`, and a fresh stable submission key. Do not change account
configuration, historical ledger state, runner hashes, job caps, or unknown
submissions. Reconcile uncertain operations by their original job identities.

Declare and retrieve these nine outputs:

1. `BOOTSTRAP_RESULT.json`
2. `PORTABILITY_RESULT.json`
3. `PORTABILITY_EVIDENCE_MANIFEST.json`
4. `PORTABILITY_EVIDENCE_00.zip` through `PORTABILITY_EVIDENCE_05.zip`

Each archive contains at most 12 MiB of raw evidence and remains subject to the
unchanged 32 MiB per-artifact cap. The complete file inventory is hashed. Large
public model downloads remain in memory and are excluded from artifacts. Retain
failure receipts, empty valid trailing archives, original unqualified candidates,
and all cloud/execution identities. A submission receipt is not a science result.

The future 80-prompt semantic evaluation is a separate frozen protocol and is
not executed or claimed by this run. Portability on old rows alone does not prove
new-task generalization, superiority to BP, foundation-model emergence, or PoUW.
