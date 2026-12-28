"""wsp_cl: closed-form weight-space edits of LoRA updates for continual learning of VLA policies.

Core modules (numpy; scipy for the recipe and the path; safetensors only for adapter files):
    wsp_cl.lora         LoRA adapter I/O and low-rank linear algebra
    wsp_cl.moments      per-module input second moments
    wsp_cl.guard_mix    mixing guarded-task moments
    wsp_cl.operators    ridge map, recipe F_s, null space (O4), AlphaEdit, RegMean, SVD truncation, RETAIN
    wsp_cl.ridge_path   the whole strength path from one generalized eigendecomposition
    wsp_cl.concat       adapter concatenation for task sequences
    wsp_cl.program_env  run a submitted weight program outside the agent harness
    wsp_cl.edit         command line
"""

__version__ = "0.1.0"
