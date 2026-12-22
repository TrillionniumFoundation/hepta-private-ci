# Supplied test bytes and an untrusted candidate label

This module compares supplied bytes for the existing Linux empty-patch worker. It does not authenticate an execution, grader, producer, or expected manifest. A task can print invented result lines. Even a complete relation returns `label_truth_verified=false`, both owner flags false, `physical_costs=null`, and `admission=DENY_ALL`; it grants no Memory, Replay, training, adoption, or payment permission.

The source parent is `c9e15507ba63b72b573f05d3ad4be8eeb2daf379`, tree `9ea6849f4208b52e98355ca73a026e5bde882508` (#7922). This is a separate component; it does not change the existing visible-input adapter or populate its two producer slots.

## Interface and exact scope

`inspect_observation(files, expected_bytes)` accepts an in-memory dictionary of exact `bytes` values and a JSON byte string. The expected document has exactly `schema`, `profile`, `instance_id`, `declared_evaluation_binding_sha256`, `container_id`, and `files`; its file manifest records exact `bytes` and `sha256`. The optional evaluation binding is a caller declaration and may be null. No digest proves who performed a task.

| Input key               | Existing artifact                                                   |
| ----------------------- | ------------------------------------------------------------------- |
| `frozen`                | `FROZEN_TESTS.json`                                                 |
| `log`                   | The original `test_output.txt`                                      |
| `parsed`                | `PARSED_STATUSES.json`                                              |
| `panels`                | `COMPLETE_TEST_PANELS.json`                                         |
| `report`                | The official `report.json`                                          |
| `worker`                | The worker's `RESULT.json`                                          |
| `child`, `child_output` | The actual `original-evaluator` command receipt and captured output |
| `exec`, `stream`        | The recorded `/bin/bash /eval.sh` creation and stream receipts      |
| `patch`                 | The original zero-byte empty candidate                              |

The profile is `pytest-summary-existing-empty-worker-v1`. Both assigned panels must be nonempty, with globally unique whitespace-free pytest node IDs: the first `::`-separated segment ends in `.py`, and every segment is nonempty. The same predicate validates assigned names and recognizes additional nodes. Each assigned name must have exactly one `PASSED` or `FAILED` summary line. Missing, repeated, additional, unknown, `ERROR`, `SKIPPED`, `XFAIL`, or `XPASS` observations are incomplete. Leading ASCII spaces and tabs are parsed; a space/tab-separated line with a node ID in the second position is checked even when its status token has an unexpected spelling or length. Documentation directives ending in `::` are not node IDs. Other layouts, ANSI escapes, and other control-character formats are not supported by this narrow profile.

The independently extracted map must equal the supplied official parser map, panel records, and every official success/failure list. Resolution must equal the complete named binary outcomes. The worker's embedded report is compared without treating JSON booleans as numbers. Timeout, nonterminal or unsuccessful child receipts, ambiguous evaluator execs, wrong container/exec identities, incomplete streams, and mismatched raw-output hashes leave `untrusted_candidate_label=null`; unknown outcomes and costs are never replaced with zero.

The existing worker returns code 0 only for `EXPECTED_EMPTY_BASELINE_OBSERVED`: all F2P tests fail and all P2P tests pass. This profile therefore produces only an untrusted `FAIL` candidate. An otherwise complete all-passed relation is rejected as `empty_profile_mismatch`. A generic producer success profile is **not implemented**. The legacy field `all_46_named_tests_observed` is checked as a claim; the denominator is independently counted from the unique assigned names, not from that field's spelling. Linux `waitid`/`wait4` receipt fields are checked for consistency, not used to authenticate a process or meter its container.

Before JSON parsing or hashing, the entry checks all file types and byte lengths: eight JSON inputs at most 256 KiB each, raw test output at most 4 MiB, child output at most 64 KiB, and an empty patch; the expected document is at most 16 KiB. JSON rejects duplicate decoded keys, nonfinite numbers, invalid UTF-8 and unpaired surrogates, with depth 16, 10,000 nodes, 16 KiB strings, and signed-integer magnitude at most `2**63-1`. There are at most 1,024 assigned tests and 256 recorded execs. These are this component's limits, not a change to the harness's original limits.

## Preparation evidence

`controls.py` uses authored byte/JSON fixtures only. It starts no process, network request, task, model, owner, or native code. The preparation archive preserves these distinct actual executions:

| Preparation                                                    | Actual result                                                                                                                                        |
| -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| Initial candidate                                              | 45 pure controls passed; saved e3 bytes produced the expected untrusted relation                                                                     |
| First added status-prefix controls                             | 45 passed, 3 failed: the fixtures were rejected later by a stale stream hash, not by status classification                                           |
| Same three fixtures with their stream hashes correctly rebound | 45 passed, 3 failed: the initial parser ignored the additional unsupported statuses                                                                  |
| Two-line parser correction, same strengthened controls         | 48 passed, 0 failed                                                                                                                                  |
| Root review: three fully rebound leading-space/tab cases       | Earlier 48-control candidate: 48 passed, 3 failed on the expanded 51-case suite                                                                      |
| Initial leading-whitespace fix                                 | 51 controls passed, but the saved e3 readback failed: indented documentation directives were mistaken for nodes                                      |
| Added documentation positive control                           | 51 passed, 1 failed before the shared node-grammar correction; 52 passed, 0 failed after it                                                          |
| Final ASCII space/tab parsing and shared node predicate        | Same 52 controls passed; same saved e3 bytes: 46 assigned, 10 `FAILED`, 36 `PASSED`, untrusted `FAIL`, evaluation binding null, all authority denied |

The e3 example is already exposed development material, archive SHA-256 `356e1050a9aab2b21992d8109391c61ec33a8815f5aac51f7ee321abbe5d9af8` (212,652,690 bytes). Preparation checked its whole byte identity and extracted eleven named members; it did not re-run the full archive verifier, import official archive code, or execute a task. It is one empty-patch attempt, not two producers, a training sample admission, or an untouched final task. The full original archive is held separately; the preparation ZIP retains only the exact selected inputs and this component's original preparation records.

The distinction is required by the [fixed official grader](https://github.com/SWE-Gym/SWE-Bench-Fork/blob/242429c188fcfd06aad13fce9a54d450470bf0ac/swebench/harness/grading.py): its `test_passed` accepts `XFAIL`, `test_failed` includes missing cases and `ERROR`, and unclassified cases can be omitted from success/failure denominators. A standalone `resolved` field is insufficient. This module does not change that grader or its historical results.

Original project formatting is recorded separately from the pure controls. The repository formatter selects no language group for `qualification/*.py` or this Markdown; the original pinned Prettier formats the README. The first formatter records belong to the earlier candidate; root review then required a new semantic source epoch. No tests run after the final formatting, and its Python source bytes remain the same as the final 52-control execution. No native or scientific qualification is claimed.

## Restoring the original evidence file

The complete `TEST_OBSERVATION_PREPARATION.zip` is retained byte for byte in Git commit
`026777d3aad11328f6f952fdfa2b46a72806befa`. The current checkout stores
`retained_file.json`, which pins its original path, mode, Git blob, byte length
and SHA-256. Original README bytes remain the prefix above this addendum;
historical metadata and its original success and failure observations are
unchanged. Historical README hashes refer to that original prefix.

From the repository root, restore the original path with:

```sh
python3 scripts/restore_retained_file.py \
  --pin qualification/test-observation-byte-relation-20261201-fadf/retained_file.json \
  --output qualification/test-observation-byte-relation-20261201-fadf/TEST_OBSERVATION_PREPARATION.zip
```

This command reads only local inputs and validates the complete file before
creating the output exclusively. It does not extract or execute the archive.
For a shallow checkout or source ZIP without the pinned objects, append either
`--source-repository /path/to/complete/local/repository` or
`--artifact-file /path/to/the/original/TEST_OBSERVATION_PREPARATION.zip` to the command. Missing
objects cause an explicit refusal; no network fetch is attempted. Existing
corrupt local files are refused instead of falling back to another source, and
an existing output is never overwritten. A restored historical archive does
not establish qualification for a later source revision.
