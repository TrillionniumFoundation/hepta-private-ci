# Exact original Memory lineage before Current protocol integration

## Historical evidence

The original full source at
`622ff06e19ac2d117cd70bde9169c3a7e790f174` contains the SQL absent from the
retained `cognitive_legacy_lineage.rs` includes. Full GitHub file reads were
checked by recomputing each Git blob ID, including its Git length framing.
All original migrations 1..21 are byte-identical to the current canonical
1..21. The original destination guard is also byte-identical to current 0025.
The original legacy lineage assigns that guard version 22 and description
`legacy destination terminal insert guard`; its original identity must remain.

The historical terminal migration is a distinct original file:

- Original path: `migrations/0023_federation_terminal_revision.sql`.
- Original blob: `a3e513160453c8d1f50c0e415f7a7460181cfb2b`, 4,983 bytes.
- Retained path:
  `codex-rs/hepta-memory/historical_migrations/legacy_arm/0023_federation_terminal_revision.sql`.
- Original SHA-384:
  `c91ad04c914d1820e9aad601e9947f8289519d739c562cd8ad0ce7dc6d0d3cd07e3bd0e25ebd803bc5a57ec021354dd1`.

Current canonical 0027 has a different Git blob and checksum. Its temporary
names and foreign-key guard were adapted during the reviewed consolidation.
It cannot be silently assigned to an already executed historical version 23.
The retained SQL is kept outside the active canonical migration directory;
this evidence increment executes no product migration and changes no active
Rust API or module registration.

`legacy-arm-lineage-source-manifest.json` records every original migration
version, description, blob, checksum, and exact current source counterpart. It
also freezes the original 147 required schema objects and six original schema
oracles. The historical source bodies remain independently identified by their
original Git blobs and commit.

## Real SQLite result

`validate_legacy_arm_lineage.py` replayed the original DDL with SQLite 3.55.0,
foreign keys and recursive triggers enabled, using actual enclosing
transactions. It reproduced all original prefix oracles, including the exact
historical version-23 oracle:

`4241310d3094a566044eb1a2f45ce17fa589663925d67b41b5d88f8010fff61f`.

That schema is not the current version-27 schema. It lacks twelve required
objects: the pre-boundary replacement guard, six memory-cell checkpoint/head
objects, the typed memory predecessor trigger, and the four Replay grant
objects. Using today's moving `REQUIRED_SCHEMA_ORACLE_SHA256` for historical
`Reconciled23` would misidentify the source.

The executable probe verified an append-only extension that leaves all six
columns of the original 23 SQLx ledger rows untouched:

| New version in the original lineage | Exact current SQL source |
| --- | --- |
| 24 | 0022 memory cell checkpoints |
| 25 | 0023 memory typed admission |
| 26 | 0024 pre-boundary rejection insert guard |
| 27 | 0026 Replay grant effect |

This extension reproduces the current schema oracle
`c3ab97529ad553eccd70604d6f8a56ceddb7325517bcbaffd03e9fe6eb6af246`, retains
the seeded original federation rows, and passes SQLite integrity and foreign-key
checks. Its complete migration ledger remains distinct from canonical 27.
The probe also confirms that original reconciled 22 and historical Replay 22
have equal DDL oracles and unequal exact migration ledgers. Neither pair may
be treated as interchangeable authority or accepted through per-row aliases.

These are actual in-memory DDL and ledger checks, not Rust execution, deployed
database observations, or proof of the external Current ACK protocol. The full
machine-readable result is `legacy-arm-lineage-sqlite-validation.json`.

## Runtime composition still required

The next integration must freeze the historical schema registry and old
version-23 bytes, recognize only complete exact lineages, preserve the original
descriptor-bound source/candidate copies, and carry the original
Dirty/Publishing/Current ACK and writer-fence ceremony through publication.
The existing canonical and Replay complete-lineage checks remain in force.

The canonical-prefix overlap requires an explicit reviewed compatibility
decision: original 18..21 are now identical to canonical 18..21, while the
retained tests require ordinary open to refuse those prefixes until an
independent Current transition. They cannot truthfully be described as
different checksum histories. Dropping their original refusal assertions or
claiming that identical DDL proves their origin would conceal this boundary.

The retained runtime source also has a stale `federation_peer_pools` initializer
for a field removed from the current owner, and its completed-image checks
still name version 23. Those are interface/version adaptations to make in the
actual protocol integration, with the original full tests and native run.
No CALLERS registration or compiler/test success is claimed here.
