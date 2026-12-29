"""Check global bindings, then run the generated peer through its actual pipe."""
from pathlib import Path
from hashlib import sha256
import argparse
import builtins
import json
import os
import subprocess
import sys
import symtable
import tempfile

from long_job import long_package
from wide_job import wide_package
from live_job import OUT,SIZES,need,canonical,sha


def global_bindings(src):
    top=symtable.symtable(src.decode(),'worker.py','exec')
    valid={t.get_name() for t in top.get_symbols() if t.is_assigned() or t.is_imported()}|set(dir(builtins))
    def visit(table):
        for symbol in table.get_symbols():
            if symbol.is_referenced() and symbol.is_global():
                need(symbol.get_name() in valid,'unbound global: '+symbol.get_name())
        for child in table.get_children():
            visit(child)
    visit(top)


def pipe(src,plan,expected):
    global_bindings(src)
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'}
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'peer.py'
        path.write_bytes(src)
        with subprocess.Popen([sys.executable,'-I','-B','-u',str(path)],cwd=tmp,stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE,env=env) as worker:
            def ask(q):
                worker.stdin.write(canonical(q)+b'\n')
                worker.stdin.flush()
                return json.loads(worker.stdout.readline(8192))
            prior='0'*64
            need(len(expected)==len(plan['inputs']),'examples')
            for i,(x,ref) in enumerate(zip(plan['inputs'],expected)):
                g,j=divmod(i,len(expected)//2)
                w,h=plan['ids'][g]
                q=dict(op='prepare',generation=g+1,index=j+1,input_q24=x,weights=w,heads=h,prior=prior)
                raw=ask(q)
                need(raw['ok'] and raw['input_q24']==x,'input')
                for k,v in ref.items():
                    if k!='forward_micros':
                        need(raw[k]==v,f'output {i} {k}')
                need(not ask(q)['ok'],'duplicate')
                prior=sha(b'fixture-only/'+bytes([i]))
                ack=dict(op='ack',seal=raw['seal'],partitions=7,anchor=prior)
                need(not ask(dict(ack,partitions=6))['ok'],'short')
                need(not ask(dict(ack,seal='0'*64))['ok'],'stamp')
                need(ask(ack)['state']==ref['after'],'ack')
                need(not ask(ack)['ok'],'duplicate ACK')
            answer=ask(dict(op='finish'))
            need(answer['ok'] and answer['calls']==answer['commits']==len(expected),'count')
            need(worker.wait(timeout=10)==0,'exit')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['repo','main','assets','sweep']:
        p.add_argument(name,type=Path)
    a=p.parse_args()
    for build,n in [(wide_package,4),(long_package,32)]:
        for size in SIZES:
            _,worker,plan,job=build(a.repo,a.main,a.assets,size)
            global_bindings(worker)
            print('checked global names',size,n,sha(job),flush=True)
            if size=='0.1B':
                expected=json.loads((OUT/'WIDE_SMALL.json').read_bytes())['wide'] if n==4 else json.loads(a.sweep.read_bytes())['records']
                pipe(worker,json.loads(plan),expected)
                print('actual fixture pipe',size,n,'equal',flush=True)
