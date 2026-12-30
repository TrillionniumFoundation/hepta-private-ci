"""Recorded speech and independent handwriting to verifiable sandbox button presses."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import numpy as np

from . import pen_motion,pen_motion_reader
from . import action_extract as ax
from .scale_replay import require

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import voice_cell,voice_eval,voice_source
import pen_eval,pen_cell
import hia_action
import lab

SEED=849205
ARMS=("speech","readback","pen_agree","pen_only","both")


def independent_speech(folder):
    voice_eval.lock()
    rows=voice_source.catalog(folder)
    out=[]
    for oid,*_,item in rows:
        raw=voice_source.verify((folder/(oid+".wav")).read_bytes(),oid,item["size"])
        guess,_=voice_cell.classify(voice_eval.decode(raw))
        out.append(guess[voice_cell.MAIN])
    prior=json.loads((HERE/"voice_results.json").read_bytes())
    sig=sha256(np.array(out,dtype="i1").tobytes()).hexdigest()
    require(sig==prior["prediction_sha256"][voice_cell.MAIN],"speech has changed")
    return out,[r[1] for r in rows]


def independent_pen(file):
    pen_eval.verify_lock()
    lines=file.read_bytes().splitlines()
    raw=pen_eval.packet(lines)
    pred,receipt=pen_cell.run(raw)
    v=pred[pen_eval.PRIMARY]
    prior=json.loads((HERE/"pen_results.json").read_bytes())
    require(sha256(v.astype("i1").tobytes()).hexdigest()==prior["predictions_int8_sha256"][pen_eval.PRIMARY],
            "pen has changed")
    return v.tolist(),[int(line.rsplit(b",",1)[1]) for line in lines]


def pair(speech_targets,pen,pen_targets):
    groups=defaultdict(list)
    for y,p in zip(pen_targets,pen,strict=True):
        groups[y].append(p)
    next_by_digit=Counter()
    other=[]
    for y in speech_targets:
        other.append(groups[y][next_by_digit[y]])
        next_by_digit[y]+=1
    require(next_by_digit=={i:30 for i in range(10)},"unbalanced")
    return other


def trace(spoken):
    if spoken<0:
        return None
    cmd=pen_motion.Motion(100.,0.,80.,(0.,0.),0.)
    _,points,_=pen_motion.render(spoken,cmd,8)
    return pen_motion_reader.normalize(points)


def decide(sound,pen,redecoded):
    agree=(sound>=0 and sound==pen)
    faithful=(sound>=0 and sound==redecoded)
    return dict(speech=sound,pen_only=pen,readback=sound if faithful else -1,
                pen_agree=sound if agree else -1,both=sound if faithful and agree else -1)


def point(model,digit,nodes):
    if digit<0:
        return -1
    if digit>9 or sorted(label for label,_,_ in nodes)!=list("0123456789"):
        return -1
    rows=[]
    for j,(label,_,_) in enumerate(nodes):
        f=[0]*18
        f[0],f[7],f[15]=1,int(label==str(digit)),j
        rows.append(f)
    scores,_=model.predict("point",rows)
    return hia_action.choose([[int(v)] for v in scores],[1],100,1)[0]


PAGE="""<!doctype html><html><meta charset=utf-8>
<style>body{display:grid;grid-template-columns:repeat(5,56px);gap:8px}
button{height:56px;font-size:25px}</style><body>
<script>
function setup(order){
 document.body.replaceChildren();
 window.clicked=null;
 for(const d of order) {
  let b=document.createElement("button");
  b.textContent=String(d);
  b.onclick=()=>window.clicked=Number(b.textContent);
  document.body.appendChild(b);
 }
 return Array.from(document.querySelectorAll("button")).map(b=>{
  const r=b.getBoundingClientRect();
  return [b.textContent,r.x+r.width/2,r.y+r.height/2]});
}
</script></body></html>"""


def simulate(a,b,z):
    model=ax.open_model("0.1B")
    randomizer=random.Random(SEED)
    proposals=[]
    browser_read=[]
    with lab.sync_playwright() as p:
        browser=lab.new_browser(p)
        version=browser.version
        ctx=browser.new_context(offline=True,viewport=lab.VIEW)
        ctx.route("**/*",lambda route:route.abort())
        page=ctx.new_page()
        page.set_content(PAGE)
        for sound,pen,redecoded in zip(a,b,z,strict=True):
            order=list(range(10))
            randomizer.shuffle(order)
            nodes=page.evaluate("order=>setup(order)",order)
            plan=decide(sound,pen,redecoded)
            detected={}
            for arm in ARMS:
                page.evaluate("()=>{window.clicked=null;}")
                idx=point(model,plan[arm],nodes)
                if idx>=0:
                    _,x,y=nodes[idx]
                    page.mouse.click(x,y)
                value=page.evaluate("()=>window.clicked")
                detected[arm]=-1 if value is None else value
            browser_read.append(detected)
            proposals.append(plan)
        ctx.close()
        browser.close()
    return version,proposals,browser_read


def assess(y,plans,outputs):
    results={}
    for arm in ARMS:
        counts=Counter()
        by_true=[Counter() for _ in range(10)]
        by_sound={str(d):Counter() for d in range(-1,10)}
        for target,plan,out in zip(y,plans,outputs,strict=True):
            selected=out[arm]
            key="no_click" if selected<0 else ("correct" if selected==target else "wrong")
            counts[key]+=1
            counts["mismatch_plan"]+=int(selected!=plan[arm])
            by_true[target][key]+=1
            by_sound[str(plan["speech"])][key]+=1
            if out["speech"]>=0 and selected<0:
                counts["suppressed_right" if out["speech"]==target else "suppressed_wrong"]+=1
        nclick=counts["correct"]+counts["wrong"]
        results[arm]=dict(overall={k:counts[k] for k in ("correct","wrong","no_click","suppressed_wrong",
                             "suppressed_right","mismatch_plan")},accuracy_on_click=counts["correct"]/nclick if nclick else None,
                          by_true=by_true,by_sound=by_sound)
    return results
