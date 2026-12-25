# Official preparation artifact reader

This reader verifies the original artifact from run 46652107639, source
3895484ca2847dffb847930262195177def8f476. It reads the archive as data and
does not execute any archived code or decode the public Parquet input again.

The fixed archive has 239 members and a complete 238-entry manifest. The reader
checks every member, the unchanged before/after source records, all 29 selected
files against the independently fetched actual Git tree, the nine original A/E
reader bindings, and all 97 official source file identities.

It also checks the 65 response-body records, all 53 package metadata records,
eight fixed resources, the regenerated eleven-repository panel, each selected
raw row/input digest, command intents, and the actual format/source gate order.
The public Parquet bytes were not included in this archive; their retained
request identity and reported row counts are verified without claiming a new
independent decode.

The first actual Mac read completed successfully with no archived program,
official function, task, model or Docker execution. The receiver accepted the
signed artifact URL only through standard input, downloaded the original ZIP,
and ran only the separately pinned authored reader. It used a fresh private
directory. The temporary-directory alias required a later canonical-path read;
the archive and reader were not downloaded or executed again.

The original ZIP was then returned in 68 immutable-version reads of at most
65,536 bytes. Every chunk digest and the final complete byte count/SHA256 matched.
Full process responses remain private; the evidence stage publishes only the
scope and outcome projection.

To repeat only this evidence check with an existing original ZIP, run:

```sh
python read_preparation.py /absolute/ORIGINAL.zip /absolute/new-readback-directory
```

The output contains readback facts and candidate dependency inputs for review.
It never grants execution, training, adoption or payment authority.
