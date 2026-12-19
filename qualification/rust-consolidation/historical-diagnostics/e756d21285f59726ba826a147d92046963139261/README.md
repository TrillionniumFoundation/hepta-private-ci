# Historical fixed-source macOS fixtures

Source: e756d21285f59726ba826a147d92046963139261 on test/hepta-macos-fixtures-normal-20261104. Its sole parent is 4c93a641945044f904a656cbf1d23e358a074d52 and is already reachable from the staging parent 1de5c3af9723a66ecd6c9f68103a3e93d46f78a4.

The original first-push workflow binds head 4c93a641 and its historical prospective merge on Intel macOS. It selects five original fixtures, verifies exact compiler features and Mach-O images, and exports credential-redacted evidence without changing native result accounting.

The original file at .github/workflows/hepta-pinned-macos-fixtures.yml is retained here byte for byte. This directory is outside GitHub's active workflow directory. The original history remains part of the merge ancestry.

This integration preserves the historical harness source. The old pinned-source workflow and its native cases were not executed during this review, and its historical checks do not provide a current-source test result.

MANIFEST.json records every original changed path, its Git identity, and its active or inactive destination. Current CI configuration and required checks are unchanged by this historical archive.
