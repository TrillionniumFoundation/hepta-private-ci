"""Run a bounded registered scale panel with independent process memory records."""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from time import perf_counter


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def run(data,output):
    started=perf_counter()
    module=Path(__file__).resolve().parent
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((module/"PROTOCOL.json").read_text())
    receipt=json.loads((Path(data)/"RECEIPT.json").read_text())
    random=Random(protocol["method_order_seed"])
    schedule=[]
    for shots in protocol["shots"]:
        for speaker in protocol["speakers"]:
            for protected in protocol["protected"]:
                for level in protocol["levels"]:
                    methods=["dense","matrix_free"] if shots==5 else ["matrix_free"]
                    random.shuffle(methods)
                    for method in methods:
                        schedule.append(dict(speaker=speaker,shots=shots,protected=protected,level=level,method=method))
    result=dict(schema="hcsn.matrix-free.panel.v1",complete=False,schedule=schedule,records=[],
                protocol=protocol,protocol_sha256=digest(module/"PROTOCOL.json"),
                input_receipt_sha256=digest(Path(data)/"RECEIPT.json"),data_preparation=receipt,
                source_sha256={p.name:digest(p) for p in module.iterdir() if p.suffix in (".py",".md")},
                scope=dict(fixed_features=True,new20shot_split=True,query_calibration=False,
                           no_dense20shot_attempt=True,production_adoption=False))
    with (output/"driver_records.jsonl").open("x") as stream:
        for index,case in enumerate(schedule):
            name=f"{index:02d}_{case['method']}_s{case['speaker']}_n{case['shots']}_p{int(case['protected'])}_{case['level']}"
            destination=output/(name+".json")
            command=[sys.executable,str(module/"worker.py"),"--data",str(data),"--speaker",str(case["speaker"]),
                     "--shots",str(case["shots"]),"--protected",str(int(case["protected"])),
                     "--level",case["level"],"--method",case["method"],"--out",str(destination)]
            at=perf_counter()
            with (output/(name+".log")).open("xb") as log:
                try:
                    completed=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,
                                             timeout=protocol["process_wall_guard_seconds"],check=False)
                    status=dict(exit_code=completed.returncode,timed_out=False)
                except subprocess.TimeoutExpired:
                    status=dict(exit_code=None,timed_out=True)
            row=dict(case=case,process_wall_seconds=perf_counter()-at,**status)
            if destination.exists():
                row["result"]=json.loads(destination.read_text())
                row["result_sha256"]=digest(destination)
            row["log_sha256"]=digest(output/(name+".log"))
            result["records"].append(row)
            stream.write(json.dumps(row,allow_nan=False)+"\n");stream.flush()
            result["elapsed_seconds"]=perf_counter()-started
            (output/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
            print(json.dumps(dict(completed=index+1,total=len(schedule),**case,**status,
                                  solver_status=(row.get("result") or {}).get("audit",{}).get("status"),
                                  seconds=row["process_wall_seconds"])),flush=True)
            if "result" not in row:
                raise RuntimeError("worker process produced no result; partial panel and log retained")
    result.update(complete=True,elapsed_seconds=perf_counter()-started)
    (output/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--data",required=True);parser.add_argument("--out",required=True)
    args=parser.parse_args();result=run(args.data,args.out)
    print(json.dumps(dict(complete=result["complete"],fits=len(result["records"]),seconds=result["elapsed_seconds"])))
