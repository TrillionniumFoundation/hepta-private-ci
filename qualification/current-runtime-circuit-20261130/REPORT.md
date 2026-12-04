# Current Circuit runtime component port

## Scope

This is a mechanical component port onto a0b3b0999c669b7dbd745cba918e9e6765431b23 (#7526). It does not merge the divergent historical branch. Thirty-six retained Python files and two missing original relative-import modules are byte-identical to source commit 7c85a33292d97e74d63d0490f4a32bc4641e1263. The scope README is new; the historical README is retained separately. Twelve original fixture materials retain their exact source identities.

## Actual qualification

- First execution: the original nine unittest modules ran 48 tests; 10 passed and 38 errored because the original model archive and pinned task catalog/source files were absent. The original complete failure log is retained.
- Second setup: strict Base64 decoding rejected GitHub's line-wrapped archive response before any fixture was written and before tests started. Its original terminal bytes and runner are retained. This was not a test execution.
- Third execution: only the archive transport's CR/LF wrapping was normalized; decoded length, SHA256 and Git blob identity were checked before creating all 12 original fixtures. The same nine modules then passed all 48 tests in 43.625 seconds (45.211470 seconds including the wrapper), with exit 0, no timeout and unchanged source/fixture bytes.
- Static AST inspection closed 130 literal relative-import edges. It does not assert arbitrary dynamic-import closure.
- Execution used the existing local Python environment in offline mode, two CPU affinity entries, a 200% CPU/8 GiB scope, and the original 600-second bound. Package-version metadata is retained; this port does not qualify the complete transitive native runtime or storage durability.

The archive preserves both failures, complete successful test output, original runners, receipts, source and fixture bytes. Source tests exercise model loading, cold independent consumers, runtime binding refusal, online router moments, data split separation and denial of teacher replay as student execution.

## Meaning and remaining work

This is an executable engineering component, not a model-quality qualification. The earlier tiny model had 1,224 parameters; only 18 router coefficients changed in that separate experiment, and its two development inputs produced one success and one failure. Those historical results are not rerun or promoted here.

Live native Agent/Neuron capture, independent future evaluation, cross-owner current authorization and real use, causal circuit ablations, non-IID scale gains, matched-quality end-to-end BP comparisons, durable distributed recovery, useful-work settlement and teacher-off foundation-model capability remain separate open work. No production activation, permission, reward, payment or generalization claim is created by this port.
