"""Exercise HIA remaining through a stateful C++ host using real-time decision messages."""
from .plans import *
import ctypes as C
from tempfile import TemporaryDirectory
from ..analytic_q42_20261229.evaluate import build
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program import verify_program
from hepta.hia_program_runtime import execute_program
import time

def vm_and_native(base,lib,cases):
    program=verify_program(assemble_program((base/GUARD).read_bytes()))
    fn=lib.remaining
    fn.argtypes=[C.c_uint32]*5
    fn.restype=C.c_uint32
    steps=0
    for c in cases:
        args=c['arguments']
        ref=c['expected']['values']
        out=execute_program(program,'remaining',args,max_steps=32,max_heap_bytes=0,max_call_depth=1)
        need(out['status']=='returned' and out['values']==ref==[fn(*args)],'VM or ABI')
        steps+=out['steps']
    return dict(program=program.sha256,cases=len(cases),steps=steps)

class Session:
    def __init__(self,exe,mode):
        self.io=subprocess.Popen([str(exe),mode],stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=exe.parent)
        self.log=sha256()
        self.n=self.calls=self.failed=0
    def msg(self,s,response,available=0,left=0):
        send=(s+'\n').encode('ascii')
        self.io.stdin.write(send)
        self.io.stdin.flush()
        v=self.io.stdout.readline(240)
        self.n+=1
        self.calls+=int(response in ('ready','settled'))
        self.failed+=int(response=='rejected')
        self.log.update(send)
        self.log.update(v)
        need(v==f'{response} {available} {left} {self.calls}\n'.encode('ascii'),f'host response {self.n}')
    def finish(self):
        self.io.stdin.close()
        need(self.io.wait(timeout=10)==0 and self.io.stdout.read()==b'','open session')
        self.io.stdout.close()
        return dict(messages=self.n,abi_calls=self.calls,rejected=self.failed,transcript=self.log.hexdigest())
    def close(self):
        if self.io.poll() is None:self.io.kill()
        self.io.wait()
        self.io.stdin.close()
        self.io.stdout.close()

def begin(k,x):
    return 'open '+' '.join(map(str,[k,*sum(x,[])]))

def episodes(host,plans):
    nonzero=changed=0
    for _,k,x in plans:
        rem=k-sum(x[0])
        for slot in range(5):
            host.msg(begin(k,x),'ready',rem,rem)
            if slot==4:
                host.msg('deadline','expired',rem,rem)
                continue
            left=rem-sum(x[1+slot])
            host.msg(f'reveal {slot}','settled',rem,left)
            nonzero+=int(left!=rem)
            changed+=int(k!=rem)
    need(host.calls==9*len(plans) and host.n==10*len(plans),'path count')
    return dict(episodes=len(plans)*5,deadlines=len(plans),reveals=len(plans)*4,
                restricted_by_early=changed,late_spending=nonzero)

def controls(host,shift):
    # K and all late rows are identical across each pair. Each reveal changes only the slot.
    panels=0
    for budget in (13,65535,4294967295):
        for index in range(4):
            rows=[[0]*4 for i in range(5)]
            rows[index+1][index]=index+1
            for debit in (0,4):
                rows[0][index]=debit
                rem=budget-debit-shift
                host.msg(begin(budget,rows),'ready',rem,rem)
                host.msg(f'reveal {index}','settled',rem,rem-index-1)
                panels+=1
    return panels

def order(host):
    msg=host.msg
    frame=[[0]*4,[3,0,0,0],[0,6,0,0],[0,0,0,0],[0,0,0,0]]
    opening=begin(5,frame)
    for op in ['reveal 0','deadline','open','open 1','open -1','open 4294967296']:
        msg(op,'rejected')
    msg(opening,'ready',5,5)
    for op in [opening,'reveal 4','reveal 1','reveal 0 5','deadline 5','reveal -1']:
        msg(op,'rejected')
    msg('reveal 0','settled',5,2)
    msg('reveal 1','rejected')
    msg(opening,'ready',5,5)
    msg('deadline','expired',5,5)
    msg('reveal 0','rejected')
    msg('deadline','rejected')
    msg(begin(2,[[0,0,0,3],*frame[1:]]),'rejected')
    need(host.failed==16 and host.calls==3,'rejections')

def run(base):
    start=time.monotonic()
    audit=verify(base)
    plans,cases,proof=generate(base)
    with TemporaryDirectory() as d:
        directory=Path(d).resolve()
        so=directory/'libguard.so'
        lib,artifact=build(base/GUARD,so)
        same=artifact['artifact_sha256']=='e907d3d6879bf9af68d74d472a070d2b589af5a2321a5e473d2f95d8b5bbdd1d'
        check=vm_and_native(base,lib,cases)
        need(artifact['core_sha256']==check['program'],'HIA origin')
        src=HERE/'events.cpp'
        need(digest(src.read_bytes())=='585b03e9c3e3331189a85cb74904026acfa67175a07de4b3a26f4ca570ab04a8','host source')
        exe=directory/'host'
        subprocess.run(['g++','-std=c++17','-O2','-Werror','-Wall','-Wextra',str(src),
                        '-L.','-Wl,-rpath,$ORIGIN','-lguard','-o','host'],cwd=directory,check=True)
        def trial(mode,fn):
            h=Session(exe,mode)
            try:
                result=fn(h)
                r=h.finish()
                r['details']=result
                return r
            finally:h.close()
        activity=trial('real',lambda h:episodes(h,plans))
        natural=trial('real',lambda h:controls(h,0))
        test=trial('intervene',lambda h:controls(h,1))
        invalid=trial('real',order)
        need(test['transcript']!=natural['transcript'] and activity['rejected']==0,'intervention')
        return dict(audit=audit,exact=proof,artifact=artifact,same_binary_as_upstream=same,
            pure=check,host_source=digest(src.read_bytes()),host_binary=digest(exe.read_bytes()),
            compiler=subprocess.check_output(['g++','-dumpfullversion'],text=True).strip(),
            main=activity,control=natural,diagnostic=test,wrong_order=invalid,
            seconds=time.monotonic()-start)
if __name__=='__main__':
    r=run(Path(sys.argv[1]))
    print(json.dumps(r,ensure_ascii=False,indent=2,sort_keys=True))
