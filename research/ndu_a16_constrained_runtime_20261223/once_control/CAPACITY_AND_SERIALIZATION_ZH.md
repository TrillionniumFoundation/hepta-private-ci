# Prospective once-control: serialization, retention and resource scope

This document describes a source-only controller candidate for the already frozen constrained LP runtime b987f3119531de3bd367c521a052a15241ef7a47f3a80f96c777aecf843b2ba5. Its first published source commit is 40176c4a265a48374c1c59acd15684d1ace57e34. No candidate import, qualifier, LP solve, actual graph, model, bank, training, media codec or random experiment was executed to create this controller.

The operator must supply an actual previously published commit through --preexecution-commit. Root may use a later commit that also contains this controller. The value is recorded in both the original request and child evidence. Source words are verified by their frozen SHA256 manifests; the controller does not obtain a publication identity by guessing or by rewriting an old receipt.

## 1. One process, two distinct clocks

The native request is one /usr/bin/python3 -I -B process with timeout 120 seconds, MemoryMax 1,073,741,824 bytes and CPUQuota 100 percent. It launches exactly one synthetic qualification child. Its initial wait has a 90-second budget starting immediately before Popen. At most one SIGKILL and one cleanup wait share one further 10-second deadline. Group probes after that wait use the same deadline; there is no second wait, second launch or automatic retry.

Leader termination alone is insufficient. The controller probes the original process group and requires both a real leader exit code and an absent group before source postchecks or complete archival. A live or unobservable group produces HOLD and preserves the raw directory. A failed Popen without a recoverable process handle is conservatively held if process absence cannot be established.

The native clock also includes initial source admission, copying, postchecks, archive compression, fsync and readback. These activities are not included in the child's 90 seconds. This protocol does not prove that an arbitrary 64 MiB failure prefix can be archived during the remaining native time. If the native cap interrupts finalization, the same job and all available raw prefixes are retained as incomplete evidence. No timeout is converted to a successful qualification, and no new-key retry is implied.

## 2. Full source closure before and after

The fixed research workspace has exactly 114 ordinary single-link files and 978,865 bytes:

- Original bb557 a16 closure: 81 physical source files.
- New b987 runtime: its 12 listed files and source manifest.
- Explicit unchanged generic535294 and typed-port da008 dependencies: 23 logical bindings, including three physical files already present in the a16 closure.

Thus 81 + 13 + 23 - 3 = 114. The child's admitted source context intentionally has 117 logical records. The three shared words are the original finite-solver SOURCE_MANIFEST.json, solver.py and solver_types.py. They are aliases of the same physical source, not new definitions or duplicated type universes.

The outer reads the complete original workspace, saves its observations, copies every word to a new private research layout, and preserves the plan and standalone bootstrap. Before importing the qualifier, the isolated child checks all 114 words and the exact namespace against that plan. The pinned qualifier then performs its original source admission and unique-module activation. The outer does not import the mathematical candidate.

Original and staged physical words, descriptor observations, and complete namespaces are checked again after process-group absence. All seven controller words are similarly copied and compared before and after. Changed readable words and complete error traces are retained. A partial source postcheck cannot establish success.

## 3. Static serialization audit

The scientific serializer is the unchanged a16_model_types.py, 12,140 bytes, SHA256 1c108a12b9cf032a947b88b740d838a58cdd0f4f821bcd0ec5353699d2429927. Its encode function explicitly handles:

| Saved value | Exact representation |
|---|---|
| Fraction | Two decimal strings, numerator then denominator |
| bytes | exact_bytes_hex object |
| dataclass instance | Every declared field recursively encoded |
| tuple or list | Complete recursive JSON array |
| dictionary with string keys | Complete recursive JSON object |
| None, exact str, bool or int | Direct JSON scalar |

All other objects, including floating-point values, are rejected. canonical applies encode first, then sorted compact ASCII JSON with allow_nan=False and a final LF. In particular it does not call ordinary json.dumps directly on a Fraction or dataclass.

The source-level call chain is lp_runtime capture -> lp_cases callback -> lp_evidence.Output.json -> this admitted canonical function. Saved Limits contains integer fields. Saved Problem contains rational matrix, right-hand-side and objective tuples. Reduction contains those Problems, exact rational lifting rows and finite integer/string metadata. ProposalFiniteModel, Constraints and ContinuousPublicPolicy contain only the recursively supported dataclasses, strings, bytes, fractions, tuples, integers and None. Solver result dictionaries preserve rational primal/dual/Farkas values, complete tableaux, row transforms, pivot traces and removed-row dependencies. Flow and metric records use the same supported domain.

Functions, module instances, loader contexts and exception objects are not sent to this serializer. Exceptions are saved as complete original traceback strings. Timings and source observations use integer nanoseconds and integer stat fields.

The outer ordinary JSON serializer is used only for its own plain control metadata and source identities. It never reserializes scientific LP objects. It preserves every original scientific document as bytes and checks its exact identity and JSON structure. Its metadata parser rejects floats and nonfinite constants; Fraction encodings remain arrays of decimal strings.

This is a static compatibility audit, not a numerical or serialization execution result. The first future qualifier still has to exercise the actual production capture path. An unexpected unsupported object remains a recorded failure; this document does not waive that gate or retrofit the earlier a16 Fraction-serialization failure.

## 4. Complete prospective success namespace

The child success set is exactly 230 files, derived from the fixed source and case code:

| Category | Files |
|---|---:|
| All logical source_before words | 117 |
| Before/after source identities and request | 3 |
| Case 0 | 3 |
| Case 1 | 16 |
| Case 2 | 11 |
| Case 3 | 12 |
| Case 4 | 15 |
| Case 5 | 11 |
| Case 6 | 13 |
| Case 7 | 11 |
| Case 8 | 13 |
| Case 9 | 2 |
| Content, whole-prefix manifest and terminal | 3 |
| Total | 230 |

The 107 case files include all ten COMPLETE records, all eighteen rejected-input/trace pairs, all five model solve requests, both endpoint solver originals for each solve, complete reductions and lifts, every produced continuous policy, the existing floor-DP crosschecks and hand expectations. Resource-limited endpoints retain their original execution tableau and remain explicit nonproofs.

The outer requires all ten case names in the original fixed order, exact namespace equality, every saved source word, each case completion, all eighteen nonempty rejection traces, complete endpoint execution fields, and statuses fixed by the prospective cases. These checks verify original-word completeness and execution bookkeeping. They do not independently recompute the optimizer, probability flow, numerical witnesses, or mathematical truth of producer assertions.

## 5. Bounded retention without silent truncation

The scientific Output budget remains 64 MiB, 512 files and 8 MiB per ordinary record, with its existing finalization reserve. The outer complete-prefix budget is 128 MiB and 768 files. Its expected successful prefix includes all 230 child files, all 114 staged sources, all seven controller sources, complete original stdout/stderr and the additional source/launch/process/finalization records.

These limits are rejection limits, not a claim that all possible exceptions have a bounded traceback below the reserve. No source word, tableau, partially written file, log or failed case is deleted or truncated to make an archive fit. An oversized or unreadable prefix is retained and cannot pass the full-archive gate. The original native runtime keeps its own complete stdout, stderr and process status separately.

After quiescence, the controller inventories every regular file, creates a whole-prefix manifest, writes one ZIP_DEFLATED level9 archive, closes and explicitly fsyncs its file descriptor, checks ZIP CRC and every decompressed member SHA, rereads every raw original, and re-enumerates the entire final namespace. Only then may it write CONTROL_TERMINAL.json with finalization_complete=true.

The terminal itself and any later FINALIZATION_FAILURE.private.json are outside the earlier ZIP. A failure writing or reading back a terminal leads to a nonzero exit and, when storage permits, an explicit false override; stale passing bytes alone are never sufficient. Acceptance therefore requires the actual native outer exit0, the complete original native logs, the exact terminal identity, absence of a failure override, and the intact full archive. The same requirements hold if all mathematical cases had already passed.

## 6. Scope preserved

Only synthetic models constructed by the frozen fixture are admitted. The controller has no bank, model checkpoint, original science ZIP or actual posterior argument. It does not change the mathematical candidate, numerical tolerances, policy class, action floors, interval coefficients, constraints, solver limits or qualification case order.

Continuous feasible policies are not automatically count16 policies or realizable shared-neural policies. The resource_limit case is a successful check of honest failure reporting, not an LP optimum. Completion of this prospective qualification would establish the stated finite functional scope only; it would not solve any actual five-checkpoint portfolio or rerun the existing training.
