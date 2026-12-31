"""No label or prediction files. Trace the frozen older front ends up to the solver boundary."""
from pathlib import Path
from collections import Counter
import json
import re
import sys
import unicodedata
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from reader import clean,Outside


class Reached(Exception):pass
class Boundary:
    def solve(self,*args):raise Reached


def main(room):
    sys.path[:0]=[str(room/"engine/quantity_fusion"),str(room/"work/np")]
    import fusion_exec as model
    algebra=model.algebra
    w=room/"work"
    matrix=model.model(w)
    prior=model.legacy.image(w,"10")
    old=model.legacy.Field(prior,"primary")
    entity=model.entity_reader(matrix,"primary")
    bank=algebra.Reader(matrix[34])
    raw=(w/"quantity_next/heldout.json").read_bytes()
    assert model.sha(raw)=="56323a4812ff1de141549b579c54239d009a1098cdf5705e6c7837e65365e817"
    rows=[q for q in json.loads(raw) if re.search(r"[一-龥]",q)]
    assert len(rows)==124
    def status(plan,s):
        try:
            assert plan.answer(s,Boundary()) is None
            value=plan.status
            assert re.fullmatch(r"[a-zA-Z_0-9.-]{1,48}",value)
            return value
        except Reached:return "solver_reached"
    def early(s):
        z=unicodedata.normalize("NFKC",s).casefold().replace("\u2044","/")
        z=re.sub(r"\brs[.]\s*(?=\d)","rs ",z)
        z=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",z)
        z=re.sub(r"\s+"," ",z)
        packet=algebra.observe(s)
        if len(s)<8:return "length"
        if z.count("?")>1 or re.search(r"\d[ ]*[:]\d{2}\b.*(?:am|pm)\b|%|=(?!=)|\b(?:not|without sufficient)\b",z):
            assert packet is None
            return "equation" if "=" in s else "shape"
        try:nums=[algebra.F(re.sub(r"\s+","",m[0])) for m in algebra.EXTRACT.finditer(z)]
        except (ZeroDivisionError,ValueError):return "bad_number"
        if not 1<=len(nums)<=10 or min(nums)<=0 or max(nums)>10**12:
            assert packet is None
            return "number_count_or_domain"
        if "?" not in z and not algebra.FACTS[algebra.LEX.index("strong")].search(z):
            assert packet is None
            return "no_query_marker"
        assert packet is not None
        return "answered" if bank.answer(s) is not None else "unbound_or_ambiguous"
    def variant(name):
        counts={k:Counter() for k in ("T10_previous","entity","algebra")}
        for s in rows:
            if name!="raw":
                try:s=clean(s)
                except Outside:
                    for c in counts.values():c["clean_failed"]+=1
                    continue
                if name=="force_question":s+="是多少?"
            counts["T10_previous"][status(model.legacy.Planner(old),s)]+=1
            counts["entity"][status(model.Ledger(*entity),s)]+=1
            counts["algebra"][early(s)]+=1
        return counts
    markers={"grade":r"^\s*\(\s*\d+\s*分\s*\)","math_dollars":r"\$","tex":r"\\[a-zA-Z]",
             "equals":"=","question_mark":r"[?？]","asks":r"多少|几|多长",
             "control":r"[\x00-\x08\x0b\x0c\x0e-\x1f]"}
    return dict(n=len(rows),T10_and_entity_stop_before_solver=True,
                markers={k:sum(bool(re.search(v,q)) for q in rows) for k,v in markers.items()},
                stages={k:variant(k) for k in ("raw","clean","force_question")})


if __name__=="__main__":
    if not __debug__:raise RuntimeError()
    print(json.dumps(main(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True))
