"""Predeclared layout for an all-native accepted finite-episode update."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eligibility_v1'))
from contract import *

UPDATE_PROFILE='hcsn-last-drive-time-native-update-q40-v1'
UPDATE_VERSION=4
NEW_PARAMETERS=CREDIT_OUTPUT_WORDS
NEW_STATE=NEW_PARAMETERS+PARAMETERS
NEW_ELIGIBILITY=NEW_STATE+STATE_WORDS
NEW_LOSS=NEW_ELIGIBILITY+ELIGIBILITY
CHANGED_COORDINATES=NEW_LOSS+1
UPDATE_OUTPUT_WORDS=CHANGED_COORDINATES+1
UPDATE_WORK_WORDS=UPDATE_OUTPUT_WORDS
MINIMUM_DECREASE_UNITS=32
CANDIDATE_RATES=(0,Q//64,Q//16,Q//4,Q)
SELECT_RATE_ORDER=(Q,Q//4,Q//16,Q//64)

def credit_input_words(n):return targets_input_start(n)+n*HEADS
def update_input_words(n):return credit_input_words(n)+1
