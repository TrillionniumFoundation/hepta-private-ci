# Native Linux CI observation for #7423

These records qualify the original candidate below, not a later base-sync commit.

- PR head: `ed6f53512b8b6bb27c9b26723771c18f64c0bb28`.
- Candidate tree: `f7b1bd7d3491869ca9d3c58ec755dfc0a811c3b5`.
- Parent/base: `a4f7ad5974ec15713dc0c0492dd11009de2cd90b`.
- Both jobs checked out GitHub merge `547360f7b6ca9403a36aaa875187c5dbc94c7dfe`.
- Git commit API verified that merge tree equals the candidate tree above.
- Blocking workflow run: `46285063585`; no manual rerun was requested.

| Original job | Final status | Infer fixture evidence |
|---|---|---|
| Linux musl, `141415807723` | SUCCESS | `final_use_process-test` noncached PASS in 0.3s; unit tests PASS in 0.4s |
| Linux GNU, `141415807803` | SUCCESS | Those infer targets were cached PASS, not another independent execution |

The new Linux integration target contains the original connected-peer pre/post-exchange case. The original assertions and deadlines are unchanged.

The later uncached native core/app-server stage retained failures recovered by the existing automatic Bazel retries:

- musl: guardian exact-trigger assertion, stdio large-image event timeout, and zsh decline status assertion; final summaries mark core/app-server FLAKY.
- GNU: guardian exact-trigger assertion and queue-busy queue-empty assertion; final summaries mark core/app-server FLAKY.

These are recorded as flaky attempts, not erased or attributed to missing runtime binaries. Full original job logs, including these failures and final statuses, are attached as gzip files.

This evidence does not claim that every platform/check was complete, nor that a later merged source tree has passed. A base-sync head needs its own exact-head CI results.
