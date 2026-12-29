# R1 exact source archive

These two files are unchanged copies of the actual R1 compiler and qualifier.
They correspond to commit `de87ec2ecdd7da0b58aced4a8f61ad62162418fe` and were also
the bytes executed in the failed Colab run based on `32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5`.

- `compiler.py`: SHA256 `bae4d9c77ac05e39944a0fb90a0506ee2585014397065c98bc61f01ed6fff545`
- `qualify.py`: SHA256 `41260be11e2f0e57d6d16872878ed28d4ffc9bf642fec733aa8f3053010d89f7`

The original relative-path layout is part of that qualifier. Reproduce R1 by
checking out the original commit, or replay the exact submitted source in the
research cloud receipt directory; do not run the archived qualifier in this
different directory layout. The parent directory's original `RESULTS.json`,
`SOURCE_MANIFEST.json`, and `SHA256SUMS` remain historical R1 records.
