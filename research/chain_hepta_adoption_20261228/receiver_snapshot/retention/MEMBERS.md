# Three precision variants and two-generation retention

Run from receiver_snapshot/retention using the accompanying catalog.py.
Put the three authorized reconstructed files fp16.bin, fp32.bin and fp64.bin in a private
input folder. Each is a complete 926984-byte binary64 container. Only the readout
coefficients and bias have changed precision. Arguments are that input directory
and a fresh empty private output directory. Keep all generated data local.

```sh
python3 -ISBO members.py "$SOURCE" "$DEST" > "$DEST/measurement.json"
```

All layouts use six members, each fitting the historical three-to-eleven-leaf
range. The original final member was 140552 bytes. Moving its boundary by
5552 bytes yields 135000 bytes. Storing all readout parameters as a separate
member requires just (456+1)*19*8 = 69464 bytes. This last layout adjusts the
earlier boundaries too. Portable selection only requires immutable bytes and an
agreed ordered layout.

The full first selection is followed by two refinements, rollback, reselection,
fresh import of the retired version and return to the highest precision. One
older reader stays open through selection five. A repeated first request
during generation three only returns its receipt. Reconstruction of the old
reader and the final reopened export is checked byte-for-byte. Content held
for the current and preceding generations is 1067536, 1061984 or 996448 bytes.
Each figure excludes the SQLite tables, files, append-only history and WAL.
Physical use depends on environment and reader lifetime. This check runs
against actual bytes from one fitted model. No network performance, general
quality improvement or distributed atomicity follows from a local storage test.
