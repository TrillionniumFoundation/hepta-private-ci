"""Private summary sensitivity only. No proposal content, execution or user data."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
PRIMARY = "guard_recent_primary"
PLAN = "89960e0591284126e8004c0ebf5253108d04cd51"
SOURCE = "659d9a573ddd5272ece8d001d03793dd2891b8bd"
PINS = {
    "PLAN.md":"55fbca9141fe57714ff0bb726856738c12f326a115312c56f7509686f630b1ba",
    "../PLAN.md":"bcb005a98465d86f045bb2338a7adb1ce12413efb7ce02914b202b87eb3230e1",
    "../score.py":"0d1fa0da71d823108f427f2ab02d77f117b62e8472ff3527f261fbafefed94d4",
    "../results.json":"0e4949629ee01e66e05397f1cb6aadc6ba98daa087616619d977d061de70f32d",
}
ENGINE = "d8a852d9366ebfd2b163e5597541f5ca9f4181e27aefca87cf953c7a61b767b8"


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def engine(path):
    require(path.is_file() and digest(path)==ENGINE,"unrecognized general calculator")
    module = SimpleNamespace(**run_path(str(path)))
    require(digest(path)==ENGINE,"calculator changed")
    return module


def frozen():
    require(all(digest(HERE/k)==v for k,v in PINS.items()),"private summary drift")
    return json.loads((HERE.parent/"results.json").read_bytes())


def ledger(t,labels):
    keys = ("full","reply","miss","nonempty","wrong_value","missing_value","wrong_method",
            "wrong_keys","extra","complete_extra","incomplete","complete_proposals")
    require(all(type(t[k]) is int and t[k]>=0 for k in keys),"invalid tally")
    true = labels["calls"]
    complete = t["complete_proposals"]
    exact = t["full"]
    nonempty = t["nonempty"]
    extra = t["complete_extra"]
    bad_value = t["wrong_value"]
    wrong = complete-exact
    missing = t["missing_value"]
    imprecise = wrong-extra-bad_value
    # Earlier errors can also be incomplete. A wrong value, in contrast, was checked last.
    method = (max(0,imprecise-t["wrong_keys"]),min(t["wrong_method"],imprecise))
    fields = (imprecise-method[1],imprecise-method[0])
    impossible = t["incomplete"]-(t["extra"]-extra)
    require(true==sum(t[k] for k in ("miss","wrong_method","wrong_keys","missing_value","wrong_value","full"))
            and true+t["extra"]+t["reply"]==24363
            and 0<=nonempty<=min(exact,labels["nonempty"]) and exact-nonempty<=true-labels["nonempty"]
            and extra<=t["extra"] and 0<=imprecise and method[0]<=method[1]
            and missing<=impossible and true==complete-extra+impossible+t["miss"]
            and impossible-missing==t["wrong_method"]+t["wrong_keys"]-imprecise,"contradictory ledger")
    return dict(opportunities=true+t["extra"]+t["reply"],calls=true,complete=complete,exact=exact,
                nonempty_exact=nonempty,empty_exact=exact-nonempty,complete_wrong=wrong,
                complete_extra=extra,complete_true_wrong=wrong-extra,complete_value_error=bad_value,
                complete_method=list(method),complete_key=list(fields),
                ambiguous_complete=imprecise,ambiguous_incomplete=impossible-missing,
                incomplete_extra=t["extra"]-extra,incomplete_true=impossible,
                actual_calls_with_no_complete_option=impossible+t["miss"])


def sensitivity(calc,t,labels):
    a = ledger(t,labels)
    P = a["complete"]
    def comparison(k,wrong,*,severe=None,charge=0,processing=0,missed=0,empty=1):
        def fixed(n,utility):
            return calc.Band(n,n,n,utility-charge)
        larger = wrong if severe is None else severe
        bands = (fixed(a["nonempty_exact"],1+missed),fixed(a["empty_exact"],empty+missed),
                 fixed(a["complete_extra"],-larger),fixed(a["complete_value_error"],missed-wrong),
                 calc.Band(t["wrong_method"],0,t["wrong_method"],missed-larger-charge),
                 calc.Band(t["wrong_keys"],0,t["wrong_keys"],missed-wrong-charge))
        result = calc.envelope(bands,P,k,baseline=-missed*a["calls"],
                               processing=processing*a["opportunities"])
        return dict(relative=list(map(str,result.relative)),absolute=list(map(str,result.absolute)))

    scores = {str(h):comparison(P,h) for h in (0,F(1,4),1,4)}
    scores.update(ignore_empty=comparison(P,1,empty=0),
                  severity=comparison(P,1,severe=4),
                  severity_plus_charges=comparison(P,1,severe=4,charge=F(1,20),processing=F(1,100)),
                  missed_service=comparison(P,1,missed=F(1,10)))
    counts = calc.Nested(P,a["exact"],a["nonempty_exact"],labels["nonempty"])
    possible,guaranteed = counts.windows(F(4,5),F(1,10))
    edges = {}
    for k in sorted(set(possible or ())):
        good,subset = counts.limits(k)
        edges[str(k)] = dict(correct=list(good),nonempty_correct=list(subset),net=comparison(k,4))
    cost = lambda n: str(F(n,a["complete_wrong"])) if a["complete_wrong"] else None
    return dict(ledger=a,uniform_error_break_even=cost(a["exact"]),
                excluding_empty_break_even=cost(a["nonempty_exact"]),
                all_complete=scores,
                diagnostic=dict(possible=list(possible) if possible else None,
                                guaranteed=list(guaranteed) if guaranteed else None,edge_cases=edges))


def study(public_engine):
    calc = engine(public_engine)
    info = frozen()
    routes = {k:sensitivity(calc,v,info["labels"]) for k,v in info["stats"].items()}
    require(len(routes)==16 and PRIMARY in routes and info==frozen(),"route drift")
    return dict(schema="complete-outcome-summary-v1",plan=PLAN,parent=SOURCE,pins=PINS,
                code=digest(Path(__file__)),general_engine=ENGINE,primary=PRIMARY,
                original_gates={k:info[k] for k in ("comparison","quality","passed")},
                primary_sensitivity=routes[PRIMARY],routes_checked=len(routes),
                actual_causal_effect=None,actual_cost=None,actual_net=None,
                new_independent_dialogues=0,statistical_authorization=False,
                execution=False,reward=False,production=False)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("calculator",type=Path)
    args = parser.parse_args()
    print(json.dumps(study(args.calculator),indent=2,sort_keys=True))
