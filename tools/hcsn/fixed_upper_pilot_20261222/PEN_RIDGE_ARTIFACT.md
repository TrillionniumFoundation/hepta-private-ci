# Fixed feature Pen readout, offline experiment

This pilot operates on the six-feature reservoir baseline and a ten-class
ridge head. It is separate from the HCSN Pen phase checkpoint, Agentd runtime
and any activation policy. No registry, public listener or permission is created.

Run in this directory with Python 3.11 or later and NumPy.

```sh
python3 -BO -m unittest -v test_pen_ridge_merge test_pen_ridge_artifact
```

## Contract

The coordinator freezes a recipe identifier, the concrete basis, assignment
and prior before collecting round contributions. The first prior is a zero
7 by 10 matrix. Each sender contributes once. The closed-form fit uses a
single positive penalty against the preceding head. Missing senders preserve
the prior and give no new candidate. Packets carry moments and class counts
in the clear and must stay in their permitted data domain. The caller owns
record disjointness, provenance, numerical conditioning and resource limits.

| Ordered member | Little-endian binary64 in C order | Bytes |
|---|---|---:|
| Feature transform | 6 by 5 matrix | 240 |
| Normalization | six means, then six positive scales | 96 |
| Readout | 7 by 10 matrix, last row for intercept | 560 |

The dimensions, byte order and recurrence are fixed by this pilot. Use a
separate profile for a changed layout. The pin contains the exact digest of
each part and their ordered concatenation. No combined buffer is required
on the transport. Cold readers require all parts. For a new adjacent round,
an existing reader keeps its immutable basis and checks the new pin and
head, including predecessor and basis consistency. A caller retaining an old
snapshot still has its bytes. This is not a revocation mechanism.

Supply a trusted pin independently of retrieved bytes. A cold read checks
content only. The caller must verify selection and lineage before any use.
The round identifier does not prove that the samples were assigned or used
correctly. The counter describes training rounds, independent of any release
height, wire generation, local cursor or retention deadline.

Each trajectory contains eight preprocessed frames of five values. Starting
from zero, update each of six coordinates with half the old state plus half
the hyperbolic tangent of the corresponding matrix row dotted with the frame
plus 0.2 times the old coordinate. Normalize the final state using the
supplied means and scales, append a one, then multiply by the readout.
The method returns ten logits and grants no final-use authority.
