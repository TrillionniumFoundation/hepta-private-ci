# Fixed unified-exec process and bounded-output semantic review

Snapshot: `22e9f7df460818ba9aaeadd0e08961ca1e81abda`. Seven previously uncovered complete source files, 50,001 bytes, were read. Input map `b7edda0575836a6c547948f3f1755b7177a28d5e` binds all originals and the 11 source test methods. No source was changed and no test, child, network call or model was executed.

## Actual architecture and state

The production wrapper handles both a local ExecCommandSession and the ExecProcess trait supplied by an execution server. Local and server transport paths share a watch-channel ProcessState, two bounded output buffers, notifications, an interaction mutex and cancellation state. The output-task guard marks the stream closed even when the task is aborted; output closed, process exit code and failure_message are separate fields.

The module's approval/sandbox/retry flow is documentation of the separate orchestrator/manager. This batch does not certify those policy implementations. The 64-process constant is declared here; enforcement and eviction require the unread manager. Poll timing is explicitly clamped, with the separate Windows initial minimum, while requested output-token resolution only supplies a default and does not establish a global memory limit.

ProcessState preserves existing failure and sandbox flags when recording exit. A failed transport records logical termination even without an observed numeric exit code. The wrapper prefers an actual local handle exit code when available. These records must not be treated as a provider's independent durable terminal or an OS wait/reap proof.

## Bounded output semantics

HeadTailBuffer stores a stable prefix and the most recent suffix. The default retained payload budget is 1 MiB, split floor-half to head and the remainder to tail. Incoming excess displaces old tail bytes before skipping excess new bytes. The omitted count saturates rather than wrapping. Combining two buffers preserves their existing omitted counts and the prefix/suffix of the concatenated stream.

The rendered omission marker is additional to the retained-byte budget; it does not make the buffer a byte-identical full transcript. Empty and one-byte capacities have explicit logic and tests. Vec and VecDeque allocation capacities, upstream channels and chunk allocation remain outside the retained-length invariant, so it is not a hard process RSS guarantee.

The process has a polling buffer and a separate cumulative transcript, both bounded. Each chunk is added to the transcript before polling can consume it, with neither mutex held while obtaining the other. The downstream broadcast has capacity64; a late subscriber cannot independently reconstruct the original stream from that broadcast.

## Explicit completeness limitation

The local input broadcast receiver handles `RecvError::Lagged(_)` by continuing. The skipped chunks are not passed through capture_output_chunk and the dropped count is not added to HeadTailBuffer.omitted_bytes. Consequently the buffer's omission count measures its own retained-data cap, not all possible loss upstream of that buffer. This is a concrete source-path limitation, not a demonstrated observed loss incident. The actual PTY producer/backpressure and manager output contract were not yet fully read, so this batch does not quantify reachability under a particular workload or claim that an existing H experiment log was corrupted.

The execution-server branch explicitly attempts a read catch-up on a sequence gap, a lagged event, or missing sandbox-denial metadata. It deduplicates by sequence and preserves failure/closed flags separately. It relies on the server read contract for the completeness of returned chunks. Older peers without sandbox_type are not assigned a guessed backend.

These tool transport summaries cannot substitute for the separately qualified H whole-byte readback and durable-receipt path used by the research fixtures. No prior HIA/R1 scientific original is invalidated by this source observation.

## Lifecycle and error boundaries

The sandbox-denial heuristic runs only once the wrapper considers the process exited, and is skipped for an unclassified unsandboxed backend unless the executor explicitly reported denial. Heuristic classification uses the retained output snapshot and can therefore be bounded/partial. It is not itself an authorization to rerun without a sandbox; that decision is outside the reviewed wrapper.

Remote UnknownProcess and StdinClosed responses both mark logical exit and cancel waiting. A source test explicitly expects the latter. Whether StdinClosed implies a no-longer-running process must be checked against the real remote writer contract before calling this a product defect; no claim of such an incident or permission bypass is made here. Starting returns a write failure without the same terminal update.

terminate_confirmed awaits a remote termination reply before changing state, and preserves state on a remote termination error. The local branch delegates to the local handle's terminate implementation. This wrapper alone does not establish the deeper signal/reap semantics of that handle. Drop requests termination and aborts output processing; fail_and_terminate preserves the first failure message.

## Tests read and coverage

Six buffer tests cover ordinary overflow, zero/one capacities, a large tail replacement, multi-chunk accumulation and tiny/empty chunks. Five Unix-gated asynchronous wrapper tests use a MockExecProcess: unknown process, closed stdin, first failure preservation, successful-only confirmed termination, and sandbox-type preservation. They are source fixtures, not native execution evidence. They do not independently exercise a real remote transport, real PID ownership, output lag recovery or the separate manager.

All seven fixed path/blob pairs are new relative to ledger `493bf74e6c8207d6788d7576447aab31ef972ae3`. Counting their whole semantic reads gives 3,780 / 15,206 and 11,426 pending; core coverage becomes 358 / 704. Source collection, the unreviewed manager/backend dependencies and new research code receive no credit. This batch establishes transport semantics and remaining evidence boundaries, not encoder/NDU/decoder correctness or a completed repository audit.
