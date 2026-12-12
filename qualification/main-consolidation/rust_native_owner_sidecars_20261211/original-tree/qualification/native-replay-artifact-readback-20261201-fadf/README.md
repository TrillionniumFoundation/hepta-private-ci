# Immutable native Replay build artifact readback

This independent observer reads exactly artifact 15464829416 from run 46601937482,
source f0686548475a3c74252551522c5fe5aaab1f840c. The original ZIP must have
1,155,433 bytes and SHA-256
6b6dc8d7410fcac1201fda291a048a7d9b7a334a453a452ef6767ea8a23cb52a.

The observer checks all 49 original members, the full manifest, all four phase
snapshots, retained issuer executable bytes, original command and cleanup
receipts, and all nine retained source files against the exact GitHub subject
904e9608d4c950d512d8b38f11b49cc1380a9150. The large CLI has hash receipts only.
It prints the full verified manifest, snapshots and DIAGNOSIS, and preserves the
unchanged original ZIP, the actual reader and its result.

This workflow downloads and reads existing data. It does not compile, execute
archived code or binaries, run native tests, operate a model, change a threshold,
or rerun a qualification. GitHub authorization is sent only to api.github.com;
the redirect download is a separate request with no authorization header.
Only contents:read and actions:read are granted. Source preparation and the
observer itself remain unexecuted until the branch's actual job runs.

The local executor became unavailable. A distinct ROG artifact-only operation
under key native-replay-build-artifact-read-46601937482-fadf-v1 timed out at the
MCP boundary without a job ID. Its effect remains UNKNOWN; this independent
observer does not cancel, restart, or settle that operation. It also cannot add
missing intermediate observations to the earlier failed native run 46597540897.

## Preserved workflow validation failure

Observer source fe6fbf67f21696d14b7c2a92de3faa41854f2f06 produced failed run
46608575364 with zero jobs and no artifact read. Its original API run metadata
is retained in FAILED_WORKFLOW_RUN.json. The API returned no diagnostic
annotation. Source review found runner.temp incorrectly used in job-level env.
GitHub's documented context-availability table excludes runner at that level
and includes it for step env and step with. The correction moves the output
path to those supported step contexts; reader bytes, original artifact pins,
permissions and the ten-minute bound remain unchanged.

Reference: https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#context-availability
