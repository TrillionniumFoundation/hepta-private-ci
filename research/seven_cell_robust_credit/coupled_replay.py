"""Offline reproducibility for the coupled two-state study, no external dispatch."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from artifact_set import compiler_tree
from coupled_int import PIN, feedback, heads, jacobian, signal
from coupled_stream import tasks
from evaluate import require
from replay import digest, HERE, read, same
from swap import encode


def main(compiler,root,folder):
    folder.mkdir(mode=0o700)
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    n=compiler_tree(compiler)
    def tool(*args):
        return json.loads(subprocess.check_output([sys.executable,"-B","-E","-s","-m","hepta",*args],
                                                  cwd=compiler,env=env))
    src=HERE/"coupled_q24.hepta"
    obj=folder/"coupled_q24.o"
    lib=folder/"coupled_q24.so"
    ast=tool("check-assembly",src)
    verify=tool("verify",src)
    require(ast["accepted"] and verify["ok"] and verify["status"]=="standalone_core_checked","core")
    build=tool("build","--backend","native","--kind","object",src,"-o",obj)
    same(ast["source_sha256"],digest(src),"source")
    same(verify["program_sha256"],ast["core_sha256"],"verification")
    same(build["core_sha256"],ast["core_sha256"],"lowering")
    same(digest(obj),build["object_sha256"],"object")
    claim=build["claims"]
    require(claim["direct_machine_code"] and not claim["fallback_used"] and
            claim["standalone_core_reverified"],"backend")
    subprocess.run(["ld","-shared","-z","noexecstack","-o",lib,obj],check=True)
    same(digest(lib),PIN,"library")
    records={}
    def compare(record,script,*argv):
        path=folder/record
        with path.open("xb") as f:
            subprocess.run([sys.executable,"-B",HERE/script,*argv],cwd=folder,check=True,env=env,stdout=f)
        same(path.read_bytes(),(HERE/record).read_bytes(),record)
        records[record]=digest(path)
    data=folder/"reference.py"
    actions=folder/"actions"
    compare("coupled_inputs.json","coupled_inputs.py",root,data)
    compare("coupled_cpu.json","coupled_check.py",root)
    compare("coupled_lock.json","coupled.py","fit",root,lib,actions)
    compare("coupled_scores.json","coupled.py","test",root,lib,actions,HERE/"coupled_lock.json")
    compare("coupled_diagnose.json","coupled_diagnose.py",root,actions)
    compare("coupled_stream.json","coupled_stream.py","run",root,lib,actions,folder/"state")
    vectors=[]
    for key,seq,m,_,_ in tasks(root,actions):
        x=signal(seq,m)
        j=jacobian(seq,m,x,diagonal=key[2]=="local")
        vectors.append(feedback(seq,x,j,heads(seq,x),key[2]))
    blob=sha256(encode(vectors)).hexdigest()
    same(blob,read("coupled_stream.json")["continuation"]["gradient"],"all gradients")
    with (folder/"tests.log").open("xb") as f:
        subprocess.run([sys.executable,"-B","-m","unittest","test_coupled","-v"],
                       cwd=HERE,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    result=dict(compiler_files=n,core=verify["program_sha256"],elf=digest(lib),obj=digest(obj),
                script=digest(Path(__file__)),tests=digest(HERE/"test_coupled.py"),
                records=records,gradients=len(vectors),match=blob)
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main(*(Path(p).resolve() for p in sys.argv[1:]))
