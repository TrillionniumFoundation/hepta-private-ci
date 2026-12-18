# Explicit independent follow-up after an unobserved launch

The original ROG left recovery job 1a27341b089-10ced-16ddf returned launch_unknown. Read-only status and the expected receipt lookup returned missing paths. Missing paths were not treated as evidence of non-execution or as success.

Root expressly authorized one process_retire_unobserved call with the original job ID, original digest c607ffe1742dc96ebd2f8de9e204b0b28ec4a215eb3e591cc360cf28cf25c67d, and acknowledge_historical_unknown=true. The response confirmed future_original_launch_fenced=true and retirement_publication_confirmed=true, with immutable fence SHA256 a160b27a9efc9c492c8dc9b958c6c97b4ac5a4c536a177bdb0d4002fa4ca7da3.

The original historical outcome remains unknown. current_process_quiescence_verified=false and business_effects_reverted=false are retained. The fence is not proof that the original job never ran, failed, stopped, or consumed zero resources. The original request must never be replayed.

Only after that affirmative fence is an independent follow-up allowed. It uses a fresh directory and an explicit new runtime idempotency key. It copies only whitelisted, hashed source and inputs from already verified stages, imports the actual Mac right shard, recomputes a new left shard, and compares the resulting whole matrix with the frozen central solver. It does not inspect, reuse, overwrite, or accept any original unknown recovery output. Exclusive file creation stops on any unexpected destination artifact.

The new result can qualify this explicit subsequent two-host calculation. It cannot mark the original job successful or mark the first protocol unchanged. Total original-plus-follow-up CPU cost remains unknown because of the original unobserved execution. Timings for observed stages and controller orchestration are reported separately.

