"""Fixed read-only admission of the completed hard-head experiment."""
from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-missing-text-readonly-29c21622-20261227-v3')
OUTPUT=ROOT/'first_readback_v3'
ORIGINAL=Path('/home/qian-qi/work/ndu-missing-text-hard-head-29c21622-20261226-v2')
SCIENCE_OUTPUT=ORIGINAL/'first_hard_text_q1'
JOB='1a2b5c3c86d-d253-39824'
COMMIT='cac0feac43b44a59ddf8816d1a58485305353564'
SOURCE_SHA='9a8a5a8c2d237d222bc414ee18f494d16e32af3012bc84a0d6a3b6bdb894e504'
EXECUTOR_SHA='3e718686b66bcd124b900b9e4266eadb92f7b0d16334c5ed6efca62db01a4be0'
RESULT_SHA='001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'
OUTER={'bytes':254113030,'sha256':'ca03d3f1675689914b81b8b1a02444cb86416726ad30c20ef335987b1df9bd7d'}
SCIENCE={'bytes':126242338,'sha256':'addd495b54ecb231ec78145149fc3a73848fc741b9ef0d4f97b52114702b7a0e'}
LIMITS={'work_seconds':120,'normal_seconds':180,'cpu_soft':126,'cpu_hard':127,
        'address_space_bytes':2<<30,'file_cap':512<<20,'archive_cap':64<<20,
        'minimum_free_disk_bytes':256<<20,'cpu_quota_percent':100,'nice':15}
PATHS=((),)+tuple(((a,s),) for a in (1,2) for s in (-1,1))+tuple(
    ((a,s),(b,t)) for a in (1,2) for s in (-1,1) for b in (1,2) for t in (-1,1))
MODELS=('shared_all_paths','independent_strong_static')
ENDPOINTS=('shared_dynamic','shared_static','strong_static')
NAMES=('stem_w','stem_b','fusion_w','fusion_b','head_w0','head_b0','head_w1','head_b1',
       'head_w2','head_b2','head_w3','head_b3','body','adapter','driver_raw','actor_w',
       'actor_b','initial_gain','initial_bias','initial_mix','readout_potentials','readout_mix','actor_mass')
