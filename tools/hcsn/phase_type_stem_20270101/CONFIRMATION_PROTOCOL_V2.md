# Boundary repair and fresh-trajectory confirmation

Date: 2027-01-01, America/New_York.

The initial `phase_belief_v1` task panel has already been inspected. It contains
6,000 independent episodes, replayed once through the HIA scalar arithmetic
backend. Those two runs contain the same trajectories, not 12,000 independent
observations. The frozen original sources are retained separately and their
results remain historical evidence for that source version.

An independent numerical review, conducted without reading task scores, found
two boundary defects: the full constructor accepted extreme complementary F32
emissions that rounded to one, and an extremely large absolute F64 timestamp
could absorb a positive elapsed interval. Version 2 tightens those input
contracts and checks observation evidence before division. It does not change
the known generator, sensor specification, stored weights, task target,
scoring rules, baselines, or numerical tolerance.

After freezing the repaired model, run the unchanged three group designs with
`episodes=2000` and `seed_offset=1000`. Their seeds are therefore 2027011101,
2027011102, and 2027011103. Both the Python and HIA update paths are scored in the
same run. `PROTOCOL.json` must be written before generating labels and include
the exact sources, runtime environment, candidate bytes, seeds and HIA receipt.

The primary correctness gate remains a maximum discrepancy of `2e-11` against
the independently constructed SciPy matrix-exponential filter. All methods'
scores and all paired intervals are retained, including ties or losses. The
previous panel is development evidence; this fresh panel is confirmation within
the same known synthetic law. Neither panel is an open-world evaluation or an
autonomous RSI demonstration. No coefficient or decision threshold will be
selected from this confirmation panel.
