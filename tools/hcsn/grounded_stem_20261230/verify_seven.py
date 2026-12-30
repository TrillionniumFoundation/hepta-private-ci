"""Cross-report invariants only. Full numeric, physical and application trials remain separate."""
from pathlib import Path
from hashlib import sha256
import json
D=Path(__file__).resolve().parent


def require(x):
    if not x:
        raise ValueError("cross-report regression")


def read(f):
    return json.loads((D/f).read_bytes())


def verify():
    stack=read("hia_stack.json")
    draft=read("booking_reg_physical.json")
    venue=read("venue_physical.json")
    require(stack["records"]["both"]==stack["records"]["reverse"]==stack["records"]["rewrite"])
    require(stack["records"]["reserved"]==stack["records"]["undo_both"])
    require(stack["archive"]["transitions"]==385 and stack["archive"]["different"]==0)
    require(stack["archive"]["proposals"]==stack["explicit_only"]["different"]==9)
    require(stack["records"]["both"]["full"]==draft["previous"])
    require(draft["read"]["full"]==venue["parent"])
    require(venue["act"]==draft["act"]==stack["act"])
    for k,n in (("05",2089984),("1",2614272)):
        q=read("hia_wide_"+k+".json")
        require(q["positions"]==n and q["full_sweeps"]==4 and q["act"]["integer"]==stack["act"]["integer"])
    require(venue["path"][-1]["full"]==read("venue_coefficients.json")["model"])
    chosen=read("venue_edits2.json")["outcomes"]["prior"]["path"]
    require(len(venue["coordinates_row_column_new_old"])==venue["rollbacks"]==len(chosen)-1==9)
    for a,b in zip(venue["path"],chosen,strict=True):
        require(a["read"]==b["w"] and a["rounded_error"]<.25)
    dev=list(chosen[-1]["summary"].values())
    require([sum(a[k] for a in dev) for k in ("right","total","fixed","lost")]==[505,559,24,0])
    consent=read("booking128_results.json")["results"]["primary"]["all"]
    require(consent["permit"]==consent["denied_when_permitted"]==32 and not consent["false_release"])
    req=read("booking_next_results.json")["scores"]["memory"]["all"]
    require([req[k] for k in ("size","permit","miss","correct_offer","wrong_offer","false_release")]==[144,64,46,10,8,0])
    for path,count in (("booking_reg_first",29),("booking_reg_fixed",32),("booking_next",10)):
        r=read(path+"_desk_check.json")
        require(len(r["saved"])==r["duplicates_blocked"]==r["post_withdrawal_blocked"]==count)
        require(r["saved"]==r["withdrawn"] and r["trace"]==sha256((D/(path+"_desk.json")).read_bytes()).hexdigest())
    require(r["initial"]["mismatch"]==req["wrong_offer"] and len(r["missing_authorized"])==54)
    require(read("booking_kit_next.json")==read("booking_next_desk.json"))
    require(read("booking_kit_synthetic.json")==read("booking_desk_results.json"))
    require(read("booking_mirror_checks.json")["complete_rollback_result"]=="active")
    decision=read("venue_decision.json")
    require(decision["split"]=="test" and not decision["meets_all"] and not decision["stable_theta"])
    scores=decision["combined"]
    require([scores[x]["full"] for x in ("primary","previous","seed","flat")]==[610,613,615,613])
    require(sum(scores["primary"][x] for x in ("full","wrong","unknown","miss"))==821)
    return dict(ordered_edits=9,role_table_positions=[971235,2089984,2614272],new_permitted=64,
                correct=10,blocked_mismatch=8,unresolved_complete_rollback=True)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
