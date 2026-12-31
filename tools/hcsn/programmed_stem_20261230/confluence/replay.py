"""Replay frozen views and compare commands and answers after inference."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'story_frames'),str(D.parent/'story_math')]
from reader import Readout,DecimalRead,h,OPS
from predict_frames import execute,old,f,pack
files={'sv/views/hold.json':'a8a83ad8e7e31bb61c75d8d6fcd0eecff9ca2b755a462afef010185c1ef6c989',
       'sv/hold.sealed':'48162ad6f7280153bdbe9c5ce0d8bc56f6cf96aff99b2a9b7f7d86283ea75cef',
       'frames/input':'76220b566463353daad2abca6c639f112a36b60c07e8b78e69c1227ab55561f2',
       'frames/pred':'ad0a8914a99cbf2bd391e5c4971cd3ca65d683edb20937c599777a54e086b2e2'}
def checked(work,name):
    b=(work/name).read_bytes()
    assert h(b)==files[name]
    return json.loads(b)
def replay(work,m):
    rg=old.Roles()
    prev=[];main=[];cache={}
    for b,q in checked(work,'sv/views/hold.json'):
        c=rg.choose(b,q)
        op=OPS[m.previous[c.row,c.col]] if c.pair else 'stop'
        cmd=[op,*c.pair] if op!='stop' else []
        prev.append([cmd,m.run(*cmd) if cmd else None])
    cell=DecimalRead(m)
    for t in checked(work,'frames/input'):
        p=f.shared(t,rg,True)
        main.append(execute(cell,cache,p,m.decisions,'main'))
    left=[[v['guard']['command'],v['guard']['answer']] for v in checked(work,'sv/hold.sealed')['events']]
    right=checked(work,'frames/pred')['events']['main']
    def compare(a,b,i):
        live=[z[i] for z in a]
        return dict(rows=len(a),answers=sum(x!=None for x in live),exact=sum(x==y for x,y in zip(a,b,strict=True)),
           stream=h(pack(a)),reference=h(pack(b)),answer_changes=sum(x[i]!=y[i] for x,y in zip(a,b,strict=True)))
    return dict(input_digest=m.digest,historical=compare(prev,left,1),main=compare(main,right,0),
             clocks=rg.calls,decimal_keys=len(cache),sources=files)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    work=Path(sys.argv[1])
    r=replay(work,Readout.open(work/'confluence/decoded.u8'))
    print(json.dumps(r,sort_keys=True,indent=1))
    for x in ('historical','main'):assert r[x]['stream']==r[x]['reference']
