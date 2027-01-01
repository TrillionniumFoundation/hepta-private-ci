# Signed DAG and TV104 integration: original ordinary tests

Status: SOURCE_ONLY_METADATA_AND_TESTS_NOT_RUN. Runtime is the sole executor and Git ref writer. This package reuses preparation carrier f3132552c9ad55cf342c2cbcfbc30cfd2955c3de; no BUILD, AST, import, test, candidate, reference, model or provider operation has been executed for this preparation.

## Exact original inputs

| Task | Original packet / acceptance | Entry | Frozen method count | Source files |
| --- | --- | --- | ---: | ---: |
| signed bounded DAG | 062ad502c3ec5eb5c6641abef35cc43286a74816 / 1e27750e6165387c78e8054bb17fbf25d98eba67 | test_bounded_dag.DagTests | 8 | 32 originals + acceptance + launcher + supervisor = 35 |
| TV104 signed DAG integration | eb038e6f3bf3492c4640ff6f1b0b9faa31d67030 / db2b2ff6db37617869c228a81354ba80e80707f1 | test_tv104_bounded_dag.IntegrationTests | 10 | 31 originals + acceptance + launcher + supervisor = 34 |

All original files, including tests, package initialization files, dependencies, input values, assertions, frozen plans and historical documents, remain byte-identical. The actual imported code comes only from each task's own source/science_repo and source/tests. Each test file lacks a unittest.main entry; invoke the standard-library unittest module with its exact module name. Do not execute the test file as a script, add an __init__, rewrite imports, change test names, or invoke both test modules in one child.

The original signed-DAG plan contains 10 public evaluate calls (4 returns and 6 refusals/injected failures), 6 original leaf calls, 4 NDU backups, 8 Phi calls, 12 moment calls and 4 inverse calls. TV104 contains 26 public evaluate calls (23 new and 3 legacy; 2 returns and 24 refusals/injected failures), 5 original leaf calls, 3 backups, 6 Phi calls, 9 moment calls, 3 inverse calls, 11 TV enclose attempts with 3 returns, and 7 TV rational calls. These are source plans, not newly measured counters. No reference oracle or instrumentation is added.

## Narrow preparation delta

The eight-group task uses launcher e561145c6ca1888bc4148a1bed9635891360eb5b unchanged. The ten-group task uses the existing ten-group launcher fbffb02244756ab66ed501d0416bbd6fefe8af06 unchanged; its sole difference from the eight-group original is the already-reviewed stderr literal “Ran 10 tests in ”. Both tasks use completion_supervisor.py 4d631fc1e7190986d2f28c96ec6970544e095f9e unchanged.

The 80-line metadata builder differs from 4ad8db361a7080ef0304e9d7f7608f328cfecdd8 in exactly three lines: a fresh preparation root, the fixed import-root pair [science_repo, tests], and the two exact (test_module, test_file) bindings. The complete parent builder and a three-hunk patch are retained. No launcher, supervisor, scientific module, test, or scientific resource limit changes.

Preparation root: /tmp/ndu-ordinary-dag-tv104-preparation-ca8ebade3ce1-v1. Place the exact PREPARATION_INPUT_V1.json and BUILD_ORDINARY_RUNS_V1.py there only when Runtime performs the approved metadata binding. Task roots/request IDs are /tmp/ndu-joint-bounded-dag-ordinary8-ca8ebade3ce1-v1 and /tmp/ndu-tv104-joint-bounded-dag-ordinary10-ca8ebade3ce1-v1 (request IDs omit /tmp/). They are distinct from all leaf/Q32 task roots. The builder requires fresh task directories, hashes every source, enumerates original methods using AST without importing them, and binds the actual interpreter, platform and one available CPU. Concrete RUN and invocation bytes do not exist yet and must not be fabricated.

## Unchanged bounds and complete delivery

Each task separately retains the existing limits: at most one test invocation across all routes, zero automatic retries, one affinity CPU, per-process AS 512 MiB, per-process CPU 20 seconds, supervised tree wall 20 seconds plus 5 seconds cleanup, persistent outer wall 45 seconds, 512 KiB per child stream, parent FSIZE 4 MiB and minimum free space 128 MiB. There is no aggregate cgroup memory claim. Inner Work clocks and spent logical units are unchanged; the outer 20-second wall can terminate a test whose own existing Work deadline is longer.

The archive cap remains 63 pre-manifest originals, 4 MiB expanded original bytes, 2 MiB ZIP, with complete CRC and SHA verification. The two frozen source sets occupy 236261 and 226254 bytes, respectively; the largest source file is 22519 bytes. The launcher creates at most nine actual files, so normal complete archives contain at most 45 and 44 members including the manifest. The fixed source counts do not enlarge any byte cap or bypass a failed capacity check.

Reuse the existing ordinary orchestration: dispatch the concrete invocation once, retain the original process/session observations, wait for authoritative termination and ECHILD, and capture the complete carrier and ZIP bytes. Persist the complete immutable carrier and its CRC/SHA-verified ZIP in Library with the returned Library identity before reporting delivery complete. Preserve original stdout/stderr, RUN, source before/after, supervisor, terminal, failure and timeout records. Truncated output, UNKNOWN status, failure, missing archive or a Library gap cannot be converted to success or used to justify a scientific rerun. This preparation does not invent a new delivery script.

Passing these original ordinary cases would establish their bounded execution only. Natural calibration, true law provenance, physical costs, a robust lower pass, MP1/Q32 dispatch and full policy optimality remain outside this task.
