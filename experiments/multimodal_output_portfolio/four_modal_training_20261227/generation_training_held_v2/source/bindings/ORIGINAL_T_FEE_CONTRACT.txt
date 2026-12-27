"""Fixed development experiment; no automatic execution or deployment."""
from fractions import Fraction as F

PROFILE='ndu.text-block.development-N2.depth1.v2'
ORDINALS=(0,1)
EPISODES=('P25_05','P30_113')
GROUPS=('participant:P25','participant:P30')
EXCLUDED_OBSERVATIONS=(
 'dd76b04d519882f831d68e89b0afa3cf33592c7f5c8b9a5e34c64604e9551579',
 '518ee0f620783d8934585e706c38e53bad2a876ac9c096d4c8e43ce9ed249fcd')
BASE_OWNER='f7b9ffd39ea958fa0addad90127884c603a9997ada709ba9e435130cb544ff66'
OWNER_NPZ={'bytes':6640040,'sha256':'820e2228152e19ac8a56165f60d712255cc2f1a2472b0babcfe3553201aed5bd'}
OWNER_ORIGIN_JOB='1a2b5c3c86d-d253-39824'
OWNER_ORIGIN_RESULT_SHA='001e5a0c7106a1a6c1b0863c3274b4ebf940a826ee1c3cc8a095462d1de76fd1'
KERNEL_NPZ={'bytes':6668430,'sha256':'baa9d39123bdfe3616d48a790cefd90408bba1343005a648997f5ec976c68fff'}
KERNEL_ID='6758321b9a15ac2ecfaf9e1c0bb8227bced3e3d62ca103a204b45e7434810666'
ENCODER_JOB='1a2b4e3cb43-d253-36c8a'
ENCODER_COMMIT='201f25288362cef2a6ec49e26c77b6c68ea84289'
OBSERVED_SHA='3032ea5e97263948215fd9639447903c9538ca925a52c92e1e348e926698a3e8'
EMBEDDING_SHA='d3347e2e5885884b2f3297074e7a6ebce87c06aea7c211997d6f4ebc8f8a8a5c'
SELECTED_SHA='7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b'
BRANCHES=((1,-1),(1,1),(2,-1),(2,1))
POINTS=((),)+tuple((x,) for x in BRANCHES)
MODELS=('shared_T','strong_direct_T')
BETA=1.0
UNIT_PRICE=F(1,2000)
PRICE=float(UNIT_PRICE)
EMIT_UNITS=9
REFINE_UNITS=18
T_UNITS=1
EXTRA_ROOT_FEE_WORD='3f589374bc6a7efa'
GAIN_MARGIN=F(1,1<<24)
LP_METHOD='highs-ds'
LP_OPTIONS={'presolve':True,'time_limit':10.0,'maxiter':10000,
 'dual_feasibility_tolerance':1e-9,'primal_feasibility_tolerance':1e-9}
RESOURCES={'normal_seconds':300,'child_wait_seconds':240,'science_seconds':180,
 'cpu_seconds_soft':190,'cpu_seconds_hard':200,'address_space_bytes':2<<30,
 'raw_bytes':768<<20,'archive_bytes':1024<<20,'outer_archive_bytes':2048<<20,
 'minimum_free_disk_bytes':4<<30,'cpu_quota_percent':100,'nice':15,
 'maximum_capture_count':12000,'maximum_frames':16000}
SEMANTIC_COUNTS={'selected_development_rows':2,'original_parameter_words':829287,
 'new_T_words_per_owner':6392,'T_zero_initializations':1,'T_LP_calls':2,
 'LP_variables_each':6393,'LP_inequalities_upper_each':3720,
 'LP_nonzero_entries_upper_each':130200,'text_alignment_calls':12,
 'new_input_bridge_calls':10,'new_initial_calls':10,'new_four_head_calls':10,
 'physical_q_step_calls':128,'old_actor_calls':8,'old_kernel_calls':8,
 'T_forward_calls':22,'complete_generated_bundles':24,'hard_payloads':96,
 'hard_score_rows':24,'target_decode_calls':8,'target_payload_reads':8,
 'compose_calls':24,'serialize_calls':96,'codec_decode_calls':208,
 'original_memory_admit_calls':8,'visible_checks':192,'corruption_checks':24,
 'quality_calls':96,'joint_quality_calls':24,'native_original_callbacks':39,
 'native_LINEARIZE':8,'native_VJP':0,'native_compile':0,
 'new_encoder_calls':0,'new_old_tests':0,'new_FD':0,'new_global_VJP':0}

FEE_CONTRACT={'price_exact':UNIT_PRICE,'T_units_per_terminal_invocation':T_UNITS,
 'static_base_units':6,'dynamic_base_units':7,'emit_units':EMIT_UNITS,
 'refine16_units':REFINE_UNITS,'setup_fee_exact':F(1,1024),
 'visible_sample_copy_price':F(1,1<<24),'extra_root_fee_word':EXTRA_ROOT_FEE_WORD,
 'T_price_kind':'new explicitly declared normative whole-block unit, not measured hardware time',
 'old_price_or_preferences_changed':False,'T_is_free':False,
 'root_fee_applied_once':True,'T_fee_is_inside_each_terminal_before_C0':True,
 'training_DP_LP_cost':'offline; same fixed limits for both proposals; actual work separately retained',
 'same_budget_means':'same upper resource vector; Direct may stop without spending unused work',
 'new_hardware_tariff_calibration_claimed':False}
