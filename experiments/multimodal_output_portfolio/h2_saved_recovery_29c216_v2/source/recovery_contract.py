"""Explicit saved-byte recovery; the original R1 contract is not rewritten."""
import h2_saved_contract as OLD

PROFILE = 'ndu.H2.saved-recovery.v2'
ROOT = '/home/qian-qi/work/ndu-h2-saved-recovery-29c21622-v2'
SOURCE_ROOT = ROOT + '/source_package'
OUTPUT_ROOT = ROOT + '/first_recovery_v2'
OLD_SOURCE_ROOT = OLD.NEW_ROOT + '/source_package'
OLD_SOURCE_SHA = '833bed02e1341559eb01212dff579dc26f002c0c471fa947ca1f747046581d57'
OLD_BINDING_PATH = OLD.NEW_ROOT + '/ROOT_BINDING.json'
OLD_BINDING_SHA = '50d888c1d45888ef7f1d46b9f3b691c0859e4086f2ecbdf9ebd280bf89a5ea86'
PLAN_PATH = OLD.NEW_ROOT + '/first_saved_readback_v1r1/plan/PLAN.json'
PLAN_PIN = {'bytes':191324,'sha256':'12598b08f932a793dbe0cb43d2e9510db9aa3ba3e149f60549189698ab4785d3'}
INTERRUPTED_ID = 'cas_00030'
INTERRUPTED_JOB = '1a2bb76686d-49c7-4e88'
INTERRUPTED_KEY = 'ndu-h2-saved-cas_00030-29c21622-v1r1'
REUSED_IDS = tuple('cas_%05d' % i for i in range(30))
FRESH_IDS = (tuple('cas_%05d' % i for i in range(30,72)) +
             tuple('graph_%05d' % i for i in range(87)) + ('comparison_00000',))
ALL_IDS = REUSED_IDS + FRESH_IDS
MAX_PARALLEL = 1
STREAM_BYTES = 65536
GRAPH_CACHE_BYTES = 16 << 20
# Failure ceilings, not measured memory requirements or memory reservations.
RESOURCE = {
    'cas': {'work_wall':300,'close_wall':60,'cpu':[240,270],'as_bytes':1 << 30},
    'graph': {'work_wall':600,'close_wall':60,'cpu':[540,570],'as_bytes':2 << 30},
    'comparison': {'work_wall':300,'close_wall':60,'cpu':[240,270],'as_bytes':1 << 30},
    'join': {'work_wall':600,'close_wall':60,'cpu':[540,570],'as_bytes':2 << 30},
}
RESOURCE_GATE = {
    'host':'rog', 'additional_available_bytes':1 << 30,
    'full_psi_avg10_max':'1.00', 'full_psi_avg60_max':'1.00',
    'sample':'one local /proc observation immediately before evidence access',
    'memory_reservation':False, 'no_guarantee_against_external_oomd':True,
    'root_explicit_launch_after_live_admission_required':True,
    'page_cache_advice':'none; no host setting or shared-cache eviction',
}
NEW_SCHEMA = {
    'binding':'ndu.H2.saved-recovery-binding.v2',
    'completions':'ndu.H2.hybrid-saved-completions.v2',
    'result':'ndu.H2.hybrid-saved-proof.v2',
}


def lineage(task_id):
    if task_id in REUSED_IDS:return 'original_normal_complete'
    if task_id == INTERRUPTED_ID:return 'independent_recovery_of_interrupted_saved_slice'
    if task_id in FRESH_IDS:return 'new_consumer_first_saved_slice_read'
    raise ValueError('Not a fixed original task')
