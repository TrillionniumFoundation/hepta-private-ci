# Original NativeReplay compilation failure

These are the complete original two-platform outputs from
[run 46592632042](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46592632042),
source `6d8c722489c7fd3ba2464c7dbe097f7a9434fa75`.

Both jobs built the source CLI and issuer, then failed test compilation with three
E0599 errors: the new fixtures called `HeptaFleetRoot.agent()` rather than
`HeptaFleetRoot.layout().agent()`. No nextest tests executed in this epoch. There
is no JUnit result or NativeReplay PASS to infer from the successful CLI builds.

| Platform     | Original job | Artifact    | Bytes  | SHA-256                                                            |
| ------------ | ------------ | ----------- | ------ | ------------------------------------------------------------------ |
| Ubuntu 24.04 | 142453959425 | 15461417042 | 109893 | `1a5a9c85ba763855e6e2f747cdafe067a0dab5bb772d1f2f67914920cab8d209` |
| macOS 15     | 142453959177 | 15460899388 | 107450 | `2e4cdba8c08262a4b038a42aa05fba4399affe3d734247d16b711e9e9b2188e0` |

Each original ZIP has 22 members. The original manifest covers 20; the manifest
itself and `replay-tmp-controls.log` are the other two members. The latter log is
preserved without falsely describing it as manifest-covered. Root independently
verified every covered byte and all 501 source fingerprints against the original
Git tree. The eight TMP controls passed on each platform, the owned temporary
roots were cleaned, and source diff/status stayed empty.

The full decoded provider logs, original metadata, original readback, precise
layout-fix diff and preparation checks are retained. CLI/issuer size and hash
records do not mean their executable bytes are archived here.

The actual source correction was published through separate proper stages:
bridge `0bcb7f6da842d7a1e7f38c9214b7bba14e93b13a`, physical fixture
`9a80492efa038559d6817d8f428cb0039046f550`, then runner
`904e9608d4c950d512d8b38f11b49cc1380a9150`. Its later results belong to another
epoch and do not erase this failure. The corrected source does not weaken any
of the original physical or revocation assertions.
