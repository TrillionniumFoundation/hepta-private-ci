# Fixed-version artifact recovery

This is a task-owned diagnostic helper for the already accepted Kaggle requests.
It does not change installed sources, submit work, or mark a router request
`COLLECTED`. A declared subset is distinct from the full provider output set.

The helper verifies the eight observed fixed-release source hashes and their
descriptor-bound ownership/mode before import, uses the installed account loader,
checks the original accepted source, account, private notebook, kernel and exact
version, and downloads through the installed HTTPS/redirect/byte-budget checks.
For ordinary recovery it checks the execution manifest against the full output
catalog, then checks selected payload lengths and independent SHA-256 values.
Directory metadata and selected payload budgets are separate: unselected model
weights are not downloaded or counted as selected bytes.

## Original retention execution

- Request: `hepta-cells-ca1a-retention-dev-20261207-v1`.
- Provider: `hc-203d36c3f88d039fb344340ac9b7fa86e6372cba`.
- Kernel/version: `150247051` / `1`.
- Accepted source SHA-256:
  `c8d8b19b7ac6e47db27209bf6bc4be2d41f2e90019a40e88999571796017f905`.
- Execution manifest: 85,061 bytes;
  `81127cbf8222f75c907fcda45a5c24e04eeab470914d354b7741c768717929ca`.
- `retention_evidence.tar.gz`: 1,978,842 bytes;
  `d9476d16bef55aff84b75d467ce06ac876a247a8b7ee2362d6f468b2c677166d`.
- `retention_result.json`: 214 bytes;
  `0bd97e9191dd24c9182d6361f6f659919679273ba615b5376537731fad1a8ecb`.

The original complete-output fetch failed after 119 small files. The selected
manifest-bound read finished in 63.57 seconds. All 455 extracted archive members
also independently matched the original execution manifest. The cloud study
used Python 3.13.18 / NumPy 2.1.3, took 17.979 seconds, and passed 20/20 cold
replay plus fresh inference checks. These are actual cloud results; local
reference runs remain separate evidence.

## Failed software execution

Provider `hc-44611dd8c0af15a14cc6150da405e21662c0481e`, kernel `150251842`
version `1`, source
`367efd2801599de24fcbffb8f11aea02052bf7e721c38ffa10d189b23738def0`
ended in `ERROR` before the provider wrapper emitted its execution manifest.
The explicitly authorized diagnostic path reads only `software_result.json`,
with a 65,536-byte ceiling, after the same account/source/version checks.

Its state is `UNMANIFESTED_FAILURE_DIAGNOSTIC`; it is not scientific efficacy
evidence and it retains `ERROR`. The recovered 756-byte JSON has SHA-256
`5103b25e2d820bfefabdb52e4a8521f62d79423aa366f5a6e5d09da5533285d4`.
It records `AttributeError: 'dict' object has no attribute 'model_type'`, zero
attempted cases, zero forwards, and all 180 cases not run. Provider display
metadata contained duplicate basenames and an incorrect 914-byte size. The
fixed-version full-path catalog, actual HTTP length, and local digest are
recorded; no execution manifest or successful model evaluation is invented.

The helper never prints signed URLs or credentials. Large payload transport
timeouts remain possible: the installed downloader uses a per-open/read timeout
and a redirect loop, not three automatic payload retries. A later task-owned
caller may explicitly lengthen this timeout while retaining all identity,
manifest, HTTP-length and byte-budget checks.
