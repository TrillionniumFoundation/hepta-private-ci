# Porting the full 144-feature linear baseline to an independent reader

Use the previously observed DSADS fold zero, 4,560 training windows from people
5 to 8, 2,280 test windows from people 1 and 2. People 3 and 4 are excluded.
Use the identical COMPACT F fit and normalized float32 window order. No tuning.
Data derived from Daily and Sports Activities by Barshan and Altun,
UCI 10.24432/C5C59F, https://creativecommons.org/licenses/by/4.0/.
Read the same first six signal channels and transform each into the prior
nine-channel frame. The portable model has 9 means, 9 standard deviations,
144 by 19 row-major affine coefficients and 19 biases, little-endian float64.
All four arrays together occupy 22,184 bytes. Only weights and diagnostic
summaries travel out of the compute task. No raw signals are exported.

Report exact prior weight, input and prediction hashes separately. A difference
in weights is a new artifact, even if classes agree. Use an independent reader
on fixed input. Check all 2,280 decisions by digest, the 19 per-activity hit
counts, first correct index and the 19 predeclared score vectors in export285.py
(maximum absolute difference at most 1e-8). Keep any failed comparison. Report
the first window and earliest correct window separately. The latter requires
evaluation labels, with no retrospective choice of first window. Clocks of
producer and consumer are separate. No promotion or quality claim.

| Prior record | Value |
|---|---|
| Folded coefficients and bias SHA-256 | 8590cd467866e8322c5be86dde2b94f6563c7aa3403b42906dfffd702f2b3195 |
| Normalized float32 SHA-256 | 9c90a31153bc3c0e6248181bd30819c5365b61683218d614cf92ba120d9897b1 |
| Zero-based int64 decisions SHA-256 | 8d01cfe854aeb447c9d22ce22ac43f222fa4e52e6c57b64736a0b32dbbd842e6 |
| Correct decisions | 1633 |
