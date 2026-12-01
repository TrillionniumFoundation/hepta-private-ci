# Ordinary public CIFAR profile changes (DRAFT)

The original `supervise` algorithm is copied from the completed local PTQ owner.
The exact source is bound in OWNER_PROTOCOL.json. Each new copy changes two
resource-limit lines only; legacy `main` and `inventory` are not invoked.

| child | AS | FSIZE | passed CPU | passed wall |
| --- | ---: | ---: | --- | ---: |
| Public data preparation | 1 GiB | 256 MiB | 60/65 | 325 s |
| Scientific owner | 8 GiB | 32 MiB | 510/515 | remaining 655 s science envelope |
| Five-arm scientific body | 8 GiB | 32 MiB | 480/485 | 605 s |

The body checks its stricter 480 CPU /600 wall; original parent cleanup is 3 s.
The source-native NumPy workload, endpoints and five-arm scope are unchanged.
The new AS and file ceilings are explicit new public profiles, not inherited
qualification of the old 2GiB profile. They are upper limits, not performance
guarantees. No extra test/benchmark/model call is added.

One transfer precedes one scientific owner. The same standard-library notebook
loader waits for each branch before starting the next. A failed or unknown data
preparation cannot dispatch science. The only larger output is up to256MiB of
actual failed public-download bytes, exported only after the downloader is
known closed; successful dataset bytes stay outside working output. Scientific
output remains bounded at32MiB. The combined request remains below600CPU/1020wall
through export. Provider launch/runtime enforcement and final-write tails are
reported separately.

No credentials are present in the source. An existing configured account will
be selected privately by the official account guard after final review; this
source neither names a public default account nor creates one.
