# Physical floor preparation v1

The sole registered preparation completed successfully on ROG under source commit 4e434a54af16801763835e65979decbad6fe69e0 and source-freeze SHA256 2b8a4f34406dc8dd622189da1a4d12ab8ba9e66031739a8c63b7c90729b413bc. No owner job has run.

The exact existing environment was admitted: NumPy 2.3.5, SciPy 1.17.0, Torch 2.10.0+cpu, Transformers 4.57.3 and threadpoolctl 3.6.0, Python 3.12.3/GCC 13.3.0. Actual cgroup readback was CPU 100000/100000, memory 1073741824, nice 15, with two BLAS threads. Source/model preflight checked 14 source files, six bound V3 artifacts and six model files without opening any NPZ member.

Preparation job 1a296bb146f-d253-2211 reached authoritative succeeded/exit 0, no timeout, durable terminal publication. Frozen controller wall time was 0.8351739249192178 s, including its source/model checks and preparation; the one F64 full-head product was recorded as 0.11547519988380373 s. These are preparation costs, not a training speed measurement.

The preparer opened only four members of the one fresh design NPZ, read the checkpoint head once and computed Z once. H/P/Z all passed the strict original V3 byte-hash gate. It read zero reference-U or old-candidate members, loaded no model and made zero forwards. The reference NPZ was copied only as raw bytes.

RUN_MANIFEST SHA256: 7e8ab14685844515f63c0f1037822397043933ef0e71a8c0df1e59fc398fb15a.
PROBLEM_IDENTITY SHA256: ea8db2f2d162e3175cca4c40e62428c1968deb529b8643c91687084ad5092a5c.

All 15 small original task/preparation artifacts are preserved byte for byte. Thirty-five additional stdlib-only readback checks passed, including raw packet hashes, both request chains and reconstruction of complete H/P bytes from the two 64-column owner payloads. No additional scientific solver or NPZ member read occurred during this review. The sanitized operator status artifact omits private launch nonces but preserves authoritative state, exit, timeout, terminal-publication and log-completeness fields.

**This is not a complete offline bundle.** COORDINATOR_INPUTS.npz is 12,340,029 bytes, SHA256 728399eb1bdd0ebf8546680a73c4fdebdd8bde00cfa3b89501b3ff76849484f5. Its exact original remains at /home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-physical-floor-v1/prepared_v1/COORDINATOR_INPUTS.npz and has not yet been archived to Git, as explicitly directed by root so small-input publication does not wait on it. Its file-info version and hash are in COORDINATOR_INPUT_ARCHIVE_STATUS.json. REFERENCE_INPUTS.npz is the exact already-published V3 reference blob; this index reuses it.

Root must publish this input manifest before authorizing any owner launch and before the dispatch-registration receipt is written. The immutable source, full-rank/numerical gates and all 17 V2 solver options remain unchanged. No preparation replay or candidate/reference-generated update is permitted.
