# TLS alert fixture close repair

## Result and source boundary

This draft changes three test-only HTTP-client source files on parent e82fc1b599618b0922f7950dd820180f3eda03e2 (#7515). Production TLS fallback classification, certificate validation, retry eligibility and timeouts are unchanged. The patch is 169 insertions and 17 deletions. The new private helper is 114 lines; the regression is 47 lines.

The original macOS Intel blocking-CI retry (run 46330647353, attempt 2, job 141571464134) failed the URL-certificate-marker fallback test with ConnectionReset (OS code 54), one connection rather than the expected two. The fixture read only one 2048-byte TCP chunk before sending an alert and closing. A TCP read does not delimit a TLS record; closing with unread receive data can reset the connection and hide the intended protocol alert.

The repair reads the five-byte TLS record header and the complete nonempty u16-sized handshake record, sends the same seven-byte fatal protocol-version alert, half-closes the write direction, and drains the receive direction before returning. Both existing rejection fixtures use this helper. No production retry on generic connection reset was added.

## Actual executions

All tests ran in an isolated copy with a fresh target directory on ROG/Linux, Rust 1.96, two Cargo build jobs and reduced scheduling priority. The exact parent was fetched explicitly; 10,412 materialized parent file blobs matched before editing, and 725 absent paths were recorded. No old ELF was used as new qualification.

1. Original fixture plus the new regression: just test -p codex-http-client --lib protocol_alert_survives_a_large_client_hello_without_tcp_reset --locked --offline. One selected test failed with ConnectionReset (OS code 104), including the test runner's automatic retry; 83 tests were filtered. Exit 100. The regression sends one complete 8197-byte record (8192-byte payload), exceeding the old 2048-byte read. The source remained unchanged during the run.
2. Repaired fixture: just test -p codex-http-client --locked --offline. All 94 tests passed, zero skipped; reported test time 2.021 s and wrapper time about 4.27 s. This includes the original URL-marker case and the exact unchanged regression. The three source hashes remained unchanged during this run.
3. Scoped just fix -p codex-http-client --locked --offline exited 0 and changed none of the three candidate files.
4. The first just fmt exited 2 because the isolated promisor object database lacked an exact parent Supervisor blob needed by the formatter's Git scope. This was a real formatting command failure, not a test failure. Its raw stderr and receipt are retained. Eight exact parent blobs were then inserted from already verified local bytes, with their Git object identities checked; no network fallback or source alteration was used for this step.
5. The next just fmt and scoped git diff --check exited 0. Only rustfmt's expansion of the helper's final error closure changed the passing source. The parent fixture and regression remained byte-identical. No tests ran after final fix/fmt, in accordance with the repository workflow.

The before log SHA256 is fb4e3c45db417ac7bc14cdc51160fea4b462c19792f4deb7ab5645a91f889bbf; the passing suite log is b88c775a024da34f17edf594078003c2447219434044361d4635ed8ab6c842bd. Full retained logs, commands, source manifests and frozen source epochs are in EVIDENCE.tar.xz and indexed by FILES.json. RESULTS.json retains the structured run outcomes.

## Independent source review and exact limits

A separate agent reviewed the frozen helper and regression read-only; this is engineering review, not a GitHub approval. The receive loops recompute their remaining timeout from one absolute Instant deadline. The seven-byte write_all call receives an initial remaining write timeout; repeated partial writes or EINTR are not a mathematical absolute total-I/O deadline guarantee. The trailing receive threshold is 65536 bytes, checked after each 4096-byte read, so at most one extra buffer can be consumed before rejection. The allocation for the initial record is at most 65535 bytes. These precise bounds replace broader claims about an absolute deadline or a strict 64 KiB total read cap.

The regression constructs a complete record for the rejecting fixture, not a production-valid ClientHello implementation. The fixture does not parse its body. Linux reproduction and 94 passing Linux tests do not independently establish that the original macOS hosted job is now green; that requires the new exact-head hosted CI. The separate five-agent peer-health failure in the same macOS job remains a separate investigation. This change is not evidence of model quality, useful-work revenue, independent user demand, or foundation-model emergence.

## Provenance

The included macOS log is explicitly a labelled excerpt with the SHA256 of the complete retrieved job log and its original URL; it is not represented as a full CI-log archive. The complete local before/after/lint/format logs are archived. Build and tooling failures are retained rather than overwritten.

Protocol basis: RFC 9293 section 3.6.1 describes half-duplex close and reset on discarded unread data (https://www.rfc-editor.org/rfc/rfc9293.html#section-3.6.1); Rust TcpStream shutdown documents half-close behavior (https://doc.rust-lang.org/std/net/struct.TcpStream.html#method.shutdown). These explain the failure mechanism; the concrete reproduction supplies the implementation evidence.

Publication uses the already verified ProfHepta GitHub connector after the existing HeptaRuntime publication-channel timeout. This draft does not merge, approve, deploy or change branch protection.

## Archive retrieval completion

The originally acknowledged packaging terminal dpty-f860c591a10b0834a680b67c4c80fc379c2bc9d49ef364b0d336513b514b4d08 was later read successfully with exit 0 and output_complete=true. Earlier SSH read failures were retained; the packaging operation was not replayed. The 22,788-byte archive contains 38 members (37 listed raw/source/runner/review/CI entries plus its embedded FILES.json). Archive SHA256: b65b844fb7862c8ab921c047735aa1173cf61c3313fb1d239292e0126dd5ae11. Root independently verified the retrieved archive bytes and Git blob, retrieved FILES.json, and reconstructed RESULTS.json byte-for-byte from the already-read original receipts; its SHA256 matches the packaging receipt exactly. This evidence-only continuation changes none of the three source files and does not rerun tests.
