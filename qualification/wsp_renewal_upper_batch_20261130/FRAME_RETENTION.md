# Append-only whole-world storage

The earlier PR7530 tests remain evidence for the original ZIP replacement format. Their manufactured batch elapsed times remain 94.456 seconds locally and 175.246 seconds in CI. This separate schema changes physical storage only; it does not rerun those numerical tests or change any head, world, score, DP, gate or statistical rule.

## Why this version is needed

Replacing and verifying an entire group after every world repeatedly processes old bytes. This writer appends each whole-world frame once, verifies that new frame, and performs one final full verification. A compact manifest is still replaced after each committed world. Its small repeated writes and all compression/hash/read work remain charged.

Each frame contains the exact original CURRENT bytes, either raw or losslessly zlib-compressed. Both representations have independent size and SHA checks. Each frame is indivisible. The original 32 MiB world, 64 MiB group, 448 MiB group aggregate and two 4 MiB metadata caps remain unchanged. There are 29 GROUP_nn.frames files, CURRENT_WORLD.bin, MANIFEST.json and LEDGER.jsonl: exactly 32 declared artifacts. A temporary manifest is at most 4 MiB; no temporary copy of a whole 64 MiB group is required.

## Failure contract

A world is accepted only after its frame and manifest and completion-ledger event are durably acknowledged. CURRENT is then cleared. An acknowledgement error stops the writer. A cold reader may verify the manifest-committed prefix and describe additional bytes, but cannot promote those bytes or resume any scientific world. Authentication of the manifest, actual cloud terminal, whole artifact hashes, and all statistical eligibility remains outside this pure storage component.

## Ledger capacity

FRAME_LEDGER_BOUND.json binds the current source counter catalogue. A flat uint64 snapshot is at most 3,322 bytes; the implementation permits at most 3,400. The original run_batch has 1,024 per-world events, three small setup events and one terminal success or failure event. With conservative wrapper and field bounds the ledger is at most 4,072,096 bytes, below 4,194,304. Counts, field sizes and whole-file size are checked at runtime. No additional cloud startup events may be inserted without revising this bound.

## Evidence limits

The new tests use manufactured byte files. They test both codecs, all512 storage commits, exact final roundtrips, actual fsync followed by lost acknowledgement, manifest/ledger failure, cold committed-prefix inspection, and hard caps. They execute no model, sampler or DP. The recovered historical437-state graph and H have not yet been physically encoded: the local executor disconnected before that measurement. Its missing X and new candidate scores will not be invented. Compression feasibility and total scientific CPU for real future worlds remain unproved until separately measured and admitted.
