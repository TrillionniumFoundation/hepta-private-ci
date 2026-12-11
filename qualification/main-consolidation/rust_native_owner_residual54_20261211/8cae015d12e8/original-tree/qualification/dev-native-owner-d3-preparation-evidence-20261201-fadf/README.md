# D3 preparation evidence

This stage preserves the source and qualifier preparation that preceded the single Linux diagnostic run `46738735141`. It is preparation evidence, not that run's result. Native outcomes belong to a separate terminal record.

## Fixed source and qualifier

The diagnostic product is `d124eb77381dca419a0ceba49167fe251171da82` (tree `295b013620e37ea27e572bd52fcf12bc57fa121e`). The two normally published qualification commits are helper `62fab7439f53d23c4b0129485a9a947f740bf75f` and qualifier `31df130de5c5244cff52ffc1c8f8b22b59f30b6e`, in pull requests #7907 and #7908.

The qualifier retains the original seven complete packages, 31 required ordinary cases, 18 ignored identities, four distinct explicit parent cases, 39 pure report controls, original time limits, and zero native retries. The diagnostic epoch runs only on Ubuntu 24.04. It does not replace the earlier Intel failure or ARM cancellation.

## Preserved original bytes

| File                                               | Scope                                                                                                                                                                                                                                                                                        |
| -------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `SOURCE_PREPARATION_ORIGINAL.zip`                  | The unchanged 218,197-byte source preparation archive: 78 members, 77 manifest entries, ten Rust files and the original 13-command source formatting stage.                                                                                                                                  |
| `QUALIFIER_PREPARATION_ORIGINAL.zip`               | A new custody container for the eight exact published qualifier files, original formatter driver/input/intents/results, fixed tooling, the reviewed proposal, and separately retained Prettier receipts. Its 51 members and 50 manifest entries were checked when the container was created. |
| `PINS_PRETTIER_ORIGINAL.json.gz`                   | Original separate write/check receipt for `SOURCE_PINS.json`, Git blob `9816887638c5fed3094d2d6290b78c6dc0439547`.                                                                                                                                                                           |
| The two preparation receipts and `PROVENANCE.json` | Whole-archive identities, publication bindings, and the exact limits of these observations.                                                                                                                                                                                                  |

The source receipt and separate pins receipt are lossless gzip containers with exact raw identities in `CONTAINERS.json`. The original source archive was copied byte for byte. Its earlier complete manifest verification was not repeated. The qualifier container is new; checking its members establishes that this new container preserves the selected originals.

## Formatting scope and earlier preparation failure

The retained source formatting stage has 13 successful commands. Root separately observed an earlier `rustfmt --version` probe fail with exit 127 because its dynamic compiler library was unavailable. That earlier probe is not included in the source archive. The later environment correction and successful retained stage do not erase the earlier preparation failure.

The qualifier's original project formatting record contains 11 commands, including actual `just fmt`, `just fmt --check`, and `git diff --check`, all with exit zero. Its isolated baseline contained only the eight new qualifier paths. The original formatter selected no language groups for those paths, and all eight file bytes remained unchanged. This is not a whole-product or whole-repository formatting result.

Locked Prettier 3.5.3 separately checked the authored README, INPUTS, and workflow. The SOURCE_PINS write/check is a different original receipt. It is not part of the three-path Prettier section of the project formatting report.

## Limits

The diagnostic fixture emits bounded stage identities, both original synthetic results and inputs, a checked owner head, and counts plus bounded row hashes from temporary database copies. It does not retain raw database copies, the raw signed owner reply, or a computed complete canonical cut. The copies are deleted by the fixture. These preparation files therefore make no claim about a successful Memory commit, replay authority, natural user consent, training, or a foundation model.

The standard 512,000-byte Git blob limit and its checker remain unchanged. This stage adds no allowlist exception.

The later D3 native failure is preserved separately in commit `56848b41d37f9195a9b1b0f267b460d89dbac55b` (pull request #7912). It is not replaced by these successful preparation-only records.
