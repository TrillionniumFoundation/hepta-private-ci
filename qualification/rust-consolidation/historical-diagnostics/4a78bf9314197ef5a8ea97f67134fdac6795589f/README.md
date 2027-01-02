# Historical CI source 4a78bf9314197ef5a8ea97f67134fdac6795589f

This directory preserves original source from `test/hepta-pinned-aws-lc-20261103` for repository consolidation.

## Original scope

Historical dependency byte-transfer workflow. Its original script checks declared URL, length and SHA256/integrity and explicitly records archive_extracted=false and tests_executed=false. The archive and metadata were not downloaded or independently requalified during this source-preservation review.

Downloads the exact AWS-LC v5.1.0 archive and BCR source metadata and authors a transfer receipt.

The original verified=true value is produced by the archived script only after its own checks. Preserving that literal does not establish that the old transfer ran or that the present repository has a matching dependency qualification.

Exact revisions, declared old dependency identities, permissions, write scope and the complete original commit record are in `MANIFEST.json`. The original workflow and embedded scripts have not been executed by this consolidation review.

## Preserved bytes

| Original file | Git blob | SHA256 |
| --- | --- | --- |
| `.github/workflows/hepta-pinned-aws-lc.yml` | `09d64af7155c96fe556fb981558413b353478ad0` | `57baf5048f9afe4575ee9a2e40f1152ca6c21331d94efaefaa0cb15cfd1d6c80` |

## Current boundary

Review base: `89d7f3dceb483f068eecc1badaa8e9296f5ff200`; tree `5dc868cc284b53ad2b24fa812e8710495e69e75c`. All existing files at this base remain unchanged. The copied YAML lives inside this historical source directory, outside the active workflow directory.

The manifest preserves one original commit with complete raw text and its parent. Publication must retain this original ancestry; a candidate tree alone does not establish commit ancestry. No current Rust, dependency-transfer, feature-parity or required-gate qualification is claimed.
