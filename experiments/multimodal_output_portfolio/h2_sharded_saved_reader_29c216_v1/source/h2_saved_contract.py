"""One fixed saved H2 run; no model, target or numerical-kernel entry point."""
PROFILE = 'ndu.H2.sharded-saved-readback.v1'
PRODUCER_SHA = '63655600cbde49eb77501c241a1fb0d355ff549d0c9678634b17171001ee23dc'
RUN_ID = '73bd726ae04492765726ad6c48f114be50d2f775536490ff7c90eb867dd8cf7a'
OLD_JOB = '1a2ba68ebc1-49c7-29a2'
OLD_ROOT = '/home/qian-qi/work/ndu-controlled-generation-h2-29c21622-v3r1'
OLD_SOURCE = OLD_ROOT + '/source_package'
MATH_ROOT = OLD_ROOT + '/first_vector_qualification_v3r1/math'
NEW_ROOT = '/home/qian-qi/work/ndu-h2-sharded-saved-readback-29c21622-v1'
INDEX_PIN = {'bytes': 59241043, 'sha256': 'a291b22a751d57c3f4aa080643170cf3e57defaaab2d90782020dcce3aa36b41'}
ACTUAL_COUNTS = {'logical_captures': 47363, 'files_before_index': 195073,
                'disk_bytes_before_index': 2538887203, 'raw_unique_bytes': 11910106725}
CASES = ('center', 'generator_plus', 'generator_minus', 'control_plus', 'control_minus')
WORK = ('input','initial','readout','head4','actor','kernel','q_step','actuator',
        'scalar_multiply','scalar_add','tanh','sigmoid','critic','routing_policy',
        'serialize','decode','visible_check','compose')
STATE_KEYS = ('boundary', 'active', 'age', 'escape')
STATE_SHAPES = ((1,8), (1,8,40), (1,8,8), (1,8))
MODAL_SHAPES = ((64,257),(3072,),(16000,),(12288,))
PROBE_DEFINITION = {'schema':'ndu.H2.target-free-probe.v1',
    'text':'mean tanh(logit33) on fixed four editable positions',
    'numeric':'mean current output on the original actuator selected positions for I/A/V',
    'formula':'1/2+(text+image+audio+video)/16','range':['1/4','3/4'],
    'targets':False,'hard_quality':False,'hard_lower_bound':False,'trained':False}
SOURCE_CAP = 8 << 20
INDEX_CAP = 128 << 20
FILE_CAP = 128 << 20
BLOB_CAP = 32 << 20
RAW_CAP = 48 << 30
TREE_CAP = 12 << 30
MAX_FILES = 240000
MAX_ENTRIES = 60000
CACHE_CAP = 128 << 20
PLAN_CAP = 64 << 20
ROW_CAP = 8 << 20
LOG_CAP = 64 << 20
OUTPUT_CAP = 128 << 20
ZIP_CAP = 160 << 20
GLOBAL_OUTPUT_CAP = 4 << 30
SHARD_LIMITS = {
    'cas': {'files': 2048, 'raw_bytes': 512 << 20, 'compressed_bytes': 128 << 20},
    'graph': {'files': 1024, 'nodes': 8000000, 'visits': 128000000,
              'node_bytes': 512 << 20, 'word_bytes': 512 << 20},
    'comparison': {'files': 2048, 'bytes': 64 << 20},
}
# The oversized-single-graph rule never changes the original graph limits.
# A graph is indivisible; a single legal graph may exceed the scheduling target.
RESOURCE = {
    'plan': {'work_wall':300, 'close_wall':60, 'cpu':[240,270], 'as_bytes':2 << 30},
    'cas': {'work_wall':300, 'close_wall':60, 'cpu':[240,270], 'as_bytes':2 << 30},
    'graph': {'work_wall':600, 'close_wall':60, 'cpu':[540,570], 'as_bytes':2 << 30},
    'comparison': {'work_wall':300, 'close_wall':60, 'cpu':[240,270], 'as_bytes':2 << 30},
    'join': {'work_wall':600, 'close_wall':60, 'cpu':[540,570], 'as_bytes':2 << 30},
}
MAX_TASKS = 8192
COMPLETED_REPORT_BYTES_CAP = 2 << 30
NO_RETRY = True


def paths():
    first = tuple(((m,s),) for m in range(4) for s in (-1,1))
    return ((),) + first + tuple(p+((m,s),) for p in first for m in range(4) for s in (-1,1))


def path_key(p):
    return 'root' if not p else '_'.join('m%d%s' % (m, 'n' if s < 0 else 'p') for m,s in p)


def expected_counts(c):
    matrix = {'inputs':65, 'checkpoint':61}
    for case in CASES:
        for row in (0,1): matrix[case+'_row%d'%row] = 2611 if case == 'center' else 1662
    commands = {'HELLO':1, 'LINEARIZE':360, 'VJP':72, 'QUIT':1}
    ops = {k:v for k,v in c['native_operations'].items() if k != 'native_stderr'}
    terminal = c['native_terminal'] or {}
    return {
        'exact_recorder_matrix': c['recorder_by_phase'] == {k:{'request':v,'return':v} for k,v in matrix.items()},
        'fresh_native_matrix': c['native_commands'] == c['native_returns'] == commands,
        'native_callbacks_excluding_stderr': ops == {'native_worker_start':2,'native_numeric':868,
            'native_c0_scalar':720,'native_c0_reverse':144,'native_worker_terminal':1},
        'native_successful_terminal': terminal.get('exit_code') == 0 and terminal.get('failed') is False
            and terminal.get('terminated_on_failure') is False and terminal.get('commands') == 434
            and terminal.get('contexts') == 360 and terminal.get('stdout_tail_hex') == ''
            and terminal.get('stdout_bytes') == c['native_wire_bytes_returned']
            and c['native_start_phases'] == ['request','returned'],
        'complete_terminal_provider': c['terminal_provider_returns'] == 730,
        'all_normalized_CE_two_returns': c['raw_CE_returns'] == 192,
        'all_center_hard_outputs': c['hard_bundles'] == 146 and c['hard_payloads'] == 584,
    }
