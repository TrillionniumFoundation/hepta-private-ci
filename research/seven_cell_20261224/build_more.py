"""Build one additional group with the same pinned Hepta toolchain as build_hia.py."""
import json
from pathlib import Path
import sys

import build_hia

SETS = {"evidence":("evidence_tick","evidence_verdict"),"fund":("fund_step",),
        "trace":("trace_add","trace_mix"),"merge":("trace_merge",),"branch":("branch_vote",),"leaf":("leaf_update",),
        "room":("room_risk","room_choice"),"fold":("site_fold","site_mac"),
        "linear":("linear_add","linear_close"),
        "decay":("decay_update","decay_term","decay_sum","decay_vote"),
        "niche":("niche_kt","niche_gate"),"allocation":("niche_min",),
        "word":("niche_word",),"lag":("lag_code","lag_shrink"),"crossing":("cross_bin",),
        "cohort":("cohort_rate",),"prefix":("prefix_clip",),"batch":("batch_expand",),"task_pair":("task_pair",),
        "repeat":("repeat_vote",),"history":("list_state",),
        "payoff":("payoff_range",),"distance":("pair_distance",)}

if __name__=="__main__":
    build_hia.MODULES = {k:"roles/"+k+".hepta" for k in SETS[sys.argv[1]]}
    print(json.dumps(build_hia.build(*[Path(p).resolve() for p in sys.argv[2:]]),
                     indent=2,sort_keys=True))
