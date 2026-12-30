"""Predict on each user utterance in the fixed schema-guided development split.

Run before opening the independent score process. The input files contain
annotations. Nothing except the text list is passed to the classifier.
"""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import os
import sys
import subprocess
from tempfile import TemporaryDirectory
import dialogue_dev_score as schema
import sgd_protocol

ROOT=Path(__file__).resolve().parent
check=schema.require


def hash_file(p):
    return sha256(p.read_bytes()).hexdigest()


def pins():
    import transfer_seal as ts
    files=ts.identity()
    for k in ('sgd_tree.json','sgd_protocol.py','sgd_protocol.json','DIALOGUE_GATE_ZH.md',
              'dialogue_head.py','dialogue_dev_seal.py','slot_channel.py','dialogue_transition.py',
              'weights/transition64.json','dialogue_dev_score.py','dialogue_dev_ZH.md',
              'dialogue_memory.py','dialogue_memory_score.py','dialogue_dev_mapping.json',
              'DIALOGUE_MEMORY_PROTOCOL_ZH.md'):
        files[k]=hash_file(ROOT/k)
    return files


def run_folder(corpus,out):
    check(not (out/"predictions.json").exists() and not (out/"seal.json").exists(),"already sealed")
    out.mkdir(exist_ok=True)
    _,listing=schema.metadata()
    plan=schema.plan(listing)
    check(len(plan)==20,"incomplete plan")
    paths=[corpus/item[0] for item in plan]
    for path,(_,oid,size) in zip(paths,plan):
        check(path.is_file() and path.stat().st_size==size and
              sgd_protocol.object_id('blob',path.read_bytes())==oid,"acquire all blobs before run")
    weights=pins()
    result={}
    calls=0
    n=0
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",PYTHONDONTWRITEBYTECODE="1")
    with TemporaryDirectory() as cwd,subprocess.Popen([sys.executable,"-B",str(ROOT/"dialogue_transition.py")],
                cwd=cwd,env=env,text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as model:
        try:
            for index,(path,item) in enumerate(zip(paths,plan),1):
                stream=list(schema.input_stream(path.read_bytes(),item,listing))
                buf=bytearray()
                ids=sha256()
                for pos in range(0,len(stream),128):
                    chunk=stream[pos:pos+128]
                    model.stdin.write(json.dumps([s for _,_,s in chunk])+"\n")
                    model.stdin.flush()
                    line=model.stdout.readline()
                    check(line,"stopped before reply")
                    rows,current=json.loads(line)
                    check(len(rows)==len(chunk) and current>calls,"wrong slice")
                    calls=current
                    for (uid,_,_),row in zip(chunk,rows):
                        check(len(row)==10 and all(type(x)==int and 0<=x<lim for x,lim in
                              zip(row,[7,7,7,2,64,64,64,2,32,64])),"prediction range")
                        ids.update(uid.encode("ascii"))
                        buf.extend(bytes(row))
                    n+=len(chunk)
                result["%03d"%index]=dict(uids=ids.hexdigest(),rows=buf.hex())
                print(index,len(stream),calls,flush=True,file=sys.stderr)
            model.stdin.close()
            check(model.wait(timeout=50)==0,"runner")
        finally:
            if model.poll() is None:
                model.terminate()
    check(weights==pins(),"program changed during run")
    data=out/"predictions.json"
    with data.open("x") as stream:
        json.dump(result,stream,sort_keys=True,separators=(",",":"))
        stream.write("\n")
    summary=dict(sha256=hash_file(data),files=len(plan),rows=n,calls=calls,pins=weights,
                 commit=sgd_protocol.COMMIT,source_tree=sgd_protocol.ROOT,authority=False,labels_for_prediction=False)
    with (out/"seal.json").open("x") as stream:
        json.dump(summary,stream,sort_keys=True,indent=2)
        stream.write("\n")
    return summary


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("corpus",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    print(json.dumps(run_folder(a.corpus,a.out),sort_keys=True,indent=2))
