"""Optional offline check against the two existing local public source trees."""
from pathlib import Path
import hashlib,json,subprocess as sp,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import collect as c
import growth as g
from verify import inputs
def check():
    s,_,index=inputs(D,D,True)
    comp=json.loads((D/'compare.json').read_bytes())
    c.need(c.cmd('git','rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[c.C,c.TREE],'original Git identity')
    ix=g.index(g.S)
    c.need(g.tree(ix).hex()==g.STAGED,'comparison tree')
    for f,d in comp['files'].items():
        b=c.obj(f);stage=(g.S/f).read_bytes();item=ix
        for part in f.split('/'):item=item[part.encode()]
        c.need(c.mark(b)==d['source'] and c.mark(stage)==d['other'] and c.mark(stage)['blob']==item[1].hex(),'declared source file '+f)
    c.need(c.sha(c.B.read_bytes())==c.CLI,'ordinary executable')
    c.need(c.sha((c.X/'build-verified97.json').read_bytes())==s['build_receipt'],'build projection')
    c.need(c.obj(c.DIR+'/native.json')==(D/'corpus/native.json').read_bytes(),'archived record')
    for i,p in enumerate(s['packets'],1):
        c.need(c.obj(c.DIR+'/'+p['path'])==(D/f'corpus/h{i}.pnp1').read_bytes(),'public packets')
    for name in g.FILES:c.need(c.obj(g.ARCH+'/'+name)==(D/'growth'/name).read_bytes(),'growth artifact '+name)
    print('OK',len(comp['files']),'source file pairs, 7 ordinary packets and 1 growth packet',index['source'])
if __name__=='__main__':check()
