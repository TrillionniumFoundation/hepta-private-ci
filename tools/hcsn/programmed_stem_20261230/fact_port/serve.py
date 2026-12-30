"""Bounded, process-local JSON-lines interface. No writes to external devices."""
from pathlib import Path
import sys,json,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from kernel import open_image,need,pack,parse,sha,clean
def bridged(message,mode):
    need(type(message)==dict and len(pack(message))<=1048576)
    cmd=[sys.executable,'-I','-B',str(D.parent/'seed'/'run.py')]
    if mode in ('cue','tracks'):cmd+=['--cue','digest' if mode=='cue' else 'payload']
    result=subprocess.run(cmd,input=pack(message),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=60)
    need(result.returncode==0)
    return parse(result.stdout)

class Family:
    def __init__(self,cell):self.children={'parent':cell}
    def handle(self,o):
        need(type(o)==dict)
        op=o['op']
        if op in ('seed','cue','tracks'):
            need(set(o)=={'op','input'})
            return dict(organ=op,result=bridged(o['input'],op))
        lane=o['lane']
        need(type(lane)==str and lane in self.children)
        c=self.children[lane]
        if op=='state':
            need(set(o)=={'op','lane'})
            return dict(lane=lane,state=c.state())
        if op=='query':
            need(set(o) in ({'op','lane','text'},{'op','lane','text','expected'}))
            if 'expected' in o:need(type(o['expected'])==dict)
            return dict(lane=lane,**c.answer(o['text'],o.get('expected')))
        # Published root is immutable. Updates use a per-lane compare and swap.
        c.require(o['expected'])
        field={'fork':'name','add':'group','drop':'index','undo':None}[op]
        need(set(o)=={'op','lane','expected'}|({field} if field else set()))
        if op=='fork':
            name=clean(o['name'],40)
            need(name not in self.children and len(self.children)<8)
            self.children[name]=c.daughter()
            return dict(lane=name,state=self.children[name].state())
        need(lane!='parent')
        if op=='add':state=c.change(o['expected'],append=o['group'])
        if op=='drop':state=c.change(o['expected'],drop=o['index'])
        if op=='undo':state=c.change(o['expected'],undo=True)
        return dict(lane=lane,state=state)
    def dispatch(self,b):
        try:
            need(0<len(b)<=1048576)
            result=self.handle(parse(b))
        except (TypeError,ValueError,KeyError,AttributeError,IndexError,OverflowError,RecursionError,subprocess.TimeoutExpired):
            result={'status':'rejected'}
        return dict(result,authority='DENY_ALL',external_actions=0)

def main():
    deps,m=map(Path,sys.argv[1:3])
    digest=sys.argv[3]
    need(m.stat().st_size<=8388608)
    data=m.read_bytes()
    need(sha(data)==digest)
    with open_image(deps.resolve(),data) as cell:
        f=Family(cell)
        for _ in range(8192):
            line=sys.stdin.buffer.readline(1048577)
            if not line:break
            result=f.dispatch(line)
            print(pack(result).decode(),flush=True)
            if len(line)>1048576:break
if __name__=='__main__':main()
