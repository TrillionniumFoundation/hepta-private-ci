# Fixed numeric retention and resource bounds

This is a preparation bound, not a new private execution or a guarantee inferred from the public RN49 timing sample.

## Fixed retained data

The 32 worlds have 14413 rows. Successful returned raw ndarray payloads are:

- X: 14413*85*8 = 9,800,840 bytes.
- H: 14413*49*8 = 5,649,896 bytes.
- 160 head frames: 14413*5*(6+1+4)*8 = 6,341,720 bytes.

Total raw ndarray payload is 21,792,456 bytes. Each frame is an independent bounded NPZ; 32 X plus 32 H plus 160 head frames = 224 files. The largest single array is below 1 MiB. NPZ headers/ZIP records and bounded compression overhead are additional and remain subject to actual Store per-file/total byte gates.

There are 3*sum(ceil(n_world/32)) = 1395 oracle chunk journal records. At most 96 dot entries occur per record. Every successful dot stores row and channel plus two 16-hex-digit words. A conservative per-dot 80-byte bound and 200 bytes per chunk give 10,656,360 bytes, below the 16 MiB journal limit. A single failed primitive prefix is separately bounded by the oracle's finite input/49-term structure and the 65,536-byte journal-record gate.

Baseline records, state/H bindings, profile, wheel member manifest, old profile, work/result records and bounded failed prefixes fit the remaining headroom. Scientific Store admits at most 512 files, at most 8 MiB for a normal record, 16 MiB for the append-only oracle journal, and 64 MiB in total. The owner accepts only regular single-link files, at most 32 MiB each, at most 544 data members plus manifest and at most 64 MiB complete original data/archive. Capacity failure is FAILED with surviving original files; it is never a successful truncated archive.

The owner's archive contains the science prefix, original process stdout/stderr and process receipts, claim and request. OWNER_FINAL and the external wait4/streams are produced afterwards and must be retained alongside that archive by the private provider collector. No descendant or writer-unknown directory is traversed.

## Public setup workset

The authenticated 16,597,430-byte wheel is already a delivered Dataset file. The local derived extraction permits at most 2048 members, 80 MiB uncompressed total, 32 MiB per member, and 96 MiB physical allocation including directories. The smaller member cap is this new profile's explicit admission condition, not a claim that the prior generic wheel installer had the same limit.

The derived wheel tree is not duplicated in the scientific results archive. Its complete per-file hashes/CRC source and original whole wheel are retained; imports are checked against that tree. No installer, script, package manager, network request or wheel-generation step runs. The public reader is copied only from matching-size leaves of the authenticated old container, with its original whole SHA; no private NPY, graph or model is decoded in that phase.

Input raw files total 35,227,193 bytes. The old original containers and decompressed retained arrays fit within the child 2 GiB address-space limit. Free-space admission remains 2 GiB before the child is started; the gate is not lowered to accommodate an output location.

## Time and cost

Public setup is included in body300 CPU /360 wall and additionally limited to15 CPU /20 wall. The child has RLIMIT_CPU310/315 and FSIZE32MiB. The unchanged original supervisor temporarily establishes its existing480/485 bootstrap limit before the new entry lowers it.

The owner supervises one child for at most370 wall plus5 cleanup, then packs only after certain cleanup. Whole acceptance is320 CPU /390 wall, measured from actual wait4 plus parent cost. This is an acceptance bound and explicitly not an aggregate kernel CPU quota.

The external observer independently waits the original owner. It has a400-second deadline and at most5 seconds to observe a killed owner. Such a kill cannot prove the separately grouped scientific writer is gone; no qualification or full-cost assertion is made in that case.

The separately executed public4096-dot sample is about401408 primitives and took0.459970069 CPU seconds. It is retained only as a public sample, never as a private-domain speed guarantee or reason to expand this fixed budget.
