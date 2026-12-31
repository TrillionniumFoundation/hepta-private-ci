"""Frozen finite body poll. Constants define a new task, not an old-menu rewrite."""
from fractions import Fraction as F

SCHEMA = 'hepta.native_body.endpoint_poll.v1'
GROUPS = (
    ('input_projection', 0, 20), ('drive_bias', 20, 28),
    ('raw_positive_gains', 28, 44), ('self_feedback', 44, 52),
    ('lower_to_upper', 52, 68), ('initial_boundary_logits', 68, 76),
)
IDS = ('dev_0000_a', 'dev_1494_a', 'dev_0000_b', 'dev_1494_b',
       'teacher_input_0', 'teacher_input_1')
TICKS = (80, 80, 80, 80, 16, 16)
PAYOFF = (F(0), F(-1, 2), F(-1, 2), F(-1))
WEIGHTS = (F(1, 6),) * 6
BETA, DELTA, COST = F(1, 8), F(1), F(0)
STEPS = ((F(1, 64), '3f90000000000000'), (F(1, 256), '3f70000000000000'))
# Fixed order: direction 0/1; step 1/64 then 1/256; sign + then -.
POLL = tuple((direction, step_index, sign)
             for direction in (0, 1) for step_index in (0, 1) for sign in (1, -1))
INPUT_PINS = {
    'BASE_AFTER.hcsnq': (1526, '1f87cab3767633a8507537cd05d489c1585b2b9bdfded8023daf748b2ee6fc42'),
    'FIXED_INPUTS.bin': (14112, '25d780570c0b6ddf772a8341b6fec57b8953a03856bf6c26d6f122b774431268'),
    'BASE_CAPTURE.original.json': (40226, '01728afc43a048dda25a75d6e3ebecebd4cb23af2ad9b1f6c00f03c44b57c959'),
    'native_capture': (1312880, '24552ebf6560f165369acdf05eda340c7fe446a9d39072e5dd9a5264b54dbd02'),
}
MAX_SECONDS = 180
NATIVE_SECONDS = 10
FILE_LIMIT = 4 << 20
NATIVE_FILE_LIMIT = 128 << 10
ORDINARY_BYTES = 24 << 20
FINAL_BYTES = 2 << 20
RESULT_BYTES = 1536 << 10
FINAL_RECEIPT_BYTES = 448 << 10
STDOUT_BYTES = 64 << 10
RATIONAL_BITS = 65536


def direction(coordinate, which):
    if type(coordinate) is not int or not 0 <= coordinate < 76 or which not in (0, 1):
        raise ValueError('fixed body coordinate/direction')
    return 1 if ((coordinate >> which) & 1) == 0 else -1

