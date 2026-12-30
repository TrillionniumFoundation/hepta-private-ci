"""Draft three-share actual-forward profile; not an execution admission."""
from fractions import Fraction as F
import jw_contract as Parent

PROFILE = 'ndu.fixed-W.dynamic-exposure.TAIV.sparse-two-flow.v1'
PARENT_MANIFEST_SHA256 = '3e1b9d6a1e04d6ee8dcd72ab1a7987330feb2d93f27dd3274de49469cbc13707'
SHARE_IDS = ('U', 'TA', 'IV')
SHARES = {'U': (F(1, 4),) * 4, 'TA': (F(1, 2), F(1, 2), F(0), F(0)),
          'IV': (F(0), F(0), F(1, 2), F(1, 2))}
ACTION_TIE = ('stop', 'flow:U', 'flow:TA', 'flow:IV', 'reset')
EXTERNAL_MU = (F(1, 2), F(1, 2))
K, CASH_CAP, P = Parent.K, Parent.CASH_CAP, Parent.P
FLOW_H, FLOW_BETA, ALPHA = F(1, 4), F(1, 2), F(5, 4)
INITIAL_H, INITIAL_BETA = F(1, 2), F(1, 4)
MASK, MODES, GAINS, DURATION = 15, (0, 2, 1, 3), (0.0625, 0.1875, 0.125, 0.4375), 1.0
ATOMS = tuple(tuple(2 * ((b >> (3 - j)) & 1) - 1 for j in range(4)) for b in range(16))
SECOND_LAYER_ATOMS = (0, 15)
ACTION_RESTRICTION = 'root-U-flow; second-share-or-reset-only-after-first-atom-0-or-15; no-root-reset'
STATE_NAMES = ('boundary', 'active', 'age', 'escape')
STATE_SHAPES = ((1, 8), (1, 8, 40), (1, 8, 8), (1, 8))
RAW_SHAPES = ((64, 257), (3072,), (16000,), (12288,))
TICKS, HORIZON, RESET_LIMIT = 16, 2, 1
ROWS, ENDPOINTS = 2, ('current',)
MAX_ROW_NODES, MAX_SIGNAL_PARENTS, MAX_FLOW_ACTIONS = 211, 5, 13
MAX_ROW_BRANCHES, MAX_ROW_RESETS = 208, 2
# The unchanged prefix and old 80 branches fit 2304; each of 128 extra branches
# adds four drives, one mix, sixteen steps, one rollout, readout and head = 24.
MAX_RECORD_CALLS_PER_ROW = 2304 + (208 - 80) * 24
JOINT_REVERSE_ALLOWED = False
WEIGHT_PROPOSALS_ALLOWED = False


def need(ok, message):
    if not ok:
        raise ValueError(message)


def share(share_id):
    need(type(share_id) is str and share_id in SHARE_IDS, 'Exactly U/TA/IV, no adaptive new candidate')
    return SHARES[share_id]


def row_phase(endpoint, row, suffix):
    import re
    need(endpoint == 'current' and type(row) is int and row in (0, 1), 'One fixed owner and two requests')
    phase = 'ds_current_r%d_%s' % (row, suffix)
    need(re.fullmatch('[a-z0-9_]{1,64}', phase) is not None, 'Original phase ABI')
    return phase
