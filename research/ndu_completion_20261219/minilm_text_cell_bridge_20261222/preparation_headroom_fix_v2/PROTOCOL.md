# Preparation free-space headroom repair

The original preparation H 1a2b3e97ac4-d253-336e8 completed all copies but failed the unchanged 12 GiB final floor. Original result and PREPARATION remain retained at a9b05ac7cecbcd4a9c23d9fda508a5aef6dcd07f; the source identity projection correction is 460d18beb336c493b77f6487d89c656759da58a1.

Initial available space was 12,968,992,768 bytes, only 84,090,880 above the 12 GiB floor. The copier subsequently wrote 456,572,826 payload bytes. It therefore needed a prospective write reservation at admission. This patch adds the byte writer's remaining allowed write capacity to the initial floor; the final floor is unchanged. At zero writes and a 512 MiB cap, the initial requirement is 13,421,772,800 bytes.

The two exact hunks change 12 added / 7 deleted lines. Both forward and reverse applications were checked against the complete original and new source. The new file is a proposed successor source, not an overwrite of original source_v1. A whole preparation replay is not authorized by this qualification: the retained workspace and cache are already complete and need a separate read-only recovery check after sufficient space is available.

The fixed guard check compiles the full proposed Python source without running it, extracts only check_free from its AST, and runs six mock statvfs cases with 18 fixed assertions. It performs no disk reads, writes, imports from the preparation root, model calls or copies. Original H1 remains H1. This test only checks guard arithmetic and syntax, not actual available space or the original 13 Rust/Cell operations.

Fixtures cover original initial rejection, exact new initial acceptance, one-byte-below rejection, unchanged final floor, preservation of the original final failure, and one-byte-below the remaining-write threshold after partial writing. The starting free check cannot reserve space against unrelated concurrent jobs; actual final and in-flight checks still apply.
