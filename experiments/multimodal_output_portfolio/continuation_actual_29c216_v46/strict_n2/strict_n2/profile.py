"""New explicit finite-N2 value problem; not a historical producer profile."""
SCHEMA = 'ndu.finite-n2.saved-digital-real-interval.v1'
Q = 192
EXP_TERMS = 128
EXP_SQUARINGS = 6
LOG_TERMS = 128
ROOT_STEPS = 194
INTEGER_BITS = 4096
ENDPOINT_BITS = 384
MAX_OPS = 20_000_000
EXPECTED = {
    'exp_intervals': 17180, 'exp_points': 34360,
    'log_intervals': 276, 'log_points': 552, 'ln2_series': 1,
    'cubic_intervals': 8, 'cubic_endpoint_steps': 3104,
    'endpoint_rows': 2, 'endpoint_contexts': 6, 'endpoint_C0': 8,
    'ce_cells': 138, 'terminal_nodes': 18,
}
INPUT_CAP = 4 * 1024**2
RECORD_CAP = 2 * 1024**2
TOTAL_RECORD_CAP = 320 * 1024**2
MAX_RECORDS = 300
COLUMNS = ('J_raw', 'J_normalized', 'H_T', 'H_I', 'H_A', 'H_V')
NODE_KEYS = ('stop', 'paid:0:-', 'paid:0:+', 'paid:1:-', 'paid:1:+',
             'paid:2:-', 'paid:2:+', 'paid:3:-', 'paid:3:+')

