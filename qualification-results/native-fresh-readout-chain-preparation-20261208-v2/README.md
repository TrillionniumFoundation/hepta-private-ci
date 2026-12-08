# Pre-execution correction of the frozen preparation

The complete v1 preparation remains unchanged. It was never deployed or
executed. Parent review found that its namespace omitted the required
`research:` prefix. The subsequent static contract audit also found that a
Memory lease issued after CREATE could not have the same duration as the
namespace's already-running original lifetime.

This v2 changes exactly two configuration fields:

1. Namespace becomes `research:ca1a-normal-fresh-readout-20261208-v1`.
2. The new Memory authority lifetime is reduced from 900,000 to 600,000 ms,
   reserving 300,000 ms before the original namespace expiry. This is no
   renewal or deadline expansion. The actual owner must still check its real
   issuance time and refuse if insufficient time remains.

All 17 prior source/basis/workload/dependency members are byte-for-byte
unchanged. The only changed old archive members are CONFIG, PREPARATION and
MANIFEST. A new STATIC-CROSSCHECK receipt records 29 static checks and complete
SHA identities of the actual Rust contract files inspected. It strictly
decodes complete JSON and checks the static component field sets, namespace
and identifiers, paths, budgets, complete source pins, both workload joins and
the five existing command variants. It does not execute Rust, create owners,
invent dynamic receipt pins, or claim runtime admission. Original external
namespace/Outcome/Artifact pins will come only from the actual commands.

| Item | Exact value |
| --- | --- |
| v2 archive | 29,498 bytes, 21 members |
| Archive SHA-256 | `5092cde0d53645c3cc306af4caf3d345ccfb1071b65f375849b6db05bcdab5c3` |
| CONFIG SHA-256 | `fcbf131590e7abb63ad363b1feff4a59181e6d7056372b52bf6ed867ff3626f9` |
| Desktop archive | `/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261208-recovery/runtime-normal-fresh-readout-source-config-v2.tar.gz` |
| Destination source root | `/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v1` — still absent before first deployment |
| Destination execution root | `/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v1-execution` — leave absent until the unique test |

The Desktop archive was published create-only and read back in full using its
exact version token. Every byte matched the local archive. Use this v2 archive
and CONFIG SHA for the unique whole-chain gate. The original v1 README's
workloads, no-adoption limits and all other budgets remain applicable; its
900,000-ms Memory entry is explicitly superseded by this correction.

Preparation status remains **PREPARED_NOT_EXECUTED**: zero new model forwards,
zero candidate executions, zero fits, zero independently validated scientific
samples. Do not rerun or overwrite any future failed/unknown execution.
