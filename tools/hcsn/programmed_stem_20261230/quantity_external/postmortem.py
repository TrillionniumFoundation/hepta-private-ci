"""Post-score instrumentation, no rerouting. Uses only released questions and frozen predictions."""
from collections import Counter,defaultdict
from pathlib import Path
import json,re,sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent)]
from protocol import lock,paths,verified,sha,need,pack,display,BITS
from judge import load_all
from rules import family,convert
from quantity_symbolic import Solver

RECORDS={
"primary":("b08da46c7d7cde36e0dfacb3030ba5cdf932ac60fcf52ce24aab113e7670b49e",
           "38e4bdb1f3ddefeacbecceebbe9f63fc1b40ce6b78bf193196ab02bad9ba8cef"),
"challenge":("24b7a0823c8e1229130298fc32f5f55320d5c37c86d8e3620b65b410561584e5",
             "d3090a8bbfd9977c72ce413c73d27970ced2cd9428b861f0f8a56272b34ae9af")}


class Reached(Exception):pass
class Boundary:
    def solve(self,*args):raise Reached


def status(plan,text):
    try:
        need(plan.answer(text,Boundary()) is None)
        need(re.fullmatch(r"[a-zA-Z_0-9.-]{1,48}",plan.status),"unsafe status")
        return plan.status
    except Reached:return "solver_reached"


def main(w):
    sys.path[:0]=[str(w/"np"),str(D.parent/"quantity_fusion")]
    import fusion_exec as legacy
    m=legacy.model(w)
    f=legacy.legacy.Field(legacy.legacy.image(w,"10"),"primary")
    b=legacy.entity_reader(m,"primary")
    a=legacy.algebra.Reader(m[34])
    bits=verified(w/"binding/symbolic.bin",BITS)
    payload={}
    for task,(projected,sealed) in RECORDS.items():
        answers,receipt=load_all(w,task,projected,sealed)
        _,base=paths(w,task)
        questions=json.loads(verified(base/"heldout.json",receipt["questions"]))
        counts=defaultdict(Counter)
        kinds=defaultdict(Counter)
        for i,text in enumerate(questions):
            current=answers["protect_prior"][i]
            before=answers["prior"][i]
            need(before==current)
            for name,op in [("symbolic",text),("converted_symbolic",convert(text))]:
                s=Solver(bits)
                value,category,outcome=s.trace(op)
                need(value==answers[name][i])
                counts[name+"_status"][outcome]+=1
                counts[name+"_cell_access"]["yes" if s.bank.access else "no"]+=1
                counts[name+"_route"][category]+=1
                kinds[family(text)][name+"_"+outcome]+=1
            old=legacy.legacy.Planner(f)
            old_status=status(old,text)
            extended=legacy.Ledger(*b)
            extension_status=status(extended,text)
            matches=list(a.candidates(text))
            av=a.answer(text)
            astage=("parser_reject" if legacy.algebra.observe(text) is None else
                    "no_candidate" if not matches else "unresolved" if av is None else "numeric")
            counts["previous_planner"][old_status]+=1
            counts["entity_planner"][extension_status]+=1
            counts["old_algebra"][astage]+=1
            if before is not None:
                counts["previous_reply_origin"][old_status+"__"+extension_status+"__"+astage]+=1
                need(re.fullmatch(r"[a-zA-Z_0-9.-]{1,48}",str(old.path)))
                counts["previous_reply_path"][str(old.path)]+=1
                if av is not None:
                    counts["algebra_matches_previous"][str(legacy.canonical(av)==before)]+=1
                    for j,*rest in matches:
                        key=legacy.algebra.RULES[j].key
                        need(type(key) is str and re.fullmatch(r"[a-zA-Z0-9_]{1,80}",key))
                        counts["active_algebra_rules"][key]+=1
            for feature,pattern in {
                "TeX_controls":r"\\[a-zA-Z]","any_question_mark":"[?？]","digit_or_latin_subscript":r"_\{?[0-9a-zA-Z]",
                "equals":"[=＝]","traditional_sequence":r"等差數列|等比數列|數列",
                "expansion_marker":"展开式|展開式","set_marker":"集合","arithmetic_or_geometric":"等差|等比",
                "letter_variables":"[a-zA-Z]","grade":r"^\s*[(（]\s*[0-9]+\s*分\s*[）)]",
            }.items():
                counts["surface"][feature]+=int(bool(re.search(pattern,text)))
            counts["surface"]["changed_by_conversion"]+=int(text!=convert(text))
        payload[task]=dict(n=len(questions),summary=counts,by_task=kinds)
    return payload


if __name__=="__main__":
    print(display(main(Path(sys.argv[1]).resolve())).decode(),end="")
