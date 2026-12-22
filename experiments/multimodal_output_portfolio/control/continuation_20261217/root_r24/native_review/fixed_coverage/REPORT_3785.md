# Whole-source review: unified command handler, continuation and process manager

Fixed snapshot: 22e9f7df460818ba9aaeadd0e08961ca1e81abda.
Fixed core tree: fed0257c34e50cbf9d1b66decadb654cbdcbcb11.
Complete input map: ac137b5a573606c7eff76a04f9982050baf7230b.
Prior coverage ledger: 9d2eb677f297687baa30ffe4bc73ef37c9565988.

## Scope and exact coverage

All five mapped bodies were read in full, including the complete 62,198-byte process manager. The parent handler, exec_command handler, write_stdin handler, their existing test module and manager total 107,588 bytes. Fifteen declared methods in the test file were read; zero were executed by this reviewer. These five exact (path, blob) pairs were absent from the prior ledger and are present in the complete fixed core tree.

The incremental count is 3,780 to 3,785 of the unchanged 15,206-file denominator, leaving 11,421. Within the complete fixed core subtree this is 358 to 363 of 704 blob paths. These are source-semantic reads, not a native qualification, a fresh whole-repository census or an assertion that the audit is complete. The official external HIA package source collection and later experimental model code do not add fixed-snapshot coverage.

## Definite finding: EXEC-ID-RESERVATION-01

The real exec_command handler reserves an ID before fallible get_command. A selected-environment login refusal or local zsh-fork explicit-shell refusal returns without release. The manager inserts into reserved_process_ids, its plain i32 is not guarded, and reservation-only entries are outside process pruning/listing. terminate_all_processes clears them.

The complete source finding, boundaries and real-test proposal are e48e429f75ebbcbb3a1155f97f896d0b1245e7bc. Minimal complete after images: production 1a8a5f6bceca26c3dc9b9e1bbb6657773e91c7a7 and existing test file 6c46421c254cf68585b0f98902dd8133296551b0. The sole production allocation moves after successful command resolution. No process/permission/sandbox policy changes.

The four relevant main bodies were also fetched at immutable 8b7e735bfd83099a13fcdab8d4073e512aaf141f and are byte-identical to these fixed preimages, recorded in 3643966c690c7ff066d71e292e1b5ef299edcddd. Native compilation/testing remains pending, and later main must be compared again before publication. No incident or live exhaustion is claimed. Async cancellation after allocation is not solved by this narrow repair.

## Environment and authorization wiring

Environment selection precedes relative-workdir interpretation. Host-local sandbox paths require native PathUri conventions when that backend needs native cwd; remote filesystem paths remain under the selected environment's actual abstraction. Login is checked against the selected environment configuration, rather than only a static tool-spec hint.

For a remote environment, the explicit shell request is checked by shell type and execution uses the environment's reported shell. This is not proof that an arbitrary supplied shell pathname is executed exactly; the source's TODO is retained. The reviewed code does not establish a permission bypass.

The raw-command pre-hook uses the Bash hook name and only replaces the command text; the other typed arguments retain their own validation. Permission rejection, patch handling and manager-open errors have explicit ID cleanup. The process-resolution leak occurs earlier than those paths.

## Continuation, concurrency and observable output

write_stdin may be dispatched concurrently for different sessions. The manager serializes interaction with the same process using its interaction mutex and confirms Arc identity after acquiring the lock, so a replaced store entry is not silently treated as the originally observed process.

write_stdin is continuation of an already authorized process, not a second command-launch pre-hook. Empty polls and nonempty writes have different yield limits. Non-tty processes accept the interrupt convention but reject ordinary stdin bytes as StdinClosed. Post-tool-use input/id/response tie terminal polling back to the originating exec call and command.

The actual live process is stored before the initial yield. InitialExecCommandGuard only marks initial_exec_command_active false and holds metrics state; it is not a drop guard for the earlier reservation.

The manager's process cap is soft. Pruning protects the eight most recent processes, prefers completed entries, and avoids stealing an interaction/event-publication lock. Temporarily exceeding the soft cap is explicit behavior. This is neither a hard cap on all reservations nor a process-memory limit.

Responses are bounded head/tail observations with omission metadata and approximate token counts. They are not complete durable transcript artifacts. After logical exit, the manager waits only a bounded 50 ms for output closure. A cancellation/exit signal by itself does not establish stream EOF or independent OS reaping.

## Network denial and ownership boundaries

Deferred network-denial monitoring can terminate a running process and alter the supervisory result. A bounded late-denial check remains distinct from ordinary process exit; approval registrations and process IDs are cleaned up on the reviewed explicit paths. No policy guard is relaxed in this batch.

Actual PID/group ownership, child reaping and transport/backpressure guarantees remain delegated to the underlying local or remote process implementation. The wrapper's logical terminal state is not standalone evidence of these OS properties.

The previous process.rs review identified a local broadcast Lagged-to-continue boundary. Reading this manager does not prove that upstream lost chunks are counted in the visible omission metadata. The real PTY/output producer and remote execution contracts still need review before classifying that boundary as a concrete data-loss bug. No already accepted H evidence or separate whole-file native capture is invalidated by this unresolved source question.

## Relation to the multimodal research goal

These files implement actual command dispatch, continuation, cleanup and observation used by the research/development loop. They do not execute the model encoder, Hepta cell, global NDU or shared-theta training as part of their own control logic. Reliable execution provenance supports the experimental claims but cannot replace checking that scientific producer/evaluator chain.

The source findings here are kept separate from the already qualified standalone HIA reference-head native call, from later J1/R1/R2 scientific receipts and from the fixed-snapshot semantic denominator.
