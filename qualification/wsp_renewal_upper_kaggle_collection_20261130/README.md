# Kaggle original-byte collection checker

These two local modules adapt complete fixed-version private Kaggle responses and
outputs to the original RetainedBatch callback interface. They issue no RPC,
perform no model/DP work, and have no provider or scientific authorization.

The required original chain is: fixed public source and execution profile;
original submit/status/download JSON; same private version1 kernel identity;
complete original console snapshot and exactly one final ACK; whole producer
manifest and HTTP lengths; original owner launch, reaping, group termination,
exit and cumulative costs; and only then the32 scientific files. An ACK reporting
scientific failure verifies and preserves the completed failure prefix and calls
no scientific consumer. An in-file success flag alone is insufficient.

## Recovered source and narrow revision

The original complete source readbacks were recovered from a prior independent
review, then fetched from Git blobs and independently hashed again. They were
not the later locally modified collection file:

- kaggle_receipts.py:9284 bytes, c9991f533857154234a35c85cc07ae418f640f784044c957dde8bb10ec3e253f.
- history/kaggle_collection_pre_budget_ack.py:11772 bytes,
  c156d6d456653f4e93116f3b4353f10c94c3724c3c8c7985417d4928f0c0ca99.

This revision changes only the nested whole-file read boundary. It checks the
budget before a bounded complete read, calls the original reader with a
nonthrowing accounting callback, immediately records the verified file pin, and
then checks the budget again. A deadline after successful full hashing therefore
keeps the known verified pin and complete work count. The file remains bounded
by the existing per-file cap and the external owner deadline; this does not make
the whole-file operation cooperatively interruptible.

The earlier four interface controls and one local post-hash control remain
historical records. Their complete local test source was unavailable during
recovery, so neither result is attributed to these reconstructed source bytes.
The new narrow control executes the actual nested read AST against the original
whole-file reader. It does not exercise provider authentication or512-world
semantic replay and does not replace those four earlier controls.

## Authority and location

Expected pins must come from the sole authenticated official launcher. Local
JSON consistency cannot establish that external provenance. All source, actual
numeric setup, cohort/draw/assembly, final process and complete semantic replay
conditions remain separate.

The original download.directory must equal the actual local directory passed
to collect_local. Copying original objects to another host requires an explicit
whole-hash transfer mapping in a separately qualified caller; never edit the
original receipt or manufacture its directory. This checker currently expects
the original download location.

The mutable prefix is an accounting object, not a disk durability certificate.
The caller must persist it synchronously. An incomplete whole file has no
verified-file claim. Unknown cleanup or a failed scientific ACK cannot authorize
the next batch.

The executable owned reader remains DRAFT. The old direct-account39-receipt
format, original4x512 scientific programs, schedules and gates are unchanged.
