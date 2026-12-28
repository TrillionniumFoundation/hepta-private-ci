"""Frozen continuous last-layer drive/time credit contract, before measurement."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from profile import *

CREDIT_PROFILE = 'hcsn-last-drive-time-continuous-credit-q40-v1'
CREDIT_VERSION = 3
FEATURES = D + 1
PER_FAMILY = D * FEATURES
TRAINABLE = 2 * PER_FAMILY
ELIGIBILITY = 2 * TRAINABLE
GRAD_START = OUTPUT_WORDS
ELIG_START = GRAD_START + TRAINABLE
LOSS_AT = ELIG_START + ELIGIBILITY
CREDIT_OUTPUT_WORDS = LOSS_AT + 1
ADJOINT = CREDIT_OUTPUT_WORDS
HEAD_ERROR = ADJOINT + D
HIDDEN_ADJOINT = HEAD_ERROR + HEADS
DERIVATIVES = HIDDEN_ADJOINT + D
CREDIT_WORK_WORDS = DERIVATIVES + 4 * D
ELIG_BOUND = 4096 * Q
ADJOINT_BOUND = 16 * Q
PARTIAL_BOUND = 32 * Q
GRAD_ABSOLUTE_TARGET = 2e-6
GRAD_RELATIVE_TARGET = 2e-4
FD_STEPS = (1e-3, 3e-4, 1e-4)


def eligibility_input_start(n):return EVENT_START+n*ROW_WORDS

def targets_input_start(n):return eligibility_input_start(n)+ELIGIBILITY
