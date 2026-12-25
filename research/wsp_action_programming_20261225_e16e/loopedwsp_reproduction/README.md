# LoopedWSP small-network replay

Scope: replay the author's published maze and Hanoi NPZ weights; no weight
generation, training, paid LLM, GPU, deployment, Library upload or Git commit.
REA in the parent task means HeptaRuntime REA.inspect/model analysis, not a
different project with the same acronym. This harness does not test Hepta159.

## Provenance and pin

- Paper: https://arxiv.org/abs/2612.41432v1 (submitted 2026-12-24).
- Repository: https://github.com/mbzuai-oryx/LoopedWSP
- Commit: eaf9d7023ebcf00a848e05a754792b647ff801fb (2026-12-01T13:11:29Z).
- pin.json records SHA-256 for both actual NPZ files, configs, inference source,
  README files and license. runner.py verifies them before and after execution.
- Only eight upstream files were checked out under /tmp/wsp-e16e-loopedwsp.
  No upstream source, checkpoint, or .git directory is bundled in this directory.

## Reproduce

Python 3 and NumPy must already be installed. The verified run uses NumPy 2.3.5.
Run these commands from the directory containing this README and runner.py.
The following fetches only pinned source/config/weight/license files; it does not
execute an upstream installation script. Run setup in a fresh dedicated directory.

```bash
git -c http.sslCAInfo="$SSL_CERT_FILE" clone --depth 1 --filter=blob:none --no-checkout https://github.com/mbzuai-oryx/LoopedWSP.git /tmp/wsp-e16e-loopedwsp/upstream
git -C /tmp/wsp-e16e-loopedwsp/upstream -c http.sslCAInfo="$SSL_CERT_FILE" fetch --depth 1 origin eaf9d7023ebcf00a848e05a754792b647ff801fb
git -C /tmp/wsp-e16e-loopedwsp/upstream update-ref HEAD eaf9d7023ebcf00a848e05a754792b647ff801fb
git -C /tmp/wsp-e16e-loopedwsp/upstream -c http.sslCAInfo="$SSL_CERT_FILE" checkout eaf9d7023ebcf00a848e05a754792b647ff801fb -- LICENSE README.md weights/README.md weights/run.py weights/networks/maze.json weights/networks/maze.npz weights/networks/hanoi.json weights/networks/hanoi.npz
python3 -B runner.py --upstream /tmp/wsp-e16e-loopedwsp/upstream
```

The last command only prints JSON. It does not fetch anything or write bytecode.
The harness enforces one BLAS thread and a 60/65-second soft/hard CPU limit.
Compare deterministic_result_sha256 across reruns; timing and peak RSS may vary.

## Tests and controls

- Fixed 5x5 and 9x9 maze grids. An independently written BFS from the start builds
  a shortest path with D,L,R,U tie order and compares the entire decoded grid.
- Hanoi with 3 and 5 disks. An independent recursive optimal solution is combined
  with a disk-position simulator checking move legality and the final goal.
- Each model has baseline, literal no-op assignment, one-scalar sign flip, and
  exact restoration. Complete loaded parameter-value hashes and changed-scalar
  counts are checked; all baseline/no-op/restored outputs must match exactly.
- The perturbation targets out.W[14,4] for maze and out.W[144,1] for Hanoi.
  Both are existing nonzero weights, not synthetic or regenerated checkpoints.
- A 2**n+2 output cap prevents corrupted Hanoi runs from decoding indefinitely;
  the same cap applies to baseline and controls. Original weight/config files
  remain byte-identical. This is a harness decoding guard, not an upstream result.

## Observed results (2026-12-25)

Two separate executions passed 51/51 assertions each. Both produced the same
deterministic_result_sha256: 810a37181e3774128903e46182d5f06d40c0d1d3f29b0e3d3058ae7c9134498a.
Their total CPU use was 1.256620 seconds, below the 200 CPU-second task budget.
Measured Git clone/checkout CPU was another 0.495413 seconds; network wait is wall time.
The maze oracles require 3 and 12 edges; Hanoi requires 7 and 31 legal moves.
All baseline, no-op and restored outputs passed. All four perturbed outputs failed:
maze path marks disappeared; Hanoi reached the 10/34-move guards without the goal.
All pinned upstream files retained their SHA-256 after both executions.
results.json includes complete output token IDs, oracle verdicts, fingerprints,
resource measurements, repeated-run comparison and source-file hashes.

## Boundaries and redistribution

This is four deterministic small-input checks, not the original benchmark, not
independent rediscovery of the weights, and not evidence that editing replaces
training. Inference reuses the pinned author runner; only the task oracles and
test harness are independent. Sign flips are deliberately damaging readout edits,
not a sensitivity threshold, learned repair, or proof of internal understanding.
No NDU score, Hepta action constraint, or Colab/GPU behavior is measured here.

The pinned upstream README states that code and weights use the MIT license.
Copyright (c) 2026 Abdelrahman Elsayed and Ahmed Heakl. If redistributing upstream
code/weights or substantial portions, include the complete upstream LICENSE
(including the permission and warranty text), not merely an MIT label or URL.
The file's SHA is in pin.json; source:
https://github.com/mbzuai-oryx/LoopedWSP/blob/eaf9d7023ebcf00a848e05a754792b647ff801fb/LICENSE
This directory distributes only a self-written harness, pins, documentation and
results. It makes no license grant for the parent project's own code.
