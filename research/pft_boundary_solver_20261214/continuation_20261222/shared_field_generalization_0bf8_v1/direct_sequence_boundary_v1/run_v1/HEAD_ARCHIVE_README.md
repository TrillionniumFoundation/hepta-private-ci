# Complete edited head byte archive

The original `EDITED_HEAD.npz` is stored as two consecutive raw byte ranges because its base64 request would exceed the GitHub connector's 16 MiB request limit. No array or NPZ content was regenerated. Each part and the reassembled original are SHA256-bound in `EDITED_HEAD.parts.json`.

From this directory, run:

```sh
python3 rebuild_raw_parts.py EDITED_HEAD.parts.json
```

The standard-library script verifies all part sizes, offsets and hashes, verifies the complete original hash, and refuses to replace an existing target. `EDITED_HEAD_REBUILD_VERIFICATION.json` records an actual independent reconstruction and byte comparison with the original 15,214,928-byte file. This is archive validation; the scientific experiment was not rerun. The retained held-out generalization result is unsuccessful.
