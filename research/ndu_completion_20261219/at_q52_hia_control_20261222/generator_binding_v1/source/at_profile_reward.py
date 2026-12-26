"""One certified common cost factor after complete, exact keep/omit word checks.

No model call; no new per-leaf exp and no new log. Physical controller/loading
fees remain unknown. Old leaf rewards and original artifacts are not changed.
"""
from canonical_reward_math import (PROFILE as REWARD_PROFILE, D, FEE_NUMERATOR,
    FEE_DENOMINATOR, Account, need, new_work, ratio_record, interval_record, ceil_div)
