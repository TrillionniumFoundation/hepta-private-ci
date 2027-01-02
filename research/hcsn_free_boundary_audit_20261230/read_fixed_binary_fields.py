import base64,hashlib,json,time,urllib.request
items=json.loads("[{\"kind\":\"r9\",\"url\":\"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/1483874e9e0a7cdde08308a1bb922c1c696fcac2/tools/hcsn/coupled_stationary_field_20261230_r9/run_v1/output/TWO_CELL_FIELDS_F32.bin\",\"base64\":\"5JHcPkR33T4AAAAAbxIDO6abxLoAAAAA\"},{\"kind\":\"r9\",\"url\":\"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/1483874e9e0a7cdde08308a1bb922c1c696fcac2/tools/hcsn/coupled_stationary_field_20261230_r9/run_v1/output/TWO_CELL_FIELDS_F64.bin\",\"base64\":\"OlfWdDyS2z8jfgd96K7bPwAAAAAAAAAA/Knx0k1iYD/6fmq8dJNYvwAAAAAAAAAA\"},{\"kind\":\"r10\",\"url\":\"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/bd508d59c00633754f6769b31a386e9f9af834db/tools/hcsn/physical_clock_edit_20261230_r10/run_v1/output/PHYSICAL_CLOCK_F32.bin\",\"base64\":\"9hTdvjmOoz8=\"},{\"kind\":\"r10\",\"url\":\"https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/bd508d59c00633754f6769b31a386e9f9af834db/tools/hcsn/physical_clock_edit_20261230_r10/run_v1/output/PHYSICAL_CLOCK_F64.bin\",\"base64\":\"5Eipwp6i278cx3Ecx3H0Pw==\"}]")
began=time.perf_counter();result={"schema":"hepta.hcsn.r9-r10.fixed-raw-binary-readback.v1","new_scientific_executions":0,"files":[]}
for item in items:
 row={"url":item["url"],"kind":item["kind"],"matched":False};t=time.perf_counter()
 try:
  with urllib.request.urlopen(item["url"],timeout=8) as response:
   raw=response.read(1048577)
  expected=base64.b64decode(item["base64"])
  row.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),matched=raw==expected,expected_sha256=hashlib.sha256(expected).hexdigest())
 except Exception as error:row["error"]={"type":type(error).__name__,"message":str(error)}
 row["seconds"]=time.perf_counter()-t;result["files"].append(row)
result["all_exact"]=all(r["matched"] for r in result["files"]);result["seconds"]=time.perf_counter()-began
print(json.dumps(result,ensure_ascii=False))
