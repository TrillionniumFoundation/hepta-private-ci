from pathlib import Path
ROOT=Path('/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v2')
ORIGINAL=Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2')
OUTPUT=ORIGINAL/'first_t_block_q1'
SCIENCE=OUTPUT/'science'
JOB='1a2b61ca61a-d253-3a9f9'
COMMIT='442b33150fe1f0d24a305e9d4104c2e155b98241'
SOURCE_SHA='d91aa2491f27987668e898cab9d7c4e6820d7925529e31c6bbd2abdd1d7fe4cd'
EXECUTOR_SHA='44f2865d0238a25b0ddde0e6f98dcc37018af21bbae540b814150ef3ff30e309'
OUTER={'bytes':173003631,'sha256':'4622dd961ca82dfb63037bf7ad65d912ff2ceb05d73b043f0abafd7338b07471'}
BASE='f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
OWNER_NPZ={'bytes':6640040,'sha256':'820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd'}
COMPLETE='snapshot_001855_complete_T_study_return'
POINTS=((),((1,-1),),((1,1),),((2,-1),),((2,1),))
MODES=('base_static','zero_T_static','zero_T_dynamic','shared_T_static','shared_T_dynamic','strong_direct_T')
NAMES=('stem_w','stem_b','fusion_w','fusion_b','head_w0','head_b0','head_w1','head_b1','head_w2','head_b2','head_w3','head_b3','body','adapter','driver_raw','actor_w','actor_b','initial_gain','initial_bias','initial_mix','readout_potentials','readout_mix','actor_mass')
LIMITS={'work_seconds':180,'normal_seconds':240,'address_space_bytes':2<<30,'cpu_soft':190,'cpu_hard':200,'source_file_cap':2<<20,'original_file_cap':2<<30,'archive_cap':64<<20,'unique_npy_cache_cap':128<<20,'graph_visits':4_000_000,'graph_depth':256}
