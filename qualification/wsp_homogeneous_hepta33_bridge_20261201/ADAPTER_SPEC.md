# Minimal adapter implementation — source DRAFT

Both sources are authored, not executed, imported, compiled or tested. There is no entry point, workflow, private request or execution authorization. Original Hepta sources and experiments are unchanged.

## Implemented surface

- source/law_capsule.py: pure stdlib function make_capsule(model_gzip, public_json, state_json, expected, work). Authenticates three complete byte objects against caller-provided frozen whole pins. It bounds decompression and JSON input sizes, rejects duplicate JSON keys, admits the renewal 85/48/4 interface and selects only the own-law fields. It does not import old planning/run_head_edit, open any files, access a network, read packets, compute a filter, run a model or evaluate a policy.
- source/law_adapter.rs: std-only decode_capsule(bytes, expected_source_pins), a separate Chart33::from_words(mass,b), and LawCapsule33::continuation_plan(action). It reads only a bounded binary word capsule, checks finite/nonnegative and structural fields, derives the original legal mask and the branch/controller/cost recipes. It performs no floating-point operations, Bellman recursion, coefficient multiplication or action-value comparison.

The two byte buffers for public/state may be separately retained originals or authenticated projections of an old container. A projection requires an explicit parent-container whole/member identity and deterministic extraction receipt. Merely supplying a caller-created JSON with the correct fields is not original-source authority.

## Trust and process statements

The Python extractor reads the complete original model bytes to authenticate them and parses its JSON. It therefore does NOT claim that unused network/core fields were never present in that process. It selects no H, teacher Q, truth law or labels for its output. It loads no external truth asset or legacy executable bootstrap. This is a precise, narrower statement than process-level information isolation.

The expected input pins and Python source identity must be fixed by a trusted outer protocol. The Rust decoder compares embedded pins with that trusted tuple but does not independently hash original files it never received. Both layers explicitly return no execution, source-admission or quality authority. They are research interface code, not an opaque authenticated Runtime/MCP capability.

## Capsule wire format

All integers are little-endian; all scalar numbers are raw binary64 u64 words. No floating JSON serialization is used on the Python→Rust boundary.

| Section | Width |
|---|---:|
| Literal H33CAP1 followed by LF | 8 |
| Model/public/state SHA256 byte arrays | 96 |
| 33 coordinate words + 4 confusion words | 296 |
| Six slot records | 6×8738 |
| prior/latency/repair/failure words | 32 |
| tick/budget/broken/pending/source/due/last-symbol fields | 7 |
| last-reliability/elapsed/charges words | 24 |
| terminal/submitted/history-count fields | 3 |
| History records (source tick, observation tick, symbol, reliability word) | 11×h |

A slot consists of duration(8), drive(1 signed), reliability(8), read-price(8), delay(1), and the selected row-major 33×33 transition words(8712). Total length is 52,894+11h, with 0≤h≤3, hence at most 52,927 bytes. Rust additionally caps the whole capsule at 54,000 and rejects trailing bytes.

The six actual schedule slots each carry their selected table; repeated tables are not merged in this initial format. Exactly 6534 table words are selected. The exporter preserves complete expected input hashes, so omitted public ID/packet text remains tied to the original bytes but is not given to the native policy interface.

## Controller and fee semantics

The legal mask is the original STOP/WAIT/READ/REPAIR/SUBMIT_0/SUBMIT_1 order. READ creates source=t and due=t+delay[t]; a completion occurs only when due=t+1. Completion reliability comes from slot due-1. REPAIR clears broken only; no physical state reset exists.

continuation_plan yields all three due outcomes even when f or a success probability may later prove zero. It does not prune from approximate mass. Each plan names the transition slot, completion, budget, pending/broken changes, new tick, last observation update and append record.

ChargeRecipe explicitly retains the old charges and elapsed words and the original scalar operands. The required source-F64 schedule is:

1. temp=old_charges for WAIT, or RN(old_charges+read_or_repair_fee) for those actions; even a zero fee keeps the declared action's addition.
2. latency=RN(latency_price×duration).
3. after_charges=RN(temp+latency).
4. edge_fee=RN(after_charges−old_charges).
5. after_elapsed=RN(old_elapsed+duration).

These are recipes only: the adapter does not execute them or silently replace them by a simplified exact sum. A future exact-law implementation must say whether its cost coefficients use source-F64 fee words or a new exact fee interpretation.

## Independent chart and branch maps

Chart33 receives m and b separately, admits m≥0 and b>0, and never computes sum(m), divides, or replaces b. It does not authenticate m as a retained original mass. That input provenance is a separate gate.

The enum distinguishes AdvancePreserveB, FailureScaleBoth, and SuccessSumMappedMass(y), matching the exact maps in INTERFACE_AUDIT. Coefficient materialization and emissions are intentionally absent: their signed exact arithmetic and source-F64 derivation profile remain separate open gates. The terminal g-vector construction is also not implemented by this adapter.

## Unclosed requirements

- Exact path reachability of the supplied controller. Structural consistency alone is insufficient.
- Full old Owner validation (packet filenames/digests/content). It is outside this no-packet adapter.
- Row-sum tolerance or exact row stochasticity. Neither is certified. No row normalization is performed.
- Python decimal→binary64 parser profile and original data parity.
- New signed exact arithmetic for all selected binary64 words.
- Actual 33-mass filtering / terminal coefficients / native evaluation.
- Bounded full compilation, native word/error qualification, all legal Q* and NDU.
- Private input pins, projected-state provenance, ordinary owner and final budget.

No missing gate is repaired by rereading old H, rerunning old model outputs, or marking old FAILED/UNKNOWN results successful.

## Minimal next source review

Review the wire encoder/decoder correspondence and branch recipes. Only after source review, explicit pins and a new finite work budget may a distinct interface qualification be proposed. The old 2 exact controls and 3 float controls are not rerun. The proposed actual-tail study remains separate and not authorized.

## Subsequent exact-algebra source stage

The unchanged decoder/controller layer now has a separate signed-wide implementation, map materializer, terminal-at-current/at-successor functions and branch-weighted pullback in source/wide_dyadic.rs and source/exact_maps.rs. WIDE_CAPACITY_PROOF.md states the expression grammar and its 65172-bit bound; PUBLIC_CONTROL_PLAN.DRAFT.json fixes two new public controls. These sources have not been compiled or executed. The complete optimal-policy compiler and original-source F64 fee/emission/filter equivalence remain open. ExactFeeRecipe intentionally reports no F64 equivalence. The public synthetic capsule bypasses Python extraction and cannot qualify original input provenance.
