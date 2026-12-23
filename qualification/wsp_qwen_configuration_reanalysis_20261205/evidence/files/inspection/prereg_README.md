# wsp-check

A4A's outside check of the Qwen3.5-0.8B result in MIT CSAIL's "Sparks of Weight-Space Programming" (2026-11-02).
The working repository is private; this is the copy frozen as tag `prereg-v1.0` for the OSF registration
(project osf.io/dkq6c). Start with `PILOT.md`.

The registered run, on a GPU pod after the models are fetched and verified (`pilot.sh setup`, `pilot.sh models`):

    bash scripts/pilot.sh full --go     # conditions 1-4, all 500 MATH-500 problems x 4 samples, out/full/
    python src/analyze.py               # the registered analysis -> out/analysis.json

    src/select_ids.py      fixed sample of MATH-500 problems for the pilot
    src/verify_models.py   the models run are the models the authors evaluated (CPU)
    src/gen.py             vLLM generation for one condition (GPU)
    src/grade.py           the authors' grader; comparison with their per-problem results; cost projection
    src/analyze.py         the registered analysis; --selftest checks it on synthetic and published data
    scripts/pilot.sh       models / setup / gen / grade / full, dry run unless --go
    scripts/pod.sh         push the repo to a pod, fetch its out/ back (node11)
