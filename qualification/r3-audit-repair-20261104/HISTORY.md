# Retained historical qualification records

This directory and the linked cold-V8 budget record preserve original records from the reviewed branch history. Their dates, run IDs, source revisions, results and limitations remain unchanged. They do not qualify the current integration tree, renew an expired observation, or establish that any historical command has been run again.

The collection witness is commit 5bc58bdf0af312e871d22fe70b9f917cc8aa65f0. Each original blob is identified below. A blob identity preserves the complete file bytes; the source and base revisions named inside each record determine the scope of its historical result.

| Original path | Git mode | Git blob | Bytes | SHA-256 |
| --- | --- | --- | ---: | --- |
| qualification/ci/cold-v8-build-budget-2026-10-20.json | 100644 | 34b526812d58a00c13e158b0c3f8b98e3867983f | 1257 | 51584fe0658cac6a0f5293bb12770f03fa268880e73da30ac9f3eeeee2ebe673 |
| qualification/r3-audit-repair-20261104/README.md | 100644 | d9213244291663f996945956506dac413c486057 | 3488 | b0278aef570ac67e22c09fec51a9b41ede51198e04776caf1db367abb142eb02 |
| qualification/r3-audit-repair-20261104/cognitive-query-independent-review.json | 100644 | 1166d988b99ec7d180261f48b51e1c07a369680c | 976 | 9388150eff7b606e2bbc760cf44965659fd002fd5558d3665889b30024bed901 |
| qualification/r3-audit-repair-20261104/cognitive_projection_sql_validation.json | 100644 | 3963783cd3b3b9232c8dc9c64bd42d2b141dd3ef | 3003 | 3f45414fd3f2eab76d951e8650d5ef716ef76be3ae5f612b92fbe9a1800bdb20 |
| qualification/r3-audit-repair-20261104/verify_cognitive_projection_sql.py | 100644 | 952d11e047e6c377892347b04ec7feb4aa245256 | 7055 | b20408b340fdadb96cd70e895c0c1f10fcdae94cb90d75b26c3fe8dba9a2d3f3 |

## Reading the original records

All five small original files are retained at their original repository paths. The cold-build-budget record is in ../ci/cold-v8-build-budget-2026-10-20.json. This context file is new; it is not an original execution receipt.

To retrieve one immutable original, use Git object access in an authorized clone containing the reviewed history:

    git cat-file blob <Git-blob-from-the-table> > <separate-output-file>

To inspect the complete historical collection, extract its commit into a separate empty directory:

    git archive 5bc58bdf0af312e871d22fe70b9f917cc8aa65f0 | tar -x -C <separate-empty-directory>

Extraction does not execute or validate an experiment. Before deliberately running a historical verifier, use the exact code/base revisions and dependencies recorded by that verifier and the original report. Running it against a newer checkout creates a different observation and must not replace the retained JSON results.

The R3 report expressly separates its SQL/fixture checks from the complete Agentd owner tests. The V8 JSON records a historical cancelled cold build and budget adjustment; it is not a successful cold-build receipt. Original external run links are historical references.
