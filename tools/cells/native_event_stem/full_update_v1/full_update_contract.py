"""Premeasurement contract for constrained full-gradient native updates."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'full_credit_v1'))
from full_contract import *

FULL_UPDATE_PROFILE='hcsn-all-admissible-parameters-native-update-q40-v1'
FULL_UPDATE_VERSION=6
NEW_PARAMETERS=FULL_OUTPUT_WORDS
NEW_STATE=NEW_PARAMETERS+PARAMETERS
NEW_LOSS=NEW_STATE+STATE_WORDS
CHANGED_COORDINATES=NEW_LOSS+1
FULL_UPDATE_OUTPUT_WORDS=CHANGED_COORDINATES+1
CHANGED_SCRATCH=DY
MINIMUM_DECREASE_UNITS=32
CANDIDATE_RATES=(0,Q//4096,Q//1024,Q//256,Q//64,Q//16,Q//4,Q)
SELECT_RATE_ORDER=tuple(reversed(CANDIDATE_RATES[1:]))
ALLOWED_BIASES=frozenset(f'layer{i}.{kind}.bias' for i in range(L)
                        for kind in ('drive','time','gate'))

def active_blocks():
    return {name:spec for name,spec in parameter_blocks().items()
            if not name.endswith('.bias') or name in ALLOWED_BIASES}

def frozen_blocks():
    return {name:spec for name,spec in parameter_blocks().items()
            if name.endswith('.bias') and name not in ALLOWED_BIASES}

def active_indices():
    return tuple(i for spec in active_blocks().values()
                 for i in range(spec['start'],spec['start']+spec['words']))

def full_update_input_words(n):return full_input_words(n)+1

WRITABLE_PARAMETERS=sum(x['words'] for x in active_blocks().values())
FROZEN_PARAMETERS=sum(x['words'] for x in frozen_blocks().values())
FULL_UPDATE_PEAK_OWNED_BYTES=2*FULL_WORK_WORDS*8+full_input_words(MAX_EVENTS)*8
assert (WRITABLE_PARAMETERS,FROZEN_PARAMETERS,len(active_blocks()),len(frozen_blocks()))==(36992,220,22,10)
assert FULL_UPDATE_OUTPUT_WORDS==118147 and FULL_UPDATE_OUTPUT_WORDS*8==945176
assert full_update_input_words(MAX_EVENTS)*8==307624
assert FULL_UPDATE_PEAK_OWNED_BYTES==1611184
