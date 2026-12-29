"""Preregistered finite-window continuous reverse adjoint, with canonical gradients."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from profile import *

FULL_PROFILE='hcsn-all-parameters-continuous-bptt-q40-v1'
HEAD_SLICE_PROFILE='hcsn-heads-native-gradient-slice-q40-v1'
FULL_VERSION=5
FULL_GRAD_START=OUTPUT_WORDS
INITIAL_ADJOINT_START=FULL_GRAD_START+PARAMETERS
INPUT_ADJOINT_START=INITIAL_ADJOINT_START+STATE_WORDS
FULL_LOSS_AT=INPUT_ADJOINT_START+MAX_EVENTS*INPUT
FULL_OUTPUT_WORDS=FULL_LOSS_AT+1
DY=FULL_OUTPUT_WORDS
OUT_ADJOINT=DY+D
MIX_ADJOINT=OUT_ADJOINT+D
DRIVE_ADJOINT=MIX_ADJOINT+D
TIME_ADJOINT=DRIVE_ADJOINT+D
GATE_ADJOINT=TIME_ADJOINT+D
NORMAL_ADJOINT=GATE_ADJOINT+D
LAYER_INPUT=NORMAL_ADJOINT+D
FULL_PARTIALS=LAYER_INPUT+D
FULL_HEAD_ERROR=FULL_PARTIALS+4*D
FULL_WORK_WORDS=FULL_HEAD_ERROR+HEADS
ADJOINT_LIMIT=4096*Q
GRADIENT_LIMIT=65536*Q
PRIMAL_VECTOR_LIMIT=16*Q
HEAD_ERROR_LIMIT=64*Q
FULL_GRAD_ABS=2e-6
FULL_GRAD_REL=2e-4
BLOCK_REL_L2=1e-3
NONTRIVIAL_BLOCK_NORM=1e-10
FD_ORDINARY_STEPS=(1e-3,3e-4,1e-4)
FD_LOW_RMS_STEPS=(1e-5,3e-6,1e-6)
FD_FINE_ABS=2e-9
FD_LOW_RMS_FINE_ABS=2e-8
FD_FINE_REL=2e-4

def full_targets_start(n):return EVENT_START+n*ROW_WORDS
def full_input_words(n):return full_targets_start(n)+n*HEADS
def parameter_blocks():
    return {name:{'start':at-PARAM_START,'words':rows*cols,'rows':rows,'cols':cols}
            for name,(at,rows,cols) in layout().items()}
