# Integrated cell research snapshot

This branch combines committed research sources and the independently tested
native runtime stack. It is an isolated research snapshot, without a main merge
or a remote push. Source integration alone does not qualify seven native cells,
an autonomous software agent, or recursive self-improvement.

## Source chain

The native starting point is
`a66b64d74548004f55ef72fb6f98192afb7d689a`. The committed semantic stages
`ecbaa84fb`, `9104cb208`, `55a705a5b`, `634ab52a7`, and `de96ea3b2` were
cherry-picked in order. At the first checkpoint, the `codex-rs/hepta-agentd`
subtree was byte identical to `de96ea3b2bf64dee9645c7a77aa4cc86016cf1d1`,
the runtime owner's separately tested, fixed, and formatted source. The six
subsequent committed readiness stages through
`16d786119ee38ea27b568be25076d8c269fe9421` were also cherry-picked in order.
The current native subtree is byte identical to that newer source. Its owner
reported seven passing targeted gates followed by fix/fmt; this import does
not claim that native model qualification passed.

The `*-source.json` manifests record exact origin commits, Git blob identities,
SHA-256 hashes, and file modes for mechanical imports from the verification and
retention research branches. The first import map contains 141 files; the later
host-portability evaluator adds one exactly preserved source file. No
uncommitted agent source was copied. `SOURCE_CHECKPOINT.json` records the
complete imported snapshot before formatting.

The native execution-readiness contract and the earlier independent-adoption
contract remain distinct. Registered execution calibration does not replace
the earlier two-fold and strict-superiority adoption requirements.

## Checks and formatting

`VALIDATION_BEFORE_FORMAT.json` records the actual scoped Python gates:

- Verification discovery: 82 run, 81 passed, one cloud Torch check skipped.
- Retention and finite-improvement tests: 26 passed.
- Added readiness/action gate: three passed, of which two repeat earlier tests.

These counts are separate gates, not a claim of 111 distinct passing tests.
The native owner's actual Rust gates apply to the identical committed native
subtree; this integration did not rerun a full Rust workspace suite.

The first isolated desktop formatter attempt could not find `uv`; two isolated
tool-install attempts timed out. These failed attempts changed no source and
are retained in the validation record.

Formatting subsequently completed locally through the real repository recipe:

```text
uvx --from rust-just==1.58.0 just fmt --base de96ea3b2bf64dee9645c7a77aa4cc86016cf1d1
```

The command ran from `codex-rs`, using uv 0.13.9 and the scripts lockfile's
Ruff 0.15.13. This actual Git base already contains the exact native source,
so the remaining formatter owner is the imported Python scripts. All 47
changed scripts-owner Python paths were considered; 24 changed layout and
all 24 retained the same Python AST and file mode. `FORMAT_RESULT.json`
records every before/after hash and the successful exit status. No test was
rerun after formatting, following the repository instructions.

The formatter produced a new research-source identity. It did not rewrite
any original experiment bundle, model-source capsule, retained provider
artifact, qualification file, or historical source manifest. In particular,
the original software-v2 frozen capsule retains its own original identity.
The original import manifests describe the mechanical-import stages;
`FORMAT_RESULT.json` is the explicit subsequent transformation record.

## Scientific boundaries

The retention qualification preserves the initial negative results, the exact
function-space repair, the same-budget ordinary model-selection equivalence,
and complete finite outer-search costs. The finite two-level search is not a
claim that the improvement operator itself improved recursively.

Real software model features are a separate retained experiment. Their
confirmation split must remain unused for retention hyperparameter or
structure selection until that retention protocol and candidate are sealed.
Classification or retention success alone does not qualify external action
authority or autonomous software-task success.
