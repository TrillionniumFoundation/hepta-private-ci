# Exact executed sources and historical restorations

The two original archives, `circuit_growth.py.gz` and `batch_comparison.py.gz`,
retain the exact successful execution bytes before publication removed one final
empty line. Their execution and current-file hashes remain in
[`execution_source_provenance.json`](../execution_source_provenance.json).

Final delivery review identified three earlier execution hashes without matching
archived bytes. All three are now restored exactly by reversing the explicitly
known later edits, with **one justified candidate restoration per item** and a
full SHA256 match to the unchanged original result record. No hash search or
experiment rerun was performed. These are delivery-time restorations; they are
not described as snapshots captured before the original executions.

| Exact historical archive | Original result binding | Restoration |
|---|---|---|
| [run_experiment.reference.py.gz](run_experiment.reference.py.gz) | `results/reference/results.json`, `runner_sha256 = ead8725204cdf36687c6e089db2bccc7dfe7f743182b6be8d720172a247f56a9` | Reverse the five later proportional-prior control edits; preserve the earlier full-fitting timings and native-failure handling |
| [PROTOCOL_NOTES.reference.md.gz](PROTOCOL_NOTES.reference.md.gz) | Same reference result, `protocol_notes_sha256 = c8ab02f5107387b865189284bfc91c9fadc52e7bd3b4e4187f298912d783309c` | Remove only the later six-line secondary-control paragraph |
| [circuit_growth.failed.py.gz](circuit_growth.failed.py.gz) | `results/circuit_execution_failure.json`, `runner_sha256 = 0e02507af6a34fe5847392ced55d892468aee99eb28612c412ab4814a67b5c8b` | Reverse only the documented prediction-key-prefix serialization repair |

The corresponding `.restore.patch` files show every reversed byte-level text
edit. The provenance records identify each recovery base and its hash, patch and
archive hashes, original result hash, and original hash field. Current successful
source files and all experiment result files are unchanged.

For a historical replay, decompress the selected version into a separate copy
of the experiment directory under its original filename, retaining the same
fixture and protocol files. The reference runner belongs with the reference
protocol notes. The archived failed Circuit runner deliberately retains its
duplicate `base` keyword failure; it is preserved to inspect or reproduce that
failure, not as an alternative successful implementation. The successful Circuit
source remains independently archived alongside it.
