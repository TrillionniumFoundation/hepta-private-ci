# Direct preapproved local research delivery

A real `hepta-neuron-envelope-service` process created its own private Unix listener, and an ordinary `hepta-infer-worker` process received the host-selected reconstruction publication through its explicit `local-research-neuron` profile. Each endpoint reported the actual other executable and PID. After the listener became ready, the qualification replaced the original publication pathname. The data read from the worker's new 0600 handoff still matched all 6,376 original bytes.

The original controlled owner separately consumed those received bytes. The five-component input was `[Q, -Q, Q/2, 2Q, -Q]` and its verified reconstruction was `[Q/2, Q/2, Q/2, 0, -Q/4]`, with `Q = 2^24`. Its nonce count reached one and the worker WAL reached sequence two. The test dropped both original authority and frontier handles, reopened the claims directory and independent external file frontier, reopened the worker WAL, reparsed the handoff, and observed a replay refusal with zero further numerical forwards. Recovery used new file handles in the same test process.

## Measurements

| Quantity | Result |
| --- | ---: |
| Service PID as reported by the worker | 1,683,242 |
| Worker PID as reported by the service | 1,683,245 |
| Service executable | 63,357,920 bytes |
| Worker executable | 95,155,048 bytes |
| Four process-identity scans during exchange | 317,025,936 bytes |
| Fixture setup, including one extra hash of each executable | 4.281442 s |
| Service/worker launch, direct exchange, handoff and process exit | 7.518168 s |
| Original controlled dispatch, including worker/model setup and verification | 7.315714 s |
| Cold authority/frontier/WAL reopen and replay check | 0.050849 s |
| Entire positive case including remaining checks | 19.170438 s |
| Nextest execution of eleven cases | 48.375 s |
| Original repository test command including compilation | 956.992050 s |

This is a single positive case in an unoptimized build with the repository's original limits. The full controlled dispatch timer includes durable owner work and checks. The kernel's isolated execution time, resident-memory peak and production throughput were outside that measurement.

The retained scope was four new cases and seven original regression cases, zero retries, across three test binaries. All eleven passed and 161 cases were outside the selected filter. The new cases cover the positive exchange and cold refusal, an independently frozen plan with a different deadline, preservation of an occupied socket name and cleanup on accept timeout, and the ordinary worker's explicit profile/argument boundary. The original Bazel lock command completed without changing the lock, and a locked Bazel query resolved the new product target. The behavior was exercised through the Cargo/Nextest gate.

The two executable programs are bounded research delivery endpoints. The test generated synthetic, separately pinned issuer, approver and revocation-distributor records. The service uses an already selected publication and cannot sign or update a grant. The delivery endpoints check source bytes, complete plan binding and connected process identity. The original controlled authority separately verifies the three signed records and their current eligibility when the numerical worker claims the grant. The numerical consumer in this experiment is the original controlled owner invoked by the qualification after the ordinary worker has durably received the file. Automatic Agentd startup, C2 registered-owner integration, production signer deployment, and live revocation distribution remain separate work. Source and measurement details are in SCOPE.md, VALIDATION.json and ORIGINALS_MANIFEST.json. The immutable parent is #8247, commit `6f7ed048a5dbbcb8b5f83bc76880fef965892572`.
