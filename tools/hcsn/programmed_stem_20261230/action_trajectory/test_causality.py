"""Public-data-free controls for timing, reset, synthetic languages, and event suppression."""
from event import *
from replay import metrics

def run_model(first,second):
    app=Arithmetic()
    g=languages("Open the sample app and view history")[0]["en"]
    state=State()
    result=[]
    for observation in (first,second,second):
        out=decide(app,g,observation,state,True)
        result.append((out["hia"],out["static"],state.channels.copy()))
    return result

def verify():
    x=Screen(True,key(("home",)),frozenset(),(),False)
    item=(("history",),(10,20,40,50),"button")
    y=Screen(False,key(("sample",)),frozenset({key(("history",))}),(item,),False)
    z=Screen(False,key(("sample",)),frozenset(),(),False)
    first=run_model(x,y)
    check(first[0]==run_model(x,z)[0],"future influence")
    check(first[0][0][0]=="open_app" and first[1][0][0]=="click","two steps")
    check(first[2][0] is None and first[2][1][0]=="click","dynamic suppression")
    check(first[0][2]["launch"]==(Q//2,Q//8),"initial modes")
    check(first[1][2]["launch"]==(Q//4,7*Q//64),"decay")
    check(run_model(y,z)[0][0]==first[1][0],"gap reset")
    blank=[dict(role=r,content=t) for r,t in (("screen_description",""),("active_application","Home"),
        ("instruction","Open the sample app"))]
    secret=[dict(role=k,content="must not be parsed") for k in ("assistant","previous_actions","low_level")]
    check(screen(blank)==screen(blank+secret),"answers leaked")
    a,b=first[0][0],first[1][0]
    gold=[a,("click",(20,30)),("click",(25,30))]
    m=metrics([0,1,2],gold,[a,None,b])
    check(m["hit"]==2 and m["prefix_hits"]==m["off_prefix_hits"]==1 and not m["all_recorded"],"abstention")
    m=metrics([0,2],[gold[0],gold[1]],[a,b])
    check(m["gap"]==1 and m["prefix_hits"]==1,"gap")
    print("synthetic causality checks passed")

if __name__=="__main__":verify()
