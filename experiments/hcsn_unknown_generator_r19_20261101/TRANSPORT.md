# Exact evidence restoration

The frozen evidence is stored in one external archive. Obtain `Hepta_Private_CI_HCSN_R19_Original_Evidence_Externalization_20261217.zip` from the [versioned Library backup](https://chatgpt.com/api/library/files/libfile_fde3_f-7b4895ebd3408191a00cd67b1e685fd8_8da960a3c0b48191a74898256d846263/download). Its size is 5,466,784 bytes and its SHA256 is `3c7952d20af036a23cb3ce60345b975b659875a0da591bef4009b42951841e98`. The download requires access to the project owner's Library. An existing copy with the same hash is equally valid.

From the repository root, restore the original evidence before running its audits:

```sh
python3 tools/hcsn/restore_archived_evidence.py \
  --archive /absolute/path/Hepta_Private_CI_HCSN_R19_Original_Evidence_Externalization_20261217.zip \
  --component unknown-generator-r19 \
  --destination experiments/hcsn_unknown_generator_r19_20261101
```

The command verifies the complete external archive and the unchanged original manifest and recovery code. It reconstructs the original transport parts in a temporary directory, verifies every part hash, and passes those exact bytes to the original restorer. That restorer validates compressed and tar identities, content-addressed objects, safe paths and existing-file contents. It preserves the original umask behavior. An existing different file is an error; identical evidence can be restored again. The temporary parts are removed when the command ends.

`EVIDENCE_TRANSPORT.json` and `restore_evidence.py` retain their original bytes. Their part paths document the historical transport and remain useful when recovering those original parts from Git history. `tools/hcsn/EVIDENCE_ARCHIVES.json` records every retired part, its original Git identity and the fixed external archive identity. Scientific source, original reports, manifests and evidence bytes remain unchanged. This storage change adds no new experiment, scientific sample or performance result.
