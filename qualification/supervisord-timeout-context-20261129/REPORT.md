# Supervisor RPC timeout context

Two original macOS product runs reached the supervisor client's read deadline without identifying the RPC. This change adds the static method name and existing request ID to each original connect, write and read timeout. The read error also reports the number of bytes already appended to its bounded response buffer. The next original native run can use these fields to distinguish a missing reply from a partially appended reply and locate the corresponding call.

## Exact source and change

The sole parent is `61f474fea179440fd47beef543c3834f10d43b43` (#7446), tree `01c451f7442a6952a2844febd9b04b6eaa372416`. The only changed code file is `codex-rs/hepta-supervisor/src/daemon_client.rs`, whose original blob is `c42363371933701ad894c6e2007f883eb5fee2ee`. Its protocol enum was separately read at this parent, blob `8745d6640b0e2d8e8b758a230ccd8c9f5317f8e2`; all 15 variants have an exhaustive static label.

The client still allocates its request ID once, validates and encodes the same request, creates one connection, writes the same newline-terminated bounded frame, reads through the same bounded reader, and verifies the same response schema and request identity. Each existing timeout still uses the original two-second duration. The inner I/O error continues through the original `?` conversion; only the outer `Elapsed` gains text in the existing `SupervisorError::Invalid` variant.

Labels contain no request fields. The diagnostics contain no socket path, agent identity, release identity, signed envelope, response content or panic content. `received_bytes` means the response vector's current length; it does not count all bytes that may have reached the socket. Formatting happens only when an original timeout occurs. The new match returns static strings and retains no borrow of the subsequently moved request method.

No retry, deadline extension, task, counter, synchronization object, scheduling change, protocol field or permission is introduced. A timed-out request retains its original uncertain-outcome semantics; the diagnostic does not authorize replay or infer whether a mutation took effect.

## Original evidence

- Intel job [141427416480](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46288698321/job/141427416480): original `supervisord_product_e2e` process case failed after 53.54 seconds with `supervisord read timed out`. Full decoded log: 1,269,072 bytes, SHA256 `c0ba05874bb011241764e5c34b24df3fe6870d37fe1eae9c5fc1fc8738751ab2`.
- ARM job [141444133409](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46294096192/job/141444133409): the same case failed after 70.56 seconds with the same read-stage error. Full decoded log: 1,028,553 bytes, SHA256 `b772b3d5f6be112f9f620575246f9c15352d8c4c0229bedafe3bf128bf23b761`.

The accompanying read-only review binds the eight relevant source files at both actual checkouts. The Intel source already contained the earlier write-half shutdown removal, while the ARM source did not. Both failures reached the later read stage. The original logs identify neither the method nor the causal server wait; adding context is an observability improvement, not a claim to have fixed that cause.

## Review and validation

An independent static review checked the exact protocol variants, borrow lifetimes, outer versus inner error propagation, output fields, original budgets and frame checks. Removing exactly the diagnostic match and three message expansions reconstructs the entire original client file byte-for-byte. Every test and assertion remains unchanged. The original formatter input was initially incomplete in the sparse checkout: the first `just fmt` refused the missing `scripts/just-shell.py`. The second completed with the formatter's fallback edition 2021, which reordered imports. After restoring both exact parent Cargo manifests, the third unchanged `just fmt` used the original workspace edition 2024 and returned 0, restoring the original import order. All three attempts and the intermediate source are retained. The final patch matches the independently reviewed proposal. `git diff --check HEAD --` returned 0.

No local Rust compile or runtime pass is claimed. Earlier native attempts established that this container refuses AF_UNIX creation; the existing platform CI remains responsible for compiling and executing the actual candidate. No local test, CI rerun or new performance experiment was performed for this diagnostic patch.

The evidence archive contains the complete original logs as gzip, source bindings, original review, before/after source, full patch, isolated checkout identity, all formatter attempts and the exact preservation receipt. Its adjacent manifest records every member's size and SHA256. Root and peer reviews remain distinct from native execution qualification.
