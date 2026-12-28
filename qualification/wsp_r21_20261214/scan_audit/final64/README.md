# Frozen SCAN final comparison

This directory contains the bounded ROG execution wrapper for the formal final
comparison after all 64 C results were frozen in commit
`8bc33a377165789463f9b27851df00e8dfda1d38`. The selection SHA-256 is
`0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5`.

The evaluator is the unchanged R20 `read_final.py`, SHA-256
`03712fa73fc7ddf3c344a26845f4ffd289335d06055ca1ab6036c79571f87dab`.
There is no new optimizer, language-model call, candidate proposal or selection.
The original eight parameter archives and every chosen model identity are
checked before invoking the final evaluator; the evaluator rechecks them itself.

## Execution contract

The exact host is `rog`. The wrapper uses two CPU threads and requests a 4 GiB
memory ceiling, 200% systemd CPU quota and a 2,400-second process deadline. Python
must be at least 3.12 and NumPy at least 2.3, as required by the pinned public
source. The separate preflight only reports the actual environment and whether
the final-start marker exists. Missing dependencies are reported before F; no
global packages are installed by these scripts.

The wrapper first reuses an explicitly named, clean source checkout if available.
Otherwise it clones the official `https://github.com/Gen-Verse/WeightCode.git` and
checks out `297c24db4b63c09a78d3552ac5f90865eaf95c9a`. It may copy an explicitly
named public download cache, bounded to 512 files and 256 MiB. It does not search
home directories or modify the original archive or cache files.

The unchanged `recover_public_inputs.py` authenticates the official HF checksum
manifest, each required checkpoint/session/program file and the raw SCAN files.
It reconstructs the published edit from the recorded experience and requires the
published child hash with exactly 257 changed parameters. Its receipt precedes
the formal final evaluator. TLS verification remains enabled.

`F_started.json` is create-exclusive, flushed to disk and never overwritten. It
is created immediately before the only invocation of the frozen final reader.
An existing marker refuses another evaluation, including after a reader failure
or timeout. Recovery must inspect the original durable job and retained output;
it must not use a new key to repeat F. Successful execution publishes the exact
reader stdout as `F_result.json` and hashes it in `F_completed.json`.

The preflight and evaluation are distinct operations, each with a stable key:

- Preflight: `wsp-r21-scan-final64-preflight-0428edde92b08778-ef7f2d66edc9`
- Final: `wsp-r21-scan-final64-evaluate-0428edde92b08778-ef7f2d66edc9`

An unknown transport result is reconciled using the same operation's exact
request. The prepared evaluation request is not evidence that a job started.
Actual start/status/read receipts and final output are needed to establish
execution. No final result is inferred from C or from the published paper.

## Files

`input_manifest.json` binds the eight original remote archive paths and complete
SHA-256 values to the frozen selection and source identities. `final64_run.py`
contains orchestration only. `bootstrap.py` embeds authenticated source and input
texts for create-only publication under the new remote `final64` directory.
`evaluation_request.json` describes its exact resource and host request; its
stdin is the separate bootstrap file. No GitHub project reference is updated.

The immutable reader compares ten labels representing eight distinct model
identities: original, published direct edit, four fixed training controls, and
four C choices (two of which retain the original model). Its official F
population is 2,568 new commands plus 1,000 old commands. The 2,569-command C
population is a different split and must not be used as the F denominator.

## Fairness and interpretation

This is a formal comparison on the existing public official F split after our C
selection was frozen. It is **not a newly independent held-out experiment**.
The published editing program uses unlabeled grammar forwards that can overlap
old-F command inputs when setting its bias. Replaying that program preserves the
original method and its input access; the F-start marker does not erase that
history or mean that every F-related input was previously unseen.

The two training data regimes, full-network versus 257-parameter masks, fixed
hyperparameters and C-selected controls remain separately labeled. Fallback to
the original model under the old-task C guard is an explicit selection outcome,
not an omitted or failed run. Final numerical comparisons require the retained
reader result and do not establish transfer to Hepta Neuron or trading NDU.
