# V2 incremental repair and static interface review

## Precise correction

Frozen V1 remains unchanged. The only runtime-source change is in
source/bounded_bvls_entry.py:

- V1 incorrectly required the whole validation role to contain exactly 192 rows.
- V2 requires its length to match the original curator result's role_counts.V1
  and to be at least 16, then keeps the original validation[:16] selection.

192 is CuratorInputs.rows' upper bound for validation roles. It is not an
exact data cardinality. The same original adapter already checks newline
completion, unique IDs, source/archive/normalizer identities, feature schema,
and equality to the actual role_counts entry.

Root directly read the original CURATOR_RESULT.json metadata and confirmed
T1=256 and V1=135. The earlier subject/class counts also sum to 135. V2 does
not hardcode 135: the original pinned metadata and complete JSONL remain the
authority. No evaluator labels or E payload were opened for this review.

The original curator result is the retained 24212-byte artifact with SHA256
382d72519a2be93a74e57ab18a44b127c25c80fc615b72c9ce3c5c9543e0ce8b.

## Frozen increment

Base V1 overlay manifest:
952a6137811abfb14c35b40190211d83aed7bfd3499e49d5c1dae53a846a1aba

V2 entry:
13279 bytes, SHA256
de497be739dc21bd558d536ffb0d65058067f895ec0f36012ddb7b8c9c3c687c

Increment manifest:
7807b459b40358041f87e72cfdacb01af5b5bea2f810af96bfac594b8ef0a526

Apply this entry over the V1 four-file runtime overlay. Keep the other three
overlay files unchanged. Regenerate the actual complete 90-member runtime
manifest and bind the new config/GO to its actual SHA. The V1 runtime-source
descriptor and any control bound to it cannot be used for V2.

## Remaining interface review

| Boundary | Static finding |
|---|---|
| Original source manifest path | Both the gate and source loader consume the actual config FilePin. No source/ prefix is appended to its host path. |
| Source closure | Actual base manifest has 88 members. The gate admits exactly two additions, the two reviewed replacements and otherwise identical bytes/SHA. |
| Validation role | V2 consumes the complete actual 135-row role through the original adapter, then selects its first 16 rows in original order. |
| Parent call size | invocations.assemble permits owned_chunk sizes 1..64. The fixed 16-window ordinary parent satisfies that contract. |
| Parent authority | The new parent is returned by actual UnitSession.a2 and then revalidated by parent_from_original; no mocked or historical replacement parent is used. |
| Training role | training_binding.from_curator and TrainingRole.recheck require all 256 original T1 rows, exact order, source-line hashes and original labels. |
| Phase identity | UnitSession.host prepends a4.a3.s0.; its resulting a4.a3.s0.bounded_bvls.g1.fit exactly matches the narrow gate's FIT_PHASE. |
| Native roster | The loop ordinal, Phase.native attempt index, context ordinal and directory suffix all run 0..255 in the same order. |
| Field repair | The frozen producer and corrected consumer both use training_Reader_calls_for_this_row with strict indexing and zero checking. |
| Native retention | The real unchanged ABI, f0 call, guard buffers, process exit and return checks remain. The native child only changes its gate import. |
| BVLS input | box_fit rechecks all 256 actual returned rows and computes the original exact features from their real retained weights. It keeps the fixed 281-by-25 solve. |
| Candidate provenance | write_step_head and finish_candidate consume the original solver result and full source binding; q/k remain fixed and the full method/origin chain is retained. |
| Deadline | Entry admission time is charged from the prospective origin. UnitSession and every child share origin+1200s, with no reset. |
| Final cost | Original phase ledgers are retained; outer durable exit remains mandatory. The last sampled wall interval does not pretend to include the final result write/exit. |
| Failure | Unknown or missing settlement is not normalized to zero, and existing output roots forbid resume/overwrite. |

No additional definite runtime-interface error was identified in this static
review. This is not an executed integration qualification.

## Actual qualification-closure boundary

Root reported its actual host preflight: all 88 source members plus pinned
binary, qualification/capacity, encodings, libraries, Python and dependency
manifests, 107 items total, matched their recorded bytes/SHA. The current
runtime contract still uses runner SHA 65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1.
This report is a root observation, not a new independent execution by this
child agent.

The unchanged storage_contract.qualified_a2 directly reads the locally pinned
A2 qualification, local original-parent qualification and capacity-admission
receipt. capacity_admission._originals validates the thirteen complete
embedded raw_utf8 originals against their original path/bytes/SHA and the
all_checked_original_pins set. It does not open the thirteen remote Pocket
provenance paths. This is the existing portable contract, not reconstructed
authority. Do not invent a requirement to restore unused remote paths.

The current actual binary/source, profile/encodings, dependency activation,
runtime-owner identities and new actual parent/native records still undergo
their original corresponding checks. Metadata presence/hash checks do not
replace those dynamic checks.

Use the actual complete B2 V4 source tree. The local reference_sources folder
is a partial review collection; some coordinator-base files differ from their
actual B2 versions, notably runtime_measure and reference_loader. It is not
a runnable substitute for the admitted 88-member base.

## Verification scope

Only byte identity, source diff, reading and AST syntax were performed.
No subject module was imported, no functional/scientific test ran, and no
Reader, native, solver, cloud, Cargo or E payload work was performed.
The historical partial native evidence remains incomplete and unmodified.
