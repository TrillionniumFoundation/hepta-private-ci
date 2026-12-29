# Bounded files and actual API journal

This is source implementation, not model execution evidence. The executable
and independent owner still require their own source/control freeze.

## Input and output boundaries

files.rs reads a regular descriptor with a fixed maximum and at most one
extra byte. It compares descriptor and named-path identity before and after
the bounded read, including device, inode, length, and modification/change
timestamps. Symlink terminal paths, replaced/truncated/grown files and
oversized inputs are rejected. Parent directories are part of the controlled
workspace; this is not a hostile-filesystem security proof.

Requests are at most 65536 bytes, manifests 32768, and artifact payloads use
the actual exported MAX_MEMORY_CELL_ARTIFACT_BYTES. The request bound is
stricter than the specification's general 1 MiB control-file ceiling. There
is no reduction of mathematical precision, head count or query capacity.

A journal creates a previously absent output directory. REQUEST.raw is the
exact request bytes. EVENTS.jsonl is create-only, with at most 48 records,
65536 bytes per complete newline-terminated JSON record, and 1048576 total
bytes. Each successful record write is synced before the method proceeds.
Failed or partial writes poison the journal. No later result can be
published through that journal.

Final readback freezes the expected record count and byte vector before
reading. It reads no more than frozen_bytes+1, then requires byte equality,
the frozen newline count, and descriptor/path identity. Thus concurrent
growth cannot turn readback into an unbounded line loop. Any readback error
also poisons the journal. This source deliberately carries forward the
bounded-readback fixes found in earlier HCSN journals.

RESULT.json is published using a synced create-only pending file and an
atomic create-only hard link, followed by directory sync. The pending file
is removed only after publication. If an operation fails, partial files and
the actual stderr remain evidence; an existing result is never overwritten.
The caller must require the successful child termination and complete
independent result/journal validation, not just the result path's existence.

## Exactly which calls are counted

Four computational public API categories are counted separately:

- MemoryCellArtifactV1::from_bytes.
- MemoryCellModelPortV1::from_bytes.
- MemoryCellArtifactV1::head_edit_bound.
- MemoryCellModelPortV1::predict_q12.

Each carries a local monotonically increasing call_id. A durable api_request
precedes invocation. api_return follows the actual method return and records
success/output or the actual error. Returned successful objects are
serialized by a small typed projection supplied by the executable.

Counters report requests, returns, and successes in each category. They do
not pretend every getter is an independently timed computational method, or
infer hidden calls such as the artifact decode performed inside a port
constructor. A constructor count is not a raw model prediction count.

An unmatched durable request can precede or follow entry to the actual
method. Its unobserved execution/completion is unknown; it is never
converted to zero calls. A process killed between return and durable return
publication likewise has an unresolved request. The independent caller
must retain this uncertainty and refuse owner adoption.

The api_return call_wall_ns covers the method call itself, including its
own library work. It excludes request/return serialization, fsync and
external process setup. Event elapsed_ns starts after journal creation.
The caller separately measures full child, authority-guard and owner-lock
intervals. These overlapping durations are not summed as independent work.

## Authority and result meaning

The journal grants no model authority and creates no ordinary execute
runtime receipt. The approved local registry guard must cover the actual
child use and confirmed completion. A complete readout/bound result is an
input to strict owner validation. It is not a model adoption, a Cell state
publication, useful-work reward, or production revocation lease.
