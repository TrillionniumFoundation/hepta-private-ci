"""New conditional derivative boundary; no runtime admission is encoded here."""
from fractions import Fraction as F

PROFILE = 'ndu.dynamic-share.real-conditional-gradient.v1'
SEED_SCHEMA = PROFILE+'.mixed-projection-seed'
DS_MF = 'bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758'
JOINT_MF = '8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486'
VALIDATION_MF = 'd2bece59af5ee9ffa58d9661a88a9f7b9af2dc83c8353616a2b50d3e59fbabe2'
ROOT_FORWARD_MF = '217adea49c0e4a16f896bcb8791b58695735ba8385982d85d0069579dedd10b1'
FRESH_GRADIENT_SOURCE_MANIFEST = None
LAW_MF = '39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467'
LAW_TO_PROJECT = (0, 2, 1, 3)
K = (F(-1, 16), F(1))
H, BETA, GAMMA = F(1, 4), F(1, 2), F(4, 5)
INITIAL_H, INITIAL_BETA = F(1, 2), F(1, 4)
MU = (F(1, 2), F(1, 2))
MAX_NODES, MAX_EDGES, MAX_LAWS = 425, 6800, 11
MAX_RISK_NODES = 11
MAX_SELECTED_FLOWS_PER_ROW, MAX_SELECTED_EDGES_PER_ROW = 3, 48
MAX_SHARED_DIRECTIONS = 4
PAIR_INDICES = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
PAIR_COEFFICIENTS = (F(-1, 2),) + (F(-1, 16),) * 5
STATE_NAMES = ('boundary', 'active', 'age', 'escape')
STATE_SHAPES = ((1, 8), (1, 8, 40), (1, 8, 8), (1, 8))
FIXED_HARD_POLICY_CLOCK_COEFFICIENTS = True
CONTINUATION_SHARES = {'U':(F(1,4),)*4,'TA':(F(1,2),F(1,2),F(0),F(0)),
                       'IV':(F(0),F(0),F(1,2),F(1,2))}


def need(ok, message):
    if not ok:
        raise ValueError(message)
