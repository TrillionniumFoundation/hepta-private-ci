# Original execution recovery

This request was submitted through the configured `rog` host. It is the same
request before and after the operator-launch recovery:

```text
request_id: ndu-constrained96-cbdf-20261219-v1
source_sha256: 4ba58546a5939d33325890aaedccd88ea7ee7bfb460c9e81553bf34fa12958db
provider: colab
account: sunfo
requested accelerator: T4
provision key: hc-b07cc4be255e50453e4f7b87019acb61c900b091
cloud job_id: ac3a0247-f4a3-4069-9ce2-b5ae0e042e29
operator continuation job: 1a291a3883f-774e-b088
```

The original unobserved operator launch `1a291a1ea7e-774e-b06f` has an immutable
future-launch fence. It must not be replayed. The continuation kept the compute
request, source, account and router lock after observing `PLANNED` with empty
effects. The subsequent router observation confirmed exactly one runtime
allocation, one kernel binding and the start of the original cloud run.

The terminal computation and collection are now observed. The cloud run failed
at `actual_tokenizer_admission` before weights or any model dispatch, with
`attempts=[]` and `verified_outputs=0`. `EXECUTE_TERMINAL.json` preserves the
failed compute outcome even though its operator wrapper exited zero.
`COLLECT_TERMINAL.json` records successful collection and release of the owned
runtime. Collection itself first had an unobserved operator launch; it was
future-fenced and resumed with the same compute request. The retained terminal
receipt reports one allocation, one binding, one cloud submit and one release.

When the configured host is reachable, observe the original operator job with
HeptaRuntime `process_status`/`process_read`. The provider-aware observation is:

```text
/home/qian-qi/.local/bin/hepta-compute inspect --request-id ndu-constrained96-cbdf-20261219-v1
```

After the original cloud job is terminal, collect its artifacts with:

```text
/home/qian-qi/.local/bin/hepta-compute collect --request-id ndu-constrained96-cbdf-20261219-v1
```

Do not issue another `execute`, rotate accounts, allocate a replacement runtime
or change the source under this request. Collection retains evidence before
releasing the task-owned runtime. A transport failure while collecting remains
an observation issue; use the same request for further observation/recovery.

The known router job root is:

```text
/home/qian-qi/.local/state/hepta-compute/jobs/b07cc4be255e50453e4f7b87019acb61c900b0911f7442df7f6e0eca2d3e6250
```

After collection, its `outputs/artifacts/ndu_constrained96` directory contains
the originals. The nine files are also retained in local `originals/`, and
the collected archive is `ORIGINAL_ARTIFACTS.tar.gz`. Every manifest byte count
and SHA-256 was verified locally. The successful-completion verifier is not
applicable to this failed run, and no semantic scores can be calculated.
All 96 inputs were used and scored previously. Any successful follow-up must
retain that reused-cohort description.
