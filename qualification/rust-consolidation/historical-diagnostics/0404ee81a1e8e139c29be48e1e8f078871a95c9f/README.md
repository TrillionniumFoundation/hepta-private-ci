# Historical fixed-lineage Core cache continuation

Source commit: 0404ee81a1e8e139c29be48e1e8f078871a95c9f
Source branch: test/hepta-normal-core-cache-chain-20261104

The original workflow is preserved byte for byte outside GitHub's active workflow directory. Its sole original parent 4c93a641945044f904a656cbf1d23e358a074d52 is already reachable from integration base c82644c7f94f63512cb3123c2a3565181d7e90e5.

The continuation binds an exact two-node seed/parent lineage, official repository/run/job/artifact metadata, original workflow bytes and original failed-build/stop/pack records.

It retains bounded content-addressed proof objects, checks current ZIP/tar members through the existing validator, and explicitly distinguishes retained ancestor evidence from an ancestor tar that was not downloaded again.

Every old cache path must remain byte-identical and the new parent must add a positive verified compile increment before build admission. Rejected differences remain evidence and never become a successful result.

The fixed two-node depth and exact producer identities are intentionally historical. This archived harness is not a general current cache implementation and grants no current native qualification.

This consolidation retains the complete original history and inactive source. The authored checks and pinned historical artifacts are not current execution evidence. MANIFEST.json records the original Git and byte identities and the completed source review.
