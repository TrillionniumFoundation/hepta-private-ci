"""Pinned official IFEval strict API with response-independent constructor seeds."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]

def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()

def verify_sources():
    manifest=json.loads((ROOT/"evidence/ifeval_source_manifest.json").read_text())
    for row in manifest["files"]:
        p=ROOT/row["path"]
        if hashlib.sha256(p.read_bytes()).hexdigest()!=row["sha256"]:
            raise ValueError("Official IFEval source changed: "+row["path"])

def environment():
    verify_sources()
    sys.path.insert(0,str(ROOT/"upstream/google_research"))
    os.environ["NLTK_DATA"]=str(ROOT/"nltk_data")
    import langdetect
    langdetect.DetectorFactory.seed=0

def constructor_seed(row):
    return int.from_bytes(hashlib.sha256(
        ("hepta-wsp-e649:ifeval-checker:0:"+row["id"]).encode()).digest()[:8],"little")

@contextmanager
def seeded(seed):
    previous=random.getstate()
    random.seed(seed)
    try:yield
    finally:random.setstate(previous)

def resolve_constraints(row):
    environment()
    from instruction_following_eval import instructions_registry
    resolved=[]
    with seeded(constructor_seed(row)):
        for index,instruction_id in enumerate(row["instruction_id_list"]):
            instruction=instructions_registry.INSTRUCTION_DICT[instruction_id](instruction_id)
            instruction.build_description(**row["kwargs"][index])
            args=instruction.get_instruction_args()
            if args and "prompt" in args:
                instruction.build_description(prompt=row["prompt"])
            resolved.append({"instruction_id":instruction_id,"args":instruction.get_instruction_args()})
    return {"constructor_seed":constructor_seed(row),
            "original_row_sha256":hashlib.sha256(canonical(row)).hexdigest(),
            "resolved":resolved}

def freeze_profile():
    rows=[json.loads(s) for s in (ROOT/"data/ifeval.jsonl").read_text().splitlines() if s.strip()]
    profiles={row["id"]:resolve_constraints(row) for row in rows}
    for row in rows:
        previous=random.getstate()
        assert resolve_constraints(row)==profiles[row["id"]]
        assert random.getstate()==previous
    result={"schema":"hepta-ifeval-official-seeded-constructor-v1","rows":len(rows),
        "data_sha256":hashlib.sha256((ROOT/"data/ifeval.jsonl").read_bytes()).hexdigest(),
        "seed_recipe":"uint64le(SHA256('hepta-wsp-e649:ifeval-checker:0:{id}')[0:8])",
        "langdetect_seed":0,"profiles":profiles,
        "known_upstream_symbol_mismatch_ids":["ifeval_1122","ifeval_1129"],
        "warning":"Pinned official LetterFrequencyChecker substitutes a seeded ASCII letter for # and !; original rows and kwargs are unchanged. This is a checker profile, not literal-symbol validation."}
    path=ROOT/"evidence/ifeval_constructor_profile.json"
    if path.exists():
        if json.loads(path.read_text())!=result:raise ValueError("Frozen constructor profile differs")
    else:path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"rows":len(rows),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                     "known_upstream_symbol_mismatches":{key:profiles[key] for key in result["known_upstream_symbol_mismatch_ids"]}}),flush=True)
    return result

def grade_ifeval(row,text):
    environment()
    from instruction_following_eval import evaluation_lib as official
    if row["id"].startswith("ifeval_"):
        bound=json.loads((ROOT/"evidence/ifeval_constructor_profile.json").read_text())
        expected=bound["profiles"][row["id"]]
        if resolve_constraints(row)!=expected:raise ValueError("Official constraint construction changed")
    else:expected=resolve_constraints(row)
    response=text.split("</think>")[-1].strip() if "</think>" in text else ""
    for ending in ("<|im_end|>","<|endoftext|>"):
        if response.endswith(ending):response=response[:-len(ending)].rstrip()
    item=official.InputExample(key=row["key"],instruction_id_list=row["instruction_id_list"],
                               prompt=row["prompt"],kwargs=row["kwargs"])
    result={"correct":False,"grader_error":None,"strict":True,
            "profile":"official strict with frozen per-question constructor seed",
            "response_after_thinking":response,"langdetect_seed":0,**expected,
            "known_upstream_symbol_mismatch":row["id"] in ("ifeval_1122","ifeval_1129")}
    try:
        with seeded(expected["constructor_seed"]):
            value=official.test_instruction_following_strict(item,{row["prompt"]:response})
        result["correct"]=bool(value.follow_all_instructions)
        result["follow_instruction_list"]=[bool(x) for x in value.follow_instruction_list]
    except Exception as exc:
        result["grader_error"]=type(exc).__name__+": "+str(exc)
    return result

if __name__=="__main__":
    freeze_profile()

