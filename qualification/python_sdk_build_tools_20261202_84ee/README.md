# Python SDK build-tool maintenance — 2026-12-02

This records the ordinary dependency update and compatibility checks for draft PR [#7958](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7958).

- Base: `ca038cae022d5371b6ee0a44c333d221d03c002c`.
- Tested code: `a62700b70a39b61cdae31affbcc2e5da91707501`.
- Branch: `fix/python-sdk-build-tools-20261202-84ee`.
- The later evidence commit adds this directory without changing the tested SDK sources.
- All recorded execution was local on the configured Linux desktop host. These results are separate from GitHub Actions, external user validation, and production qualification.

## Change and preserved constraints

The test dependency `datamodel-code-generator` moves from 0.31.2 to 0.64.0. The locked transitive `black` version moves from 26.3.1 to 26.10.1. These are the only package-version changes in `uv.lock`; the resolver also refreshes conditional dependency and Python-version markers.

The SDK still declares `requires-python = ">=3.10"` and runtime dependencies `pydantic>=2.12` and `openai-codex-cli-bin==0.147.0`. Both seven-day `exclude-newer` settings, the existing runtime-specific cutoff, the index strategy, and the build-system requirement remain unchanged.

An unadapted generator upgrade failed the original contract-generation test. The old email postprocessor expected an intermediate nullable field with a default that 0.64.0 no longer emits. The new generator also introduced 298 extra root wrappers for titled literal fields. A subsequent model comparison isolated one remaining default change: `ThreadSectionMoveParams.section_id` became required.

The generator adapter now preserves the existing SDK behavior:

- Generate for the declared Python 3.10 minimum and explicitly retain ordinary enum bases.
- Preserve inline literal titles as field metadata through `x-title`, so string-valued fields keep their existing types.
- Preserve the established nullable default of `ThreadSectionMoveParams.section_id`.
- Require the already-correct required-nullable email shape emitted by the new generator.

Two regression tests cover string literal values and the existing section-move constructor/default. The original `tests/test_contract_generation.py` and its byte-for-byte no-drift assertion are unchanged. Existing assertions and skip gates were retained.

## Executed validation

| Check | Environment and result |
| --- | --- |
| Complete SDK pytest, including the two added regressions | Python 3.13.12: **133 passed, 38 skipped**, 320.00 seconds, exit 0 |
| Original fixed-runtime generation/no-drift contract | Included in the complete Python 3.13 suite; also **1 passed**, 13.16 seconds, exit 0 in an isolated Python **3.12.3** environment |
| Installed dependency consistency | Both environments: 29 installed packages compatible, exit 0 |
| Ruff lint | Exit 0 |
| Ruff formatting check | 69 files already formatted, exit 0 |
| Explicit final artifact generation | Exit 0 |
| Final package build | Wheel and sdist built successfully; all 20 wheel Python source files exactly match the tested checkout |
| Package metadata | Python minimum and fixed runtime unchanged; no development tooling added to runtime dependencies |
| Final `just fmt` from `codex-rs` | Exit 0; no changed files needed formatting |
| Final `git diff --check` | Exit 0 |

The 38 skips are all the pre-existing real Codex integration cases, whose reason is `set RUN_REAL_CODEX_TESTS=1 to run real Codex integration coverage`. That opt-in was not enabled. No new skips were introduced, and no real Codex integration result is claimed.

Both environments used uv 0.11.19 and the same frozen lock, including generator 0.64.0, Black 26.10.1, Ruff 0.15.12, Pydantic 2.13.4, and fixed runtime 0.147.0. The repository CI workflow separately uses `python:3.12-slim` and uv 0.11.3. The local Python 3.12 run is the original contract test, not the full suite or a claim that CI has passed. Python 3.10/3.11 execution was not performed.

All 98 tracked files under `sdk/python`, `sdk/python-runtime`, and `scripts/mcp_conformance` have identical hashes before and after both test runs and after the final formatting command. No tests were run after that final formatting command. The generated API and notification-registry files also retain their original base-commit hashes.

## Model compatibility comparison

The comparison imports the baseline and candidate generated modules under different module names in the same Python 3.13 environment. It checks all classes defined by those modules, complete Pydantic JSON Schemas, required status, aliases, defaults and default factories, and enum members and bases. The full result is in [api-compatibility-final.json](api-compatibility-final.json).

| Property | Result |
| --- | --- |
| Generated classes | 888 before and after; zero added or removed names |
| Pydantic models | 779 compared; zero JSON Schema differences |
| Field contracts | Zero differences in required status, aliases, defaults, or default factories |
| Enums | 109 compared; zero member or base-class differences |
| Public ergonomic API source | Byte-identical to base |
| Notification registry source | Byte-identical to base |

The generated model source is not byte-identical to the old generator's output. The comparison records 57 removals of redundant name-population configuration from root models with no field aliases, and 17 additions of `validate_default=True` to fields whose default is an empty list. Other mechanical output changes include redundant `pass` removal and explicit `list[Any]` annotations. These specific metadata/output differences are retained in the report; the comparison is evidence for the checked contracts, not a proof of every possible runtime behavior.

The generator's warnings about unrecognized unsigned integer format names are preserved in the execution log. The complete generated JSON Schemas and field constraints still match the baseline in the comparison.

## Fixed runtime acquisition and retained unsuccessful attempts

The first frozen sync, durable job `1a2354f75f6-50d7-2060`, timed out with exit 124 while downloading the runtime. Its terminal record and log are retained. This was an installation timeout, not a package compatibility result.

After that job reached a confirmed terminal state, the official wheel named in the original lock was downloaded on the authorized ROG host, checked against the lock's byte count and SHA-256, transferred over the existing trusted SCP route, and checked again on desktop. No SSH settings or runtime version were changed.

- Wheel: `openai_codex_cli_bin-0.147.0-py3-none-manylinux_2_17_x86_64.whl`.
- Exact size: **119,921,665 bytes**.
- SHA-256: `cb3907d633cda87c4b68b47ff4979e6054c02a08c41b15aa2e9a689558a61074`.

The named version was then installed from those verified bytes. The Python 3.13 frozen sync completed offline. Python 3.12 first reported an offline cache miss for its native Pydantic wheel; an ordinary frozen online sync then downloaded the locked CPython 3.12 native packages and completed successfully. The offline miss and successful completion are both recorded.

The initial failing contract attempt and its generated diff are also retained. Its failure receipt and the extra-class count are included in the validation ledger. The full raw failure logs and diff remain in the desktop evidence directory, with hashes in [raw-evidence-manifest.json](raw-evidence-manifest.json).

## Evidence

- [validation.json](validation.json): exact commands, exit codes, times, version records, source-integrity receipts, initial failure summary, and final package hashes.
- [tested-source-sha256.json](tested-source-sha256.json): the 98-file source map at the tested code commit.
- [pytest-sdk-py313.log](pytest-sdk-py313.log) and [pytest-sdk-py313.xml](pytest-sdk-py313.xml): complete-suite outcomes, test names, and actual skip reasons.
- [pytest-contract-py312.log](pytest-contract-py312.log): the separate original-contract result on Python 3.12.
- [runtime-wheel.json](runtime-wheel.json): original timeout, official download, hash verification, and transfer receipts.
- [raw-evidence-manifest.json](raw-evidence-manifest.json): locations, sizes, and hashes of additional retained raw records.

The full working evidence directory is `/home/qian-qi/python-sdk-build-tools-84ee-evidence` on desktop. Wheel binaries and duplicate baseline source files are kept there rather than committed to the repository. The PR remains a reviewable maintenance draft; no main merge or production qualification is implied.
