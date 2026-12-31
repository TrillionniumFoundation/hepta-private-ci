"""Retrospective descriptive features only. Option values never reach a program or head."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
import sys,json,re,unicodedata
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import lock,fields,paths,verified,display,need,pack,sha
from prepare import rows,choices
from quantity_external.rules import scalar
from quantity_bridge import Cell
from quantity_chain.binding import normal,locate,parse
from quantity_chain.page import Reject
from quantity_symbolic.field import Bank
from ceiling import candidates

def option_reason(record):
    if record.get("qtype")!="single_choice":return "shape"
    opt=record["answer_option_list"]
    if type(opt) is not list:return "shape"
    groups=[]
    for s in opt:
        if type(s) is list:groups.extend(s)
        elif type(s) is dict:groups.append(s)
        else:return "shape"
    if not 2<=len(groups)<=12 or any(type(v) is not dict for v in groups):return "shape"
    labels=[u.get("aoVal") for u in groups]
    values=[u.get("content") for u in groups]
    if any(type(t) is not str or not re.fullmatch("[A-Z]",t.strip()) for t in labels):return "shape"
    if len(set(t.strip() for t in labels))!=len(labels):return "shape"
    scalars=[scalar(y) for y in values]
    if None in scalars:
        whole=" ".join(str(y) for y,r in zip(values,scalars) if r is None)
        if re.search(r"[%％]",whole):return "non_scalar_percent"
        if re.search(r"[√π]|\\(?:sqrt|pi|sin|cos|tan|log|infty)",whole):return "non_scalar_root_or_special"
        if re.search(r"\\(?:d|t)?frac|\^|_{|[=+×÷∩∪]|\\(?:cdot|times)",whole):return "non_scalar_expression"
        if re.search("[0-9]",whole):return "other_rejected_with_digits"
        return "other_rejected"
    if len(set(t[1] for t in scalars))!=1:return "different_units"
    if len(set(t[0] for t in scalars))!=len(scalars):return "duplicate_values"
    return "numeric_with_unit" if scalars[0][1] else "numeric_without_unit"

def surface(q):
    return dict(tex=bool(re.search(r"\\[a-z]+|\$",q)),
                fraction=bool(re.search(r"\\[dt]?frac",q)),
                typographic_command=bool(re.search(r"\\(?:left|right|text|mathrm|begin|end|underline|quad|qquad|boxed)\b",q)),
                power_or_index=bool(re.search(r"\^|_\{",q)),
                math_function=bool(re.search(r"[√π]|\\(?:sqrt|pi|sin|cos|tan|log)",q)),
                literal_digit=bool(re.search("[0-9]",q)),
                mention_quantity_unit=bool(re.search(r"厘米|公分|毫米|米|千米|公里|平方|立方|分钟|小时|时速|元钱|人民币|公斤|千克|毫升|摄氏|华氏|分钟|度数|百分|[%％]",q)))

def language(queries,markers,predicted,values):
    sym,b,c=values
    model=Cell(sym,b)
    bank=Bank(sym)
    groups=defaultdict(lambda:defaultdict(Counter))
    for q,link,v in zip(queries,markers,predicted,strict=True):
        x,active,winners,reason,repaired=model.trace(q)
        need(v==x)
        prefix_count=None
        stage="normalization"
        normalized=False
        try:
            t=normal(q)
            normalized=True
            pos=locate(t)
            stage="no_anchor"
            if pos is not None:
                prefix_count=len(candidates(t[:pos],bank) or ())
                stage="anchor_without_parsed_actions"
                if parse(t,pos):stage="parsed_actions"
        except Reject:pass
        route_state=("preprocessor" if not normalized else "no_operation" if not active else
                     "rejected" if x is None else "issued")
        for k in ("total","numeric" if link["numeric"] else "outside_numeric"):
            d=groups[k]
            d["bridge_stage"][route_state]+=1
            d["action_stage"][stage]+=1
            d["active_opcodes"].update(active)
            d["emitting_opcodes"].update(winners)
            d["markers"].update({a:int(b) for a,b in surface(q).items()})
            if prefix_count is not None:d["eligible_prefix_outputs"][prefix_count]+=1
    return groups

def run(w,panel,sealed):
    folder,area=paths(w)
    m=json.loads(verified(folder/"panel.json",panel))
    pred=json.loads(verified(area/"first/SEALED.json",sealed))
    need(m["plan"]==lock(w)==pred["plan"])
    qs=json.loads(verified(area/"heldout.json",m["questions"]))
    refs=json.loads(verified(folder/"mapping.json",m["mapping"]))
    stream=json.loads(verified(area/"first/bridge.json",pred["runs"]["bridge"]["digest"]))
    # Complete model-facing work before accessing any option material.
    reasons=language(qs,refs,stream,fields(w))
    items,origin=rows(folder)
    need(origin==m["source"])
    missing=Counter()
    for q,r in zip(qs,refs,strict=True):
        item=items[r["at"]]
        need(item["problem"]==q)
        opt=option_reason(item)
        need(opt.startswith("numeric_")==r["numeric"])
        missing[opt]+=1
    return dict(sealed=sealed,retrospective=True,answer_values_used=False,
                all_projected=len(refs),by_choice_conversion=missing,program=reasons)

if __name__=="__main__":
    _,w,panel,seal=sys.argv
    sys.stdout.buffer.write(display(run(Path(w).resolve(),panel,seal)))
