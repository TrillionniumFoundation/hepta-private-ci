"""Saved-only DS literals; no producer import or inherited profile override."""
PROFILE = 'ndu.fixed-W.dynamic-exposure.TAIV.sparse-two-flow.v1'
ORDINARY_PROFILE = 'ndu.ordinary-hard-J.shared-W.fixed-accepted-head.v1'
READBACK_RETENTION_SCHEMA = 'ndu.ordinary-hard-J.complete-readback-original.v1'
KEY = 'ndu-fixed-w-dynamic-exposure-29c21622-v1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
OUTPUT_ROOT = ROOT + '/first_fixed_w_dynamic_v1'
MAX_CAPTURES = 262144
MAX_INPUT_FILES = 900256
MAX_UNIQUE_CANDIDATES = 1696
RAW_CAP = 44 << 30
FILE_CAP = 256 << 20
EVIDENCE_CAP = 48 << 30
STENCIL_NODE_CAP = 128 << 20
SKELETON_NODE_CAP = 32 << 30
ROW_CALL_CAP = 5376
CODEC_CALL_CAP = 12288
LEDGER_FAILURE_ROW_CAP = 12289

# Successful evidence has exactly these three complete, separately saved reads.
# The final prefix name is an original ow_experiment.read_prefix argument;
# it is deliberately not inferred as an ordinary current/trial endpoint.
PREFIXES = {
    'ds.pre_target_readback': {
        'phase': 'ds_current_sealed', 'tag': 'dynamic:current',
        'name': 'DYNAMIC_PRE_TARGET_FULL_READBACK.current.json', 'kind': 'dynamic'},
    'hq.hard.pre_target_complete_readback': {
        'phase': 'current_closed', 'tag': 'pretarget:current',
        'name': 'PRE_TARGET_FULL_READBACK.current.json', 'kind': 'ordinary'},
    'ow.complete_prefix_readback': {
        'phase': 'fixed_w_dynamic_prefix_complete', 'tag': 'prefix:fixed_w_dynamic',
        'name': 'PREFIX_FULL_READBACK.fixed_w_dynamic.json', 'kind': 'final'},
}
