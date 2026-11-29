# Six original CI formatting inputs

This independent draft applies the original pinned formatters to the six files
reported by full CI run 46206304228, job 141169797671, at original prospective
merge 080106fb4a24e83ecaa1f7d221a3e69425f6185d. All six input blobs match exact
head e38ad835e161b5d1c93a2e17e969277c8c8ad5fb; that head remains the parent of this change.

## Change and verification

Five Python files are formatted with Ruff 0.15.13 from the unchanged
scripts/uv.lock. The rmcp-client BUILD.bazel is formatted with the unchanged
DotSlash Buildifier v8.5.1 pin. Every complete Python AST is identical before
and after formatting. Every BUILD call, positional argument and literal keyword
value is identical; only keyword order changes. A separate review independently
checked these facts and all six resulting blob and SHA256 identities.

The original AGENTS.md, justfile, scripts/format.py, scripts/just-shell.py,
scripts/pyproject.toml, scripts/uv.lock and tools/buildifier are unchanged.
The final original `just fmt`, invoked from codex-rs in the explicitly finite
source projection, exited zero. No tests were created or run for this purely
mechanical change, and no tests were run after that final formatting command.

This is not a full-repository local formatting or CI pass: the finite projection
contains thirteen exact original inputs. The original hosted fmt-check remains
the full-tree acceptance gate for this new commit. The parent branch's original
CI failure is retained; this change makes no claim to repair its independent
chrono maintenance advisory or other test, Clippy, platform or runtime failures.

## Complete evidence

`format-evidence.zip` contains the complete 68-member native execution package,
all thirteen original inputs, the unchanged execution controller, full before/
after source bindings, original formatter output and process receipts, complete
formatting diff, six complete ancestor trees and the independent semantic review.
The capsule member manifest pins every other member. Its 85 members
were reread and verified after assembly. Capsule SHA256:
`80886f88068127acd7b2e77faeaccc66401ffe4b729ced1c92040ae6844a3ac2` (193986 bytes).

`RESULT.json` is the unchanged native result and `INDEPENDENT_REVIEW.json` is the
separate review. All new evidence blobs are below 512000 bytes. No dependency,
formatter configuration, assertion, test deadline or CI workflow changes are
included. The parent branch is preserved and no merge is performed.
