# Original public Rust mechanism artifact

These 19 base64 files preserve the exact original GitHub Actions artifact 15451857886 from run 46574504731. Every chunk was read from the same immutable remote file version, saved in Git, fetched back, decoded, and checked; the concatenation is 1,225,004 bytes with SHA-256 `64dde605c4871e0c1105df74983cd178cbb4d2322873402eadd3ea64bbfac100`.

The independent ZIP validation is recorded in the neighboring `independent_archive_readback_20261201/INDEPENDENT_READBACK.original.json`: six outer members and 24 inner members, all CRC/size/SHA and source/log identities verified. The original scientific execution occurred once. Restoring these bytes does not rerun it.

To reconstruct a create-only copy after downloading this directory, run `python3 -B restore_artifact.py NEW_OUTPUT.zip`. The helper checks all chunks and the whole ZIP before creating the output and does not execute any member. This restoration helper is provided for later use and was not executed as part of the mechanism study.

The earlier transfer interruption and code-mode runtime replacement remain recorded in `ARTIFACT.json`. They affected only transient transport buffers. The original successful scientific run and independent remote readback were not restarted.
