# Exact retention of the two bound-training logs

The blocking CI job [141636259107](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46354789333/job/141636259107) on commit `c3b6289468df220f76e9f46b3b66959f4eacbc09` reported eight spelling errors in the two original compiler logs. They are compiler-generated evidence, not project prose.

Both original files are retained as standard gzip streams under the original basename with a `.gz` suffix. The streams use stored DEFLATE blocks: their purpose is exact evidence retention, not a compression claim. Every decompressed byte matches the original Git blob and full SHA256 in `RAW_LOGS_INDEX.json`. Existing result receipts and their original identities are unchanged.

The complete GitHub-decoded text of that failed CI job is also retained as `codespell-job-141636259107.log.gz`, with a separate full decoded SHA256. This is the decoded job text delivered by GitHub's log endpoint, not a claim to preserve GitHub's original transport archive.

## Verification

Before publication, both complete source logs were read at the fixed source commit and their Git blob identities checked. Each new gzip stream was fully decoded, its CRC32 and size verified, and its complete decoded SHA256 compared with the original. Published bytes are checked again against the frozen archive identities.

To read a historical log without modifying the checkout:

```sh
gzip -cd qualification/agentd-shared-terminal-bound-training-20261130/bound-stage-fix.log.gz
gzip -cd qualification/agentd-shared-terminal-bound-training-20261130/bound-stage-tests-v2.log.gz
```

## Scope

This change moves only the two raw log files into lossless containers and adds their index, this explanation, and the complete triggering CI job text. No production source, test source, test assertion, spelling allowlist, workflow, or required gate changes. No native test run is claimed for this evidence-only change. The spelling gate must run on the resulting commit before that gate is marked closed.
