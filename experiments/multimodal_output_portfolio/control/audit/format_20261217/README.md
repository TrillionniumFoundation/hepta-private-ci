# Actual repository formatting receipt

Run [50000893140](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50000893140), job [154126656250](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50000893140/job/154126656250), completed successfully at commit `bb1b3bcf1993b524d6ea4c9c79911fdaa6e07904`.

The pinned Python 3.12.16 / just 1.51.0 process ran `just fmt --base b99de85284d9418af4c71a46c7bc0e14bdbfc6f1` from `codex-rs`, followed by `git diff --exit-code`. Both returned zero; stderr and the diff were empty. The formatter reported that no changed files required an owning formatter. This does not claim Ruff formatted the experiments directory.

The source cohort contains 21 changed research Python files through source commit `a84074753278ce72c2d472ed67bc8cfe7eaed99a`, with 33 pinned files in the request. Later actor, policy-improvement and restoration changes need their own subsequent formatting invocation. No model, oracle or scientific experiment ran in this gate.

## Full original artifact and one recovered omission

[original.zip](original.zip) is the complete original artifact 17093928175, 99,136 bytes, SHA-256 `935e4b63f36d6cde45cb70e0e386e3e90f8559cee82843339a24c6e8689639cf`. Its bytes were not edited or recompressed. All ZIP CRCs and all 44 present entries declared by its internal manifest were verified. The archive itself contains 45 members because the manifest is an additional member.

The upload omitted the hidden `source/.github/workflows/ndu-research-format-engineering.yml` member. The executed source verification had checked all 33 pins, but only 32 source files reached the ZIP. [recovered_original_workflow.yml](recovered_original_workflow.yml) is separately recovered from the exact original Git blob `af4e71264d921e041634dc361c2c22765920526a`, matching its declared 9,231 bytes and SHA-256. This recovery does not change the original artifact or replay the run.

[readback.json](readback.json) records the distinction explicitly. [execution_receipt.json](execution_receipt.json) is the exact archived receipt; [original_job.log](original_job.log) is the full fetched job log. The successor actor gate requests hidden-file inclusion so its pinned workflow can be recovered directly from its own artifact.
