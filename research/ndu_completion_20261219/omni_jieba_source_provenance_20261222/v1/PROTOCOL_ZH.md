# Fixed jieba 0.42.1 source provenance — SOURCE ONLY v1

## 1. Exact scope and original failure
Parent source publication is 15bf5babd950817f8f1ed50c923aa0bab1d138ea; the immutable parent freeze is ca3668375d4cdb2190039efa7752da802896d4bfb78461e076973e9f2a62fef1.
Original provider 7454b73d-d764-4a3a-9f14-d38c3a7dbad0 failed. The retained child Owner actually waited exit 1 and ECHILD; provider exit 1/stopped was reported by root and is not inferred from planned_outer_exit.
imports.rejection identifies jieba._compat, installed owner jieba/0.42.1, and one_exact_official_wheel_no_trial_fallback.
No saved byte proof establishes that provider's jieba files already match upstream. No old failure is amended or retried.

## 2. Official source contract
The fixed official PyPI release has exactly one sdist, no wheel: https://pypi.org/project/jieba/0.42.1/ .
Frozen JSON: https://pypi.org/pypi/jieba/0.42.1/json ; 3499 B, SHA256 32148cdec080a495a3dc986626f042897691a3297443949a99a425a0c4842005.
Archive URL and SHA are literal JIEBA_SOURCE constants. Archive size 19214172 B; SHA256 055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2.
The archive expands to 38400000 tar bytes, 84 members. The installed package portion contains 54 regular files / 23 Python sources / 38261173 B.
All 54 code and data files must match their official member sizes and SHA256. This includes unused bundled data; no data is executed or deserialized by provenance checking.
The official PKG-INFO has fixed Name/Version and no Requires-Dist. setup.py is read only; never executed.

## 3. Explicit distinction from official wheels
Only the fixed key jieba/0.42.1 enters this source branch. Other jieba versions reject; other distributions retain the original wheel selection and complete-wheel SHA/RECORD rules.
This is source-member attestation, not an official wheel, a reproducible-build proof, or attestation of every file in an installed distribution.
Installed top-level METADATA/WHEEL/RECORD are local build artifacts. Their exact bytes/stat are observed, semantic fields checked, source rows cross-checked, and identity rechecked at close.
METADATA must name jieba/0.42.1 and add no Requires-Dist/Provides-Extra; WHEEL must be pure Python 1.0 with py3-none-any and at most py2-none-any.
Local RECORD must uniquely cover all official source rows with matching hashes/sizes and its own METADATA/WHEEL bytes. It is never used to supply official expected source hashes.
Only local bytecode RECORD rows may remain unhashed. They are not admitted as official members. Additional loaded files still fail the unchanged known-file gate.
Package and metadata origins must be canonical ordinary paths without symlink redirection; original bounded distribution roots remain unchanged.
Generated tokenizer cache, custom dictionaries, and arbitrary runtime data inputs are not validated by this module/maps closure. No new permission is granted to read or generate them.
No setup, build, installation, hot replacement, or modification of provider files is performed.

## 4. Safety and resource bounds
One whole fixed HTTPS archive is consumed using the existing _open/_body path, without retries or redirects, within the same 256 requests / 5 GiB cumulative body budget / setup absolute deadline.
No network host, socket, process, module, or directory allowlist is widened. NVIDIA, Torch aliases, google namespace, native ABI, weight readiness, and all other existing gates are unchanged.
Full compressed SHA and size precede gzip/tar interpretation. One complete gzip only; expanded extent 48 MiB maximum and exact final extent.
Tar accepts bounded ordinary files/directories only: no absolute/parent/backslash/control paths, duplicates, prefix conflicts, links, device/FIFO, PAX/GNU extension records, sparse layout, corrupt checksum/padding, or incomplete end.
At most 128 entries and 12 MiB per member; the accepted official inventory is further fixed to 84/54/23 counts and exact package bytes.
Archive remains memory-only in a future provider run. At most 65536 B of member-manifest bytes enter the existing 32 MiB retained-proof budget; source receipt is separately retained as existing wheel receipts are.
Parser and installed-file identity checks use the same deadline, including final return. They do not provide preemption of an individual blocking OS call; existing Owner/provider termination remains separate.

## 5. Publication and next action
Two production Python files change; parent torch_overlay is copied byte-for-byte only for the offline qualification import closure.
No candidate import, unit case, build, model, checkpoint, or cloud task has run for this candidate.
Freeze the candidate, its official source input and runtime; publish and obtain actual readback/ref receipt before the unique offline qualification.
Qualification PASS permits only its declared guard claim. A full future provider profile, complete frozen roles, actual provider run and normal release remain separate root-owned steps.
