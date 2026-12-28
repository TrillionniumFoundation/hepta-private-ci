# Exact HCSNPD01 parameter partition: one local qualification

This scoped research snapshot partitions one retained 10,664-byte HCSNPD01
image into a shared 8,264-byte component and 24 cell components of 100 bytes
each. The assembler returns the original image exactly after checking the
independently supplied manifest and model pins, the fixed logical byte budget,
all metadata, and every fetched component. It does not define an arbitrary
model topology or combine unrelated trained weights.

The supported image is the repository's fixed 24-cell, ten-class, eight-point
PenDigits backend. Its existing native decoder remains authoritative for
numerical model validity. This snapshot is not a whole Hepta network, an LLM,
the three-role CellParameterBundle, a current owner selection, adoption,
network-availability qualification, or a throughput result.

## Immutable inputs and sources

- Original model: 10,664 bytes, SHA256
  `2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74`.
- Original eight-row packet: 500 bytes, SHA256
  `284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10`.
- Executed entrypoint: 40,660 bytes, SHA256
  `350bab82c434f6e9199844b35fe42035b891c20ecbbd7cbf75264debbdf5c915`.
- Partition module: 8,467 bytes, SHA256
  `6346f6c0178b1064d116b4f64a43d4b981490789ffd9539524c964f5d3dd4899`.
- Finite experiment: 12,737 bytes, SHA256
  `5d790f2be9f341b8f4f76db4b261679a00e63c2db9770bd4500fc7c10022e3db`.
- Pre-execution proof: 9,078 bytes, SHA256
  `cd8b3deccd3d28c90363086e3dd66308ac0fede6fbb8bdab21d88a0cc2947209`.

The three source/proof files, combined entrypoint and prospective cloud
preregistration are retained without rewriting their historical status text.
In particular, the original entrypoint's cloud-oriented introductory sentence
does not describe the actual execution location. The separate local controller
and original runtime evidence below record what actually ran.

## One actual local execution

ROG job `1a29d29c4eb-d253-94ed` completed with exit code 0, without cancellation
or timeout, and with complete durable runtime output. It launched exactly one
scientific child. All 241 predeclared named cases passed; none was retried,
replaced, or removed after observing its result.

The local child retained the reviewed limits: 60-second monotonic wall budget,
CPU soft/hard limits of 45/46 seconds, 1 GiB address-space limit, 4 MiB file-size
limit, and one CPU selected from the parent's permitted affinity. The outer
runtime envelope was 100% CPU, 1 GiB, and 120 seconds for preparation, the one
bounded child and evidence collection. Parent and child retained the normal
runtime process group and cancellation behavior. This is not a hard realtime
guarantee for kernel I/O or OS scheduling, nor a claim that the process ran for
60 seconds.

The three scientific artifacts total 37,998 bytes, below the original 65,536
byte limit. The flushed progress file is 19,540 bytes, below its 24,576 byte
limit. The full archive includes source, both original input files, child
profile, raw stdout/stderr, result, artifacts and an independently checkable
15-file index. It contains 16 regular members in total. The archive is 40,019
bytes with SHA256
`bb1b4452e8b4dbbdedeb4a820993b8810ab994f15bba21b425b87929b7322063`.

The successful run checked every one of the 10,664 byte positions exactly once
against an independent field-word ownership oracle. The 25 logical components
were also 25 distinct content objects for this retained image. Missing,
changed, truncated, trailing, mixed, swapped and invalid metadata cases were
rejected; callback I/O failure retained its original cause. Synthetic re-pinned
negative inputs are explicit test constructions, not additional trained model
versions. The canonical manifest produced in this run is 2,682 bytes with
SHA256 `fbfc90b17cd77db1c8b2c4788ccb60eea4faffb826465a7e08be8702361850f2`.

## Numerical differences are retained

The Python float64 evaluation was descriptive from the start. It neither
replaces the native f32 implementation nor changes its original 0.003
regression tolerance. All eight observed classes and spike counts matched
the retained scalar rows, but four maximum logit differences exceeded 0.003:

| Original source row | Maximum absolute logit difference |
| --- | ---: |
| 24 | 0.003973479746491648 |
| 512 | 0.0033466082641098183 |
| 1790 | 0.006230269125808263 |
| 3497 | 0.00334375166130485 |

Every logit, input point, source index, spike count and difference is retained
in the original outcome. Native f32 inference after Rust partition assembly
is a separate implementation/qualification task. The earlier file loader at
parent commit `8f02921ee7593313dc5dadc42171668924626543` passed its own original
11-test native gate; this Python result does not borrow or extend that pass.

## Cloud attempts and historical failures

Cloud resources were checked first through their existing normal interfaces.
The original Colab plan `1a29d1993de-d253-9393` failed with
`NO_READY_ACCOUNT` / `AUTH_KEYRING_LOCKED`. The fixed-account Kaggle readiness
job `1a29d2459db-d253-946e` returned `ready=false`,
`authorization_verified=false`, and HTTP 401 / `UNAUTHENTICATED` on its refresh
request. No cloud scientific execute occurred. No keyring, credentials,
account identity, profile, allocation rule or cancellation policy was changed.
The original Kaggle response's `remote_effect_unknown` field is retained;
there is no claim that an authentication refresh had no remote effect.

An earlier Colab plan rejected a 65-character request identifier with
`INVALID_REQUEST_ID`; that was an input-format error, not a capacity result.
The later 37-character request corrected only request metadata and retained
the exact scientific source and original inputs. The original source-packaging
job `1a29cfa704c-d253-90d1` remains historically unknown; its authorized formal
retirement fenced future launch without proving historical quiescence or
reverting effects. None of these records is superseded by the local result.

The readable runtime projection omits only internal launch nonces from the
authoritative status objects and says so explicitly. The original private
runtime receipts and all prior failed requests remain retained in the task
evidence store. This branch does not merge to main or activate any model.
