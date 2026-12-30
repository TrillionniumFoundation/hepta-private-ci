"""One saved DS graph, fixed external measure, bounded new policy witnesses."""
from fractions import Fraction as F

PROFILE = 'ndu.shared-actor.finite-witness-path.v1'
KEY = 'ndu-shared-actor-witness-29c21622-v1'
PARENT_MF = 'bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758'
PARENT_ZIP = {'bytes': 8319381, 'sha256': 'c0d1c322a69952b826dec3baa3602cb4739cbd4f363fbf71b43a428bc5c43e8f'}
PARENT_PROFILE = 'ndu.fixed-W.dynamic-exposure.TAIV.sparse-two-flow.v1'
PARENT_KEY = 'ndu-fixed-w-dynamic-exposure-29c21622-v1'
PARENT_ROOT = '/home/qian-qi/HeptaRuntimeTasks/' + PARENT_KEY
PARENT_SOURCE = PARENT_ROOT + '/source_package'
PARENT_OUTPUT = PARENT_ROOT + '/first_fixed_w_dynamic_v1'
PARENT_READER_OUTPUT = PARENT_ROOT + '/first_saved_v1'
FIXED_W = {'bytes': 1572864, 'sha256': '3b564a94559705ba73e4e11808e0d4658b21283893f169d9994446e1849d470b'}
FIXED_HEAD_SHA = '5eeea514760cff24309f93af68295c206f88c897e8f1cb7cd195df3f9a47aae9'
GATE_SHA = '846e5ce819e374c885cea81538affcc3cb4939eb9818d09c3c89f6380710b347'
P, CASH, GAMMA = F(1, 2000), F(1, 16), F(4, 5)
K, GRID, PMIN = (F(-1, 16), F(1)), 1 << 72, F(1171, 268435456)
SHARES = ('U', 'TA', 'IV')
ACTIONS = ('stop', 'flow:U', 'flow:TA', 'flow:IV', 'reset')
TABLES = ('baseline', 'proposal', 'optimal')
FEATURES = ('constant', 'flows_over_two', 'resets_left', 'cash_over_cap',
            'entry_paid', 'physical_ticks_over_32', 'first_atom_zero',
            'first_atom_fifteen', 'last_transition_reset')
ROOT_FLAGS = (
    'complete_bfd325_source_and_successful_producer_qualified',
    'complete_bfd325_independent_saved_reader_actual_qualified',
    'same_fixed_W_targets_fees_and_all_legal_saved_nodes_qualified',
    'two_original_parts_and_source_before_after_qualified',
    'new_extraction_source_and_no_new_model_calls_reviewed',
)
PREREQUISITES = ('producer_normal', 'producer_result', 'producer_receipt',
    'independent_reader_result', 'root_actual_admission', 'visible_feature_contract',
    'actor_source_and_parameter_manifest', 'actor_inference_saved_records')
LIMITS = {
    'extract': {'work': 900, 'close': 120, 'cpu_soft': 240, 'cpu_hard': 300,
                'address_space': 2 << 30, 'output_bytes': 128 << 20, 'files': 128},
    'actor': {'work': 30, 'close': 15, 'cpu_soft': 20, 'cpu_hard': 30,
              'address_space': 512 << 20, 'output_bytes': 16 << 20, 'files': 32},
    'witness': {'work': 120, 'close': 30, 'cpu_soft': 90, 'cpu_hard': 120,
                'address_space': 512 << 20, 'output_bytes': 128 << 20, 'files': 128},
    'route': {'work': 60, 'close': 30, 'cpu_soft': 45, 'cpu_hard': 60,
              'address_space': 512 << 20, 'output_bytes': 16 << 20, 'files': 32},
}

