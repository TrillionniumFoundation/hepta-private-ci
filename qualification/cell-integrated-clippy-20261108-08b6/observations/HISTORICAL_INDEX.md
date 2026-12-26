# Clippy successor S: complete historical package

This index identifies one complete, immutable historical package. Its original files remain accessible through the original Git commit. The integration preserves that commit through a normal history merge; the index does not claim that a merge or a historical test has already run.

- Original commit: `2777a0e635e81b2060556431c7ceec3afe53a81f`.
- Original parent: `693a013b254d07779f6f2b2a78d0ee31481f4ea9`.
- Original package tree: `13b1c48efab202bae1c8a4e7b8d22dec877b68c3`.
- Original package root: `qualification/cell-integrated-clippy-20261108-08b6/observations`.
- Complete original package: 13 Git entries.
- [Browse the complete original package](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations).
- [Read the complete original README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/README.zh-CN.md).

## Preserved scope

The original S engineering observations retain 74 Python, 5 AWS and 33 UI cases, the separate Rust 1.95 Clippy result, cargo-deny failure and an explicitly unresolved initial request identity. These are historical records tied to 693a013b, not qualification of the current integration. The original 56-payload manifest and its exact archive copy are retained.

The repository limit remains 512000 bytes with no new allowance. This package is represented here as a whole-package index because its original small reports, scripts and manifests refer to larger original archives. Retrieve the whole immutable package to retain those relative paths; do not combine a few small reports with absent archive files.

## Exact retrieval

Export the complete original directory to a new location outside the current checkout. This reads Git objects and does not execute an archived script:

```sh
git archive --format=tar --output=/absolute/new-directory/2777a0e635e8-original-package.tar 2777a0e635e81b2060556431c7ceec3afe53a81f -- qualification/cell-integrated-clippy-20261108-08b6/observations
tar -tf /absolute/new-directory/2777a0e635e8-original-package.tar
```

For an individual file, `git cat-file blob <Git-blob>` yields the exact original bytes. Compare the complete byte length and SHA-256 below before reading or extracting it. The original manifests list further members and their scope. No model weights, external dependency or unavailable historical record is invented by this index.

## Key original identities

| Original relative path | Bytes | Git blob | SHA-256 |
| --- | ---: | --- | --- |
| [README.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/README.zh-CN.md) | 10035 | `ad6e4d8b6552f2098c00e25da70b44d767017ef3` | `7527df8fef02fd2e965e56ba7b851291ecc69011806e7aba32d13e882ed3dd9d` |
| [RAW_EVIDENCE_MANIFEST.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/RAW_EVIDENCE_MANIFEST.json) | 14358 | `dfbf771d46d306e4945e3e828e1f0dcbc9ce2f08` | `ee91720f3eb4a970fb35efcf5e0c2b993bd7d48766d7ff6b3483929207129f2f` |
| [CLIPPY_RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/CLIPPY_RESULT.json) | 13905 | `0c89f3c916ffaaa35a4f3831f8b9e604db736be8` | `e37938f2d00069298698ff914c262a1da794ed6b31bbcd5895457c1d16afe645` |
| [VALIDATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/VALIDATION.json) | 73457 | `baff59199b8814b777b03f353055b265a1049fc9` | `c88446616596b73c02d99005c373c16a0e503fe2b046132d7ebb51a676033e65` |
| [raw-evidence.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2777a0e635e81b2060556431c7ceec3afe53a81f/qualification/cell-integrated-clippy-20261108-08b6/observations/raw-evidence.tar.gz) | 1969482 | `95f184c9e9c4185e1f2ae381567c9bf26e4ef3af` | `515d41b89e7e81f9150db4c870834f2afbb198b9b21c13926bb19ed54868b0f0` |

All other original files and modes are retained under the package tree above. Historical pass/fail/skip results retain their original source identities. Reading, unpacking and checking the stored bytes does not qualify the current implementation.
