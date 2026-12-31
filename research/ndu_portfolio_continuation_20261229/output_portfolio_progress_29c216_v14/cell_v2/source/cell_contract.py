"""Fixed input and registry; no graph, root or experiment on import."""
from fractions import Fraction as F
import hashlib
import json

INPUT_BYTES = 2247
INPUT_SHA = "af0e1848d292e84c554cc5dcf543ce35b22eb3350814cd8ad1075ccb2d4d1059"
OPERATOR = "ndu.q4.Gplus.duration-compute.gamma1.fixed-mu.v1"
TASK = "ndu-continuous-cell-reference-29c21622-v1"
PARENT_MF = "27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98"
THEOREM = "233c506445b03badd880f3fa6dd1bbfbb29b7ac99ee802ea08f6024efc009831"
L = (F(8334409,163840000),F(3214409,81920000),F(12974409,163840000))
THETA = ((F(-1),F(1)),)*3
EPS = F(1,1000)
INITIAL_LOWER = F(-86,125)
FILE_CAP = 32 << 20
TOTAL_CAP = 512 << 20
MAX_FILES = 256
KINDS = ("GRAPH","CHARGES","OPTIMAL","SELECTED_OWN","DECOMPOSITION")


def pin(raw):
    if type(raw) is not bytes: raise TypeError("Original bytes")
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def strict_json(raw, cap=FILE_CAP):
    if type(raw) is not bytes or len(raw)>cap: raise ValueError("Complete bounded JSON")
    def pairs(items):
        out={}
        for k,v in items:
            if type(k) is not str or k in out: raise ValueError("Duplicate key")
            out[k]=v
        return out
    def reject(_): raise ValueError("No float/nonfinite")
    def integer(s):
        if len(s)>20: raise ValueError("Metadata integer cap")
        return int(s)
    return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,
                      parse_float=reject,parse_constant=reject,parse_int=integer)


def input_original(raw):
    if pin(raw)!={"bytes":INPUT_BYTES,"sha256":INPUT_SHA}:
        raise ValueError("One frozen full-domain cell input")
    return strict_json(raw,1<<16)


def point_file(index,kind):
    if type(index) is not int or not 0<=index<9 or kind not in KINDS:
        raise ValueError("Point registry")
    return "points/P%02d.%s.json"%(index,kind)


NEGATIVE_SPECS = (
 ("N01","graph",("nodes","x0/root/reset","b"),"plus_one","EXACT_SAVED_JOIN","x0/root/reset.b"),
 ("N02","graph",("nodes","x0/root","actions",2,"p_jvp",1),"zero4","EXACT_SAVED_JOIN","x0/root.complete_actions"),
 ("N03","optimal",("gamma",),"old_gamma","EXACT_SAVED_JOIN","C000_opt.gamma"),
 ("N04","optimal",("rows","x0/root","actions"),"drop_last","ALL_ACTIONS","x0/root"),
 ("N05","own",("rows","x0/root","actions",2,"child_values",0),"shift_box","EXACT_SAVED_JOIN","C000_own/x0/root::A"),
 ("N06","own",("choices","x0/root"),"bad_label","EXACT_SAVED_JOIN","C000_own.full_policy"),
 ("N07","ledger",("nodes","x0/root","actions","A","time_fee"),"zero","EXACT_SAVED_JOIN","x0/root.complete_ledger"),
 ("N08","bound",("global_L",0),"zero","EXACT_SAVED_JOIN","cell.C000.complete_bound"),
 ("N09","bound",("upper",),"minus_one","EXACT_SAVED_JOIN","cell.C000.complete_bound"),
 ("N10","bound",("own_value",),"shift_box","EXACT_SAVED_JOIN","cell.C000.complete_bound"),
 ("N11","journal",("events",0,"snapshot","coverage"),"empty","EXACT_SAVED_JOIN","journal.full"),
 ("N12","journal",("events",0,"snapshot","global_upper"),"minus_one","EXACT_SAVED_JOIN","journal.full"),
 ("N13","journal",("events",),"drop_last","EXACT_SAVED_JOIN","journal.full"),
 ("N14","summary",("continuous_epsilon_certified",),"toggle","EXACT_SAVED_JOIN","summary.full"),
 ("N15","summary",("remaining_gap",),"minus_one","EXACT_SAVED_JOIN","summary.full"),
 ("N16","summary",("global_L",2),"zero","EXACT_SAVED_JOIN","summary.full"),
)
