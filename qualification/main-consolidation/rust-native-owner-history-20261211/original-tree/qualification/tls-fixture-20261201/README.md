# Prepare proxy certificates before starting the origin accept deadline

The real macOS ARM Bazel execution [run 46528128980, job 142275791583](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46528128980/job/142275791583) failed the TLS-intercepting proxy case. Its origin reported that its five-second accept window expired; the proxy later received connection refused when forwarding the successfully decrypted request, and the probe received UnexpectedEof.

The fixture started the plain origin first. Its accept timer was already running while the next helper generated two ECDSA keys and the CA/server certificates, configured rustls and started the proxy. The two helpers are independent: the proxy learns the origin address from the later real CONNECT request. This change constructs the proxy before starting the origin, so certificate preparation cannot consume the origin's accept window.

The production HTTP client, every existing test, all certificate checks and request/forwarding assertions remain the same. All five-second deadlines remain the same. No new test replaces the original real subprocess/TLS test. The cause is a source-supported explanation of the observed ordering failure, not a claim that every unrelated ARM failure is repaired.

The dedicated workflow executes the complete original HTTP-client package, with zero retries, on the repository's existing Linux and macOS ARM runner platforms. It pins the exact source and records raw logs, test counts, platform, costs and actual post-tool output. Scoped fix and explicit-base formatting follow the tests; no manual tests follow these tools. Initial validation is pending. Normal platform Bazel checks remain separate and must also be assessed.
