# Independent TLS fixture review

Reviewer: /root/ci_learning (read-only source review, not GitHub approval).
Reviewed helper SHA256 d82beca67aebba19d80433e788b129f6d5981da6f01f4cda33f06c90fc79f4ad and regression SHA256 863231fe003b1564474f2f3aeb7481fb2f27a1a14ef83efb5b13657a4c4c768d.

The helper reads the complete five-byte record header and u16-sized body, rejects premature EOF, recomputes read timeouts against one Instant deadline, sends the fatal alert before half-closing writes, then drains the receive side. Reset/NotConnected is tolerated only during closing. Production fallback classification is unchanged. The large-record regression exercises the original unread-data reset.

Precise limits: write_all receives one initial remaining write timeout; repeated partial writes or EINTR do not establish a mathematical absolute total I/O bound. The alert is seven bytes. The trailing-byte threshold is checked after a 4096-byte read, so the fixture may consume up to 4096 bytes beyond its 65536-byte rejection threshold before rejecting. Do not describe this as a strict 64 KiB total-read cap. These are local test-fixture bounds; they do not alter production TLS policy.

Root review: final rustfmt only expands the time_left ok_or_else expression into a block and multiline argument list. The parent fixture and added regression are byte-identical to the passing test epoch. No tests were run after final fix/fmt, as required by the repository's source-epoch workflow.
