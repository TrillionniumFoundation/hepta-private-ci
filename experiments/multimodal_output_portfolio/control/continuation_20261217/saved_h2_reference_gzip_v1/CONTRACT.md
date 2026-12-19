# Fixed H2 reference JSONL gzip transport

1. Input only: /home/qian-qi/HeptaRuntimeTasks/ndu-q1-saved-h2-affine-reference-20261218-v2.jsonl, 2,120,332 B, SHA256 ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225. These are ROOT's normal completed reference-job output bytes; this program does not parse or rerun that reference.
2. New source: /home/qian-qi/HeptaRuntimeTasks/ndu-q1-h2-affine-reference-gzip-20261218-v1.py. New exclusive gzip: /home/qian-qi/HeptaRuntimeTasks/ndu-q1-h2-affine-reference-transport-20261218-v1.jsonl.gz. Receipt is the same stem with .receipt.json. Original JSONL remains untouched.
3. Normal desktop /usr/bin/python3.12 -I -S -B -u uses exact source SHA, 60 seconds / 128 MiB / CPU100 / nice15. Source asserts CPython3.12.3 and only lowers inherited limits: CPU50/51, AS128MiB, single-file4MiB−64KiB, CORE0. Work checks share50seconds; a single55second alarm includes publication.
4. Output budget is aggregate at most4MiB: gzip at most4MiB−64KiB and receipt at most64KiB. These are measured gates and inherited per-file limits, not an RSS or runtime guarantee.
5. Gzip uses level9, mtime0 and empty embedded filename. Output is created with O_EXCL/O_NOFOLLOW. The complete readback must have gzip/DEFLATE header, no optional filename flags, zero mtime and level9 header marker.
6. All BASE path components use O_DIRECTORY/O_NOFOLLOW. Each input/source/output read requires regular file, nlink1, exact bounded size when supplied and unchanged fstat/named-stat tuples. Input and source are fully re-read and SHA-verified after compression.
7. Bounded zlib gzip decompression produces at most input size+1; EOF, CRC/ISIZE, no unused/tail bytes, exact original length, byte equality and full SHA are all required. This permits one complete gzip member only.
8. Receipt records full input/output SHA/size/version tuples, limits, before-publication resources and explicit no-reference/no-model execution. Complete receipt is read back after exclusive creation.
9. Failure can leave a partial new gzip or receipt. A persisted complete field alone does not replace normal terminal success, whole gzip collection and independent roundtrip checks. No automatic retries or deletion of originals is encoded.
10. Sequential stable reads are not an atomic snapshot or immutable lease. Compression ratio is unknown; no performance improvement is asserted.
11. Original unknown/fenced launch history and the separate successful v2 reference job remain unchanged. This independent data job does not resume a scientific request or alter any scientific result.
