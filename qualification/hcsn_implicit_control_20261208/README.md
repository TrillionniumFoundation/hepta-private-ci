# HCSN continuous-boundary research checkpoint archive

This directory preserves the complete historical checkpoint from
`research/hcsn-implicit-control-20261208-b851`. Its original research base is
`494689d10dde0883f9140b9ed6c42f1c97833fac`.

The restored `ORIGINAL_CHECKPOINT.zip` contains all **537 original tracked files**, with every
original byte preserved. This includes the original README, proofs, scripts,
five evidence bundles, failure records, and the incomplete historical source
snapshot in `repo_audit/main_src`. The snapshot contains 155 files, including
131 Rust files; it is evidence for the historical audit rather than an active
Cargo workspace.

- Archive bytes: 12411780
- Archive SHA-256: `945fd5cf83eda310f5adcd8970af0697385710175a038c365f53d838d0105e09`
- Original member paths, sizes, SHA-256 values and Git blob identities:
  [ARCHIVE_MANIFEST.json](ARCHIVE_MANIFEST.json).

The archive is tracked as ordered pieces of at most 500,000 bytes in
`ORIGINAL_CHECKPOINT.zip.parts/`. Its manifest binds every piece and the complete
original archive by byte count and SHA-256, including the original Git blob ID.
This representation satisfies the existing 512,000-byte file policy without
changing the archive bytes or the original Git history.

## Restore the complete checkpoint

Extract into a separate directory outside this checkout, then run the unchanged
original evidence restorer:

```bash
python3 scripts/restore_blob_parts.py qualification/hcsn_implicit_control_20261208/ORIGINAL_CHECKPOINT.zip.parts/manifest.json --output /tmp/hepta-hcsn-original-checkpoint.zip
python3 -m zipfile -e /tmp/hepta-hcsn-original-checkpoint.zip /tmp/hepta-hcsn-original-checkpoint
python3 /tmp/hepta-hcsn-original-checkpoint/restore_checkpoint_evidence.py
```

Archiving verified every ZIP member against its original Git blob. Running the
original restorer in an isolated directory also verified all **693 checkpoint
files and five evidence bundles**. This check only restores and verifies data;
it does not rerun training or scientific experiments.

Read the restored original README for the research results, reading order and
limits. The original classifier failures, unknown Kaggle acknowledgements,
unfinished continuum-adjoint work, and limits on conditional compilation remain
part of the evidence. This archive does not activate a production model or
establish a general learning or training-speed advantage.

The original branch commits remain in normal Git merge ancestry. The archive
keeps the complete research context while removing expanded copies of an
incomplete old workspace from the active checkout.
