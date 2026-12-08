# Exposed TRAIN design: full numerical rank, concentrated energy

Source was sealed at `e9e58a0393ecc03ec4caa99a8a782684409cb5d1` before this
diagnostic. Durable ROG job `1a254ab2b7e-e37d-1b30d` completed with exit 0.
All five original input file pins matched, including the learned head seal
`f6c88fb8132b335ee6ddf451ebf330c703e3a07a30fe689fc5f2dc1f854741e8`.

The two already exposed model seeds and three backends each supplied baseline
and selected TRAIN matrices. All twelve matrices have numerical rank 26/26 at
the explicit threshold `max(rows, columns) * FP64 epsilon * largest singular
value`; all twelve fast-only matrices have rank 24/24 by the same convention.
These are descriptive floating-point measurements, not an exact arithmetic rank
proof or twelve independent statistical replications.

| Seed | Selected backend | Participation ratio, 26 features | Smallest/largest singular value | Fast-only participation ratio |
|---|---|---:|---:|---:|
| 860201 | HCSN | 2.515246 | 1.238634e-5 | 2.419522 |
| 860203 | HCSN | 2.436449 | 2.540859e-5 | 2.736812 |
| 860201 | tanh | 3.171444 | 5.627633e-4 | 2.609467 |
| 860203 | tanh | 3.144257 | 3.486611e-4 | 2.730755 |
| 860201 | ordinary linear | 2.833229 | 9.420471e-11 | 2.492963 |
| 860203 | ordinary linear | 2.862151 | 4.095441e-11 | 2.689405 |

The energy is concentrated in a small number of directions, but the observed
design does not provide a numerically empty ambient nullspace at the stated
tolerance. A proposed exact zero-interference update must therefore not assume
that energy concentration supplies unused directions. Ordinary linear features
are particularly close to numerical rank loss; all singular values and several
descriptive relative thresholds remain in the raw result. No rank or rate was
chosen from this diagnostic, and large variance is not evidence of predictive
sufficiency.

The subprocess wall cost is 0.1965749200 s, including setup and file reads. Its
internal diagnostic wall interval is 0.0986661410 s and overlaps that total;
the two are not added. Process maximum RSS was 63,464 KiB. There were zero
encoder steps, zero fits, zero new populations, no heldout array reads and no
changes to any trained model. This does not promote HCSN utility, the old
5-observed/1-UNKNOWN clock qualification, or current-source authority.

Full result: `evidence_rank_v1/RESULTS.json`, SHA
`f0be4b80e0b254698d21d88ab675f66035a65a6b06b663f0e5fa2d45f6fb9e6e`.
The input pins, every singular spectrum, scales policy, original selected-array
names, execution receipt, stdout, empty stderr and result manifest are retained.
