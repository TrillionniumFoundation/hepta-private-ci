"""Fixed public projection; originals are never modified."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

EXPECTED = {
 "RESULTS.json":"5d6a8c28ee4bc0cb8f3fd279fd9f520451708504528080bf788aae72b10204af",
 "safeguarded_newton.json":"21877b39766569fb500a73c89ccc2d3a5c09d83df89b84e2d94185cb394f6ae6",
 "monotone_dual.json":"24335db72ba047689babe4c848b23ed3f9657be5d71846ddddb8bcd0c78f0518",
 "PROCESS.json":"40595c385147f454795f7b7028776e296b99d3593b2c0518022cc549ad31d1b0",
 "RUN_REVIEW_ZH.md":"107108f820548bb1d89d153ec6e0eace527ad25dca11cd50a1a061684a32d16d"}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write_json(p,v):
 with p.open("x") as f:json.dump(v,f,indent=2,sort_keys=True,allow_nan=False);f.write("\n")
def no_private(v):
 if isinstance(v,str):
  assert "/home/" not in v and "/workspace/" not in v and "ssh://" not in v
 elif isinstance(v,list):
  for x in v:no_private(x)
 elif isinstance(v,dict):
  for x in v.values():no_private(x)
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--raw",type=Path,required=True)
 ap.add_argument("--output",type=Path,required=True)
 a=ap.parse_args()
 assert all(digest(a.raw/n)==h for n,h in EXPECTED.items())
 raw=json.loads((a.raw/"RESULTS.json").read_text())
 public=copy.deepcopy(raw);pools=public["software"]["threadpool_info"]
 assert len(pools)==2 and all("filepath" in p for p in pools)
 removed=[]
 for i,p in enumerate(pools):
  del p["filepath"];removed.append("/software/threadpool_info/"+str(i)+"/filepath")
 no_private(public)
 a.output.mkdir(parents=True,exist_ok=False)
 write_json(a.output/"PUBLIC_RESULTS.json",public)
 public_sha=digest(a.output/"PUBLIC_RESULTS.json")
 for n in ["safeguarded_newton.json","monotone_dual.json","PROCESS.json"]:
  no_private(json.loads((a.raw/n).read_text()))
  with (a.output/n).open("xb") as f:f.write((a.raw/n).read_bytes())
 review=(a.raw/"RUN_REVIEW_ZH.md").read_text().replace("- RESULTS.json：","- 私有原始 RESULTS.json：")
 review=("# 固定配对对照：公开结果与解释\n\n"
  "PUBLIC_RESULTS.json 仅删除完整原件的两个线程库绝对路径字段，所有数值、系数、门和失败状态不变。"
  "原件保留于私有运行目录，不列入公开白名单。公开结果 SHA256："+public_sha+"。\n\n"
  +review.split("\n",1)[1])
 no_private(review)
 with (a.output/"RUN_REVIEW_ZH.md").open("x") as f:f.write(review)
 names=["PUBLIC_RESULTS.json","safeguarded_newton.json","monotone_dual.json","PROCESS.json","RUN_REVIEW_ZH.md"]
 m={"schema":"pft.paired-coefficient-public-projection.v1",
  "private_original_results_sha256":EXPECTED["RESULTS.json"],
  "removed_json_pointers":removed,"replacement_or_added_result_fields":[],
  "all_numeric_values_and_gates_unchanged":True,"private_original_file_hashes":EXPECTED,
  "projection_source_sha256":digest(Path(__file__)),
  "whitelist":{n:{"sha256":digest(a.output/n),"bytes":(a.output/n).stat().st_size} for n in names}}
 write_json(a.output/"PUBLIC_ARTIFACTS.json",m)
 assert all(digest(a.raw/n)==h for n,h in EXPECTED.items())
 print(json.dumps({"public_results_sha256":public_sha,
  "public_manifest_sha256":digest(a.output/"PUBLIC_ARTIFACTS.json"),
  "private_originals_unchanged":True,"removed_json_pointers":removed},sort_keys=True))
if __name__=="__main__":main()
