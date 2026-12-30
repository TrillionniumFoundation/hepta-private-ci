"""Registered fixed-W finite shared-policy learning; no live DS calls."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'dependencies/witness_path'
PROFILE = 'ndu.fixed-W.shared-actor.finite-training.v1'
KEY = 'ndu-fixed-W-shared-actor-training-29c21622-v1'
TASK_ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + KEY
TASK_SOURCE = TASK_ROOT + '/source_package'
OUTPUTS = {'train':TASK_ROOT+'/first_train_v1','saved':TASK_ROOT+'/first_saved_v1'}
WITNESS_MF = '7787a9b660d7d01c85673dbaebcf7caa72928fb5a76335390b0f8ca5b4e7016c'
DS_MF = 'bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758'
GATE_SHA = '846e5ce819e374c885cea81538affcc3cb4939eb9818d09c3c89f6380710b347'
ACTIONS = ('stop','flow:U','flow:TA','flow:IV','reset')
STEPS, CANDIDATES, EVALUATIONS = 16, 32, 33
STEP_SIZES = (1,2)
FLAGS = ('exact_DS_and_7787_extraction_success_reviewed',
    'fixed_graph_mu_owner_and_offline_teacher_scope_reviewed',
    'new_training_source_and_all_32_candidate_retention_reviewed',
    'ordinary_J_not_redefined_and_not_joint_W_training_reviewed',
    'finite_parent_child_CPU_memory_storage_and_close_reviewed')
LIMITS = {
 'train': {'work':1800,'close':120,'cpu_soft':600,'cpu_hard':660,
           'address_space':768<<20,'output_bytes':4<<30,'files':1024,'free':8<<30},
 'saved': {'work':1800,'close':120,'cpu_soft':600,'cpu_hard':660,
           'address_space':768<<20,'output_bytes':2<<30,'files':512,'free':3<<30}}
GATE_FILE_CAP = 16<<20
GATE_TIMEOUT = 155

