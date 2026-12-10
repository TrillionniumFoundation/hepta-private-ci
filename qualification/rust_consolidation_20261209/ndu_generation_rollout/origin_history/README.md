# Original NDU rollout history retention

The exact original introduction is `67717aaa30e93b17896b74cf67b0d426f5037ce1`, with sole parent and merge base `f8c9419df6ddeb36ff8b522a50219981fb8d9345`. Relative to the qualified `a9be289de51c3ff80888fa559f1b9407b6f32526` candidate, this is the only newly reachable commit. Its entire change is five NDU files, 680 additions, no deletions, and no HIA path. The full ca77 rollup is not merged by this evidence.

Default `git merge-tree --write-tree --messages a9be289de51c3ff80888fa559f1b9407b6f32526 67717aaa30e93b17896b74cf67b0d426f5037ce1` actually ran locally with Git 2.56.1: exit 1, raw tree `d4a056e1adae249c04ff5a8346e1a581a7a468e9`. The only conflict and whole-tree difference is `codex-rs/hepta-ndu/src/lib.rs`. Both exact remote commit objects and their full trees were reconstructed and SHA1 matched; existing ancestors were read through read-only alternates. The audit used no network fallback and changed no ref.

Four added source/doc blobs exactly match the original introduction. Applying the original module declaration and five exports to the original library preimage reproduces the original library blob; applying the identical six-line operation to the current preimage reproduces the tested library blob. Keeping that current library therefore preserves the complete original change together with newer library APIs. The resolved whole tree equals `7901e3c0f87c887bcd15d61d46345352a1fb2341`. Two-parent merge object `f4868660b4978a36fd6606074749ff69dc66d8b9` records this specific supported resolution.

The source remains the exact code qualified in `78f8c7e74c6b86c728c94bc7bb9516d30d76f7a1`: 159 project tests and 19 real CLI cases passed. Those full logs and stdin/stdout cases remain in the parent evidence package. This follow-up ran source/history verification only; it does not claim another native test campaign.

The earlier desktop audit launch had an indeterminate transport outcome. Its original identity was not replayed; the retirement response also remained indeterminate. Complete receipts are retained in REMOTE_ATTEMPT_STATUS.json, with no success or non-execution claim for that attempt.

Run the bounded, read-only source/history verifier with a repository containing the stated objects:

```sh
python3 verify_origin_retention.py --repo /path/to/repository
```

The verifier checks package hashes, the unique base, the one newly reachable original commit, all five path/blob identities, the commuting library operation, complete source diff, merge parents, and resolved tree. It never updates refs or fetches missing objects. This records source retention; it does not authorize branch deletion.
