# Frozen task and patch adapter: task-schema stage

This stage reads the test schema of the same fixed public SWE-Gym task file already
identified by the prior schema investigation. It does not run a task, evaluator,
model, Docker image, training update, or payment operation. All outcomes retain
`DENY_ALL`; a schema-valid row is not an admitted scientific task.

`READ_PINS.json` fixes the original 43,644,473-byte Parquet file at dataset commit
`bb94ed9e39bbeb96a7fcbfb533b80f25a7fd59cb`, SHA256
`60569cea74bb281f7a5579467436a2bc1932c6e0c5f2f7fa0d084392abd9ad97`.
It also fixes 29 actual decoder source/package files, independently compared with
the original hyparquet 1.33.2 tarball and its recorded SHA512 integrity value.
The reader hashes the complete input and decodes that same in-memory buffer.

The policy was written before the first read of these test columns: both test
lists must be nonempty arrays, or JSON strings parsing to such arrays; names must
be nonempty strings, unique within each list, and disjoint across the two lists.
Parsing failure remains an error. Duplicate instance IDs mark every affected row;
no map overwrite removes a row from the denominator. Nothing normalizes test names
or changes their order. The projection hash uses the declared column order and
original decoded values, including the original test-list representation.

The actual first read retained all 2,438 physical rows and distinct instance IDs.
There were 210 empty PASS_TO_PASS lists; 2,228 rows satisfied this strict schema.
No ID duplication, parsing/type error, repeated test name, or overlapping test set
was observed. The gold `patch` column was not decoded. The 210 rows remain in the
report; they are not silently dropped or declared erroneous official tasks.
PASS_TO_PASS is a task's software regression-test list, not a Cell's separate
continual-learning retention panel. Neither count certifies learning or retention.

Run the seven authored schema controls with `node schema_controls.mjs`. To repeat
only the read-only schema check, provide the exact original file and the verified
decoder package directory; the output must be new:

```sh
node read_task_schema.mjs /path/to/gym.parquet /path/to/decoder/package /new/READBACK.json
```

The original read and subsequent independent evidence verification are retained in
separate evidence stages. No data split, scientific threshold, or missing field in
the existing Cell science protocol is changed. A later binding stage validates a
separate producer patch and evaluator metadata; neither stage authenticates an
external producer or grants execution authority.
