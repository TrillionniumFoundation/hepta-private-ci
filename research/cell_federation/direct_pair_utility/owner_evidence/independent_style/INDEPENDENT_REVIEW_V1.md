# Independent runtime review of DirectPair owner post-test style changes

## Decision and exact scope

No blocking behavioral change was found in the complete post-test style diff supplied for independent review. I read all four parts in full, including hunks crossing part boundaries, then independently reconstructed every phase from its retained before/after source files. This review did not run a formatter, compiler, Rust test, provider, model or numerical control, and it did not modify the implementation.

The reviewed index is 54,832 bytes, SHA256 `5ef726aa0b58e0da9cc5c5b0cd02c06632934195fef72d37cd498cab8510b91a`. The complete concatenated diff is 110,713 bytes, SHA256 `5042a4ee9e883bdcfa03da75c4fe7f2f61f3162f785f03f71c601da4c523b272`. Its four exact parts have lengths 32,750, 32,734, 32,756 and 12,473 bytes. The retained parts reconstruct the original full patch without added or missing bytes.

The source base is `56ccc49c1ac10cff0a28dc45923754bc88f9ac84`. The supplied index has `tested_source_commit: null`; this review retains that fact and binds the tested overlay by its actual source bytes, not by inventing a tested commit identity.

| Phase | Original patch bytes | Changed paths | Added/removed text lines |
| --- | ---: | ---: | ---: |
| Clippy | 801 | 1 | 4 |
| Rustfmt | 109,332 | 18 | 1,719 |
| Buildifier | 580 | 1 | 2 |

Twenty of the 31 overlay paths change during these phases. Eleven retain identical bytes at all four stages. All 124 indexed stage images were read and matched their recorded sizes and SHA256 values. All 31 current worktree files also matched the final retained images at this readback.

## 1. Clippy: the two exact replacements preserve existing behavior

The only Clippy change is in `codex-rs/hepta-agentd/src/compaction_checkpoint_host.rs`. Two instances of

`.unwrap_or_else(|error| error.into_inner())`

become

`.unwrap_or_else(std::sync::PoisonError::into_inner)`.

The old closure captured nothing and invoked the same associated method on the same error argument. The replacement preserves the result and existing timing-lock poison recovery behavior. An exact full-file replacement check confirms there is no third change in that stage.

This is the compaction timing state. It is not a relaxation of the DirectPair learning-writer check: the DirectPair owner still returns its explicit busy/poisoned refusal and does not extract a poisoned learning writer.

## 2. Rustfmt: formatting and ordinary item organization

The 18 Rust paths contain line wrapping, indentation, spacing, trailing commas, split/grouped imports, ordinary module declaration and public re-export ordering, and formatter-equivalent expression block layout. They are not all literal whitespace-only edits. In particular, a closure returning a struct literal can lose an otherwise empty outer block, a multiline expression closure can gain a block, and a single-expression match arm can gain braces. The value, branch and evaluation order in the reviewed hunks remain the same.

Moved module declarations retain their `#[path]` attributes and the same names/visibility. The displayed changes introduce no `#[macro_use]` ordering change. Public re-exports retain the same symbols. The `OpenDirectPair` enum variant retains the same field and type.

Production paths were checked for the boundaries relevant to this feature:

- `intuition_policy_direct_pair.rs` retains the actual selected-owner lookup, identity and learning-sink checks, `try_lock` refusals, explicit guard release during construction, and the synchronous borrowed current trust. Its two admission/current-policy checks still surround the callback while the same writer guard is held. No asynchronous await is inserted inside that guard.
- `shared_terminal_direct_pair_runtime.rs` preserves the 1-through-255 task bound, duplicate task/policy rejection, current-trust checks, actual Memory read awaits and final owner-backed host construction. No new source grant is added.
- `direct_pair_memory_host.rs` preserves the root digest check, exact task/source/input binding, Replay-use revalidation, original content bytes, separate observation/evidence times, generator/evaluator/observer checks, comparison originals and final revalidation order. Point checks remain point checks; the formatting does not create a cross-await lease.
- `direct_pair_clock.rs` still derives Unix seconds by division by 1,000 while retaining the original millisecond evidence time. The old Unix-seconds compatibility entry remains unchanged in meaning.
- `direct_pair_verify.rs` still supplies the same explicit compatibility time to the same verifier.

All reviewed test changes retain their actual inputs, enum values, budgets, signature payloads, refusal assertions, clock arithmetic and operation order. The fixed expiry/wait values remain 200/225 milliseconds. The source-revocation, foreign consumer/workspace, generation change, runtime end, selected-writer identity, busy/poisoned writer and absent-selection cases are not weakened.

The owner-control artifacts still say they were not executed. Pending outcomes and costs remain pending; `MissingQualityAndCost`, `DENY_ALL`, zero learning records and false production reward/complete lifecycle utility assertions are preserved. The O12 probe still records no additional provider or observer action. A formatter pass cannot turn those controls into an independent useful-work evaluation.

## 3. Buildifier: one exact attribute move

Only `codex-rs/hepta-intelligence-eval/BUILD.bazel` changes in the Buildifier stage. `crate_name` moves below the comment and `crate_features` attribute. Its string value, the feature list, dependency label, glob input and surrounding attributes are unchanged. The comment stays with the feature it describes.

An exact full-file substitution check confirms this is the entire BUILD delta. `codex-rs/hepta-agentd/BUILD.bazel` is unchanged. The Cargo lock and manifest paths included in the overlay do not change during any of these style phases.

## 4. Original formatting failure remains a failure

The original normal `just fmt --base ...` receipt has `accepted: false` and exit code 1. Its original stderr reports that DotSlash could not execute the legacy cached buildifier because the file did not exist. That original receipt is not rewritten as a successful full formatter invocation.

The later supplied Buildifier-only completion receipt has exit code 0 and `accepted: true`, using its recorded owned cache. Its scope is the two originally selected BUILD files. The separate `git diff --check` receipt also has exit code 0. Both retain `original_fmt_accepted: false`, no replay of the full formatter, no Rust formatter replay and no new build/test/model/provider calls.

This independent review read and byte-bound these phase receipts; it did not repeat their commands. It also does not reclassify historical skipped tests as passed or claim that the post-style source was tested again.

## 5. Independent binding result and limits

The metadata-only readback reconstructed the 801-, 109,332- and 580-byte phase patches exactly from their 31-path stage mapping, including every recorded changed-line count. Their concatenation exactly equals the complete 110,713-byte patch. No implementation or retained original was changed.

The full binding is `READBACK.json`, 93,958 bytes, SHA256 `802ae7c9d29999ff483d7a7f14e63a81d02bfc22340aa98cd79ad4a52ce1acc1`, in this review directory. The original index, four parts, phase patches and phase receipts are copied into this directory for independent readback. The checker source is retained as `readback.py`.

This is acceptance of the reviewed style delta as behavior-preserving within its shown scope, plus exact source/original identity verification. It is not a new validation of the entire feature, an independent model experiment, production activation, a source-use grant or measured positive net utility.
