"""Post hoc stricter scoring of successful answers against the known fixed app configurations.
Inferred intended roles on the last attempt, not a second capture of GUI events.
"""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parent
OPERATORS="+-*"
EXPECTED=("+","+-","+*","-*","*+","-+")
HIDDEN={"normal":"+-*","swap":"*-+","cycle":"*+-","collision":"*-*","silent":"_-*"}


def assess():
    data=(ROOT/"RESULTS.json").read_bytes()
    if hashlib.sha256(data).hexdigest()!="b3593eeb17a3bf0da410b02dacc299cc3e2c0facd26a15c6b63fd61ecfeb220a":
        raise ValueError("result set changed")
    result=json.loads(data)
    answer={}
    for arm,counts in result["totals"].items():
        decoys=[]
        repaired=[]
        for world,actual in HIDDEN.items():
            evidence=result["results"][world]["arms"][arm]
            issues={i for i,reason in evidence["issues"]}
            edit=evidence["edits"]
            if edit and not issues:
                raise ValueError("unexpected edit")
            for i,status in enumerate(evidence["status"]):
                if status!="correct":
                    continue
                key=EXPECTED[i]
                if edit and i>=min(issues):
                    table=edit[0][1]
                    key="".join(OPERATORS[table[OPERATORS.index(c)].index(1)] for c in key)
                executed="".join(actual[OPERATORS.index(c)] for c in key)
                if executed!=EXPECTED[i]:
                    decoys.append([world,i,key,executed])
                elif i in issues:
                    repaired.append([world,i])
        role=counts["correct"]-len(decoys)
        answer[arm]={"value_match":counts["correct"],"final_roles":role,
                     "first_try_roles":role-len(repaired),"role_mismatch":decoys,
                     "needed_retry":repaired,"tasks":30}
    return answer


if __name__=="__main__":
    print(json.dumps(assess(),sort_keys=True,indent=2))
