import sys,json,time,random,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/"code"))
from strict_ifeval import grade_ifeval
def fixture(i,kwargs,text,expected):
 row={"id":"fixture_"+i,"key":-1,"prompt":"synthetic admission fixture","instruction_id_list":[i],"kwargs":[kwargs]}
 r=grade_ifeval(row,text)
 assert r["grader_error"] is None,r
 assert r["correct"]==expected,(i,r,expected)
 return {"instruction":i,"expected":expected,"actual":r["correct"]}
cases=[
 ("length_constraints:number_sentences",{"num_sentences":2,"relation":"at least"},"</think>Hello. Goodbye.",True),
 ("length_constraints:number_sentences",{"num_sentences":2,"relation":"at least"},"</think>Hello.",False),
 ("language:response_language",{"language":"en"},"</think>This is a complete response written entirely in the English language. The purpose is to verify the official language checker.",True),
 ("language:response_language",{"language":"en"},"</think>Esta respuesta está escrita completamente en español. Todas las palabras y las oraciones son del idioma español.",False),
 ("detectable_format:json_format",{},"</think>{\"okay\":true}<|im_end|>",True),
 ("detectable_format:json_format",{},"</think>{\"okay\":",False),
 ("punctuation:no_comma",{},"</think>one two three",True),
 ("punctuation:no_comma",{},"</think>one, two",False),
 ("punctuation:no_comma",{},"Unfinished thought",False)]
start=time.time();fixtures=[fixture(*x) for x in cases]
rows=[json.loads(s) for s in (root/"data/ifeval.jsonl").read_text().splitlines() if s.strip()]
failures=[];empty_passes=[];random_changed=[];types=set()
for row in rows:
 state=random.getstate()
 for text in ["", "</think>This is a synthetic admission response. It has two sentences."]:
  r=grade_ifeval(row,text)
  if r["grader_error"]:failures.append({"id":row["id"],"error":r["grader_error"]})
  if not text and r["correct"]:empty_passes.append(row["id"])
 if state!=random.getstate():random_changed.append(row["id"])
 types.update(row["instruction_id_list"])
result={"admitted":not(failures or empty_passes or random_changed),"fixtures":fixtures,"dataset_rows_checked":len(rows),"official_instruction_types":sorted(types),"calls":len(fixtures)+2*len(rows),"grader_errors":failures,"empty_response_passes":empty_passes,"random_state_changed_rows":random_changed,"wall_seconds":time.time()-start}
(root/"evidence/ifeval_admission.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result),flush=True)
assert result["admitted"]

