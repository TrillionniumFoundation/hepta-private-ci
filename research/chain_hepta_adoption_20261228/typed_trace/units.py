"""Fixed positive libtest extension on the genuine mainline module, with no experimental source."""
from pathlib import Path
import json,runpy
P=Path(__file__).resolve().parent
e=runpy.run_path(str(P/"extend.py"))
d=e["d"]
require,sha,run,B=d["require"],d["sha"],d["run"],d["B"]
raw=(P/"units.json").read_bytes()
require(sha(raw)=="82af7a189cfa84c6814ddc88c3ed0b8050161cfa0e5086ce4d3ec45fc203ea72","unit plan")
units=json.loads(raw)
selected=units["selected"]
require(len(selected)==len(set(selected))==88 and not set(selected)&set(d["BASE"]),"unique ordinary cases")
def inner(state,params):
    state["selection"]=sha(raw)
    ws,deps=e["setup"](state,params)
    test=d["build"](state,ws,B,deps)
    require(state[B]["inputs_sha"]=="8181916ed0cc7e0d28469e562e52ebdc0bb6304b49c57b832475ba481d5fad35","base input set")
    listing=run(state,"listing",[str(test),"--list","--format","terse"],12,ws/B)
    state["listing"]["count"]=len(listing.splitlines())
    state["listing"]["baseline"]=d["check_listing"](listing,[],selected)
    ignored=run(state,"ignored",[str(test),"--list","--ignored","--format","terse"],12,ws/B)
    require(not ignored,"ignored tests")
    out=run(state,"test",[str(test),"--exact","--test-threads=1","--format","pretty",*selected],65,ws/B)
    state["test"]["passed"]=d["passed"](out,selected,len(listing.splitlines())-len(selected))
    state["test"]["stdout"]=out.decode()
    require(sha(test.read_bytes())==state[B]["image"][1],"executable after")
    state["complete"]=True
if __name__=="__main__":e["main"](inner,"units.py",["units.py","units.json"])
