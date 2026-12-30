"""Synthetic observation-order witnesses. Never used in scoring real policies."""
from evaluate_pair import *
from model import CONFIG,TITLE
from check import field,varint
from check_start import record
from itertools import product


def v(i,n):
    return varint(8*i)+varint(n)


def window_blob(pkg,title,icon):
    node=field(2,v(1,10)+v(2,10)+v(3,40)+v(4,40))+field(3,b"android.widget.Button")
    node+=field(6,pkg.encode())+field(7,icon.encode())+v(14,1)+v(16,1)+v(23,1)
    w=field(1,v(3,300)+v(4,600))+field(5,title.encode())+v(8,1)+field(11,field(1,node))
    return field(1,w)


def proof():
    reader=Head()
    home=window_blob("example.launcher","Home","Orchid")
    state=window_blob("example.orchid","Orchid","Search")
    wrong=window_blob("example.other","Other","Search")
    goal="Search in the orchid app"
    a=reader.start(goal,home)
    check(a[0]==a[1]=="Orchid" and a[2]=="orchid","displayed spelling")
    check(reader.start("Do not use the Orchid app",home)[0]=="","negative")
    check(reader.start(goal,state)[0]=="","not a launcher")
    q,pre=stream(record(home,state))
    alt,seq=stream(record(home,wrong))
    check(reader.start(q,next(pre))==reader.start(alt,next(seq)),"future and answer independence")
    good=next_action(goal,a[0],state)
    bad=next_action(goal,a[0],wrong)
    check(good[-2]==("click",0) and bad[-2]==("stay",-1) and bad[-1]==("click",0),"state gate")
    z=Count()
    z.add(("",None,True,a),{t:good for t in a if t},
          {"action_type":"open_app","app_name":"orchid"},{"action_type":"click","x":17,"y":17})
    u=z.second["visible"]["guard"]
    check(u["unmatched_hit"]==1 and u["two_value"]==-4 and not u["click_hit"],"counterfactual accounting")
    # The same recorded action and observed successor are compatible with
    # case-sensitive and case-insensitive dispatch. Only the unreplayed action differs.
    def transition(request,fold):
        ok=request=="orchid" or (fold and request.casefold()=="orchid")
        return state if ok else home
    check(transition("orchid",False)==transition("orchid",True),"same demonstration")
    check(transition("Orchid",False)!=transition("Orchid",True),"different counterfactual")
    highest=-10000
    for x in product((0,1),repeat=12):
        z=reader.score(x)
        if x[8] or x[9] or x[11]:
            highest=max(z,highest)
            check(z<TITLE,"veto")
    return dict(lock=lock(),synthetic=True,frozen_weights=True,feature_vectors=4096,
                max_after_veto=highest,same_observed_successor=True,
                different_unrecorded_successor=True,naive_unmatched_hit=1,prefix_hit=0,prefix_value=-4)


def verify(result):
    check(result["lock"]==lock(),"identity")
    check(result["selected"]==(chosen(result) if result["kind"]=="development" else gate()),"selection")
    check(result["strict"]["tasks"]+result["metadata"]["excluded"]<=result["metadata"]["records"],"exclusions")
    check(result["strict"]["tasks"]==result["launcher"]["tasks"]+result["other"]["tasks"],"groups")
    for k,g in result.items():
        if not isinstance(g,dict) or "arms" not in g:
            continue
        for arm,c in g["arms"].items():
            n=g["tasks"]
            if not n:
                continue
            check(c["proposed"]+c["rejected"]==n,"all tasks")
            check(c["hit"]+c["error"]==c["proposed"],"all decisions")
            check(c["error"]==c["wrong_type"]+c["wrong_name"],"types")
            check(c["hit"]<=c["relaxed"] and c["value"]==c["hit"]-4*c["error"],"reward")
            check(c["relaxed_value"]==5*c["relaxed"]-4*c["proposed"],"relaxed reward")
            if arm in CANDIDATES:
                for u0 in g["second"][arm].values():
                    u=Counter(u0)
                    good=u["click_hit"]+u["wait_hit"]
                    check(good+u["second_error"]+u["second_refusal"]==u["matched_prefix"]<=c["hit"],"continuation")
                    check(u["click_same_point"]<=u["click_near5"]<=u["click_hit"],"click")
                    check(good+u["unmatched_hit"]==u["naive_hit"],"gains")
                    check(u["second_error"]+u["unmatched_error"]==u["naive_error"],"loss")
                    check(u["two_value"]==good-4*(c["error"]+u["second_error"]),"two steps")


if __name__=="__main__":
    test=proof()
    for n in ("DEV","VALIDATION"):
        verify(json.loads((DIR/(n+".json")).read_bytes()))
    print(json.dumps(test,indent=2))
