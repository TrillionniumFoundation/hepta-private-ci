"""All five candidates are equally available to the worker, without future observations."""
from pathlib import Path
import sys,ast
from oracle import bank
from series import HERE,sha,SCRIPT
sys.path.insert(0,str(HERE.parent/'o'))
import dual
from dual import subs,worker as baseline

def construct(repo,assets,size):
    raw,_=baseline(repo,assets,size)
    t=raw.decode()
    line=next(x for x in t.splitlines() if x.startswith('MATERIAL='))
    material=ast.literal_eval(line.split('=',1)[1])
    ids,options=bank(repo,size)
    for opt in options:
        patch=(assets/'pred'/f"{size}.s{opt['successes']}.f32").read_bytes()
        assert sha(patch)==opt['patch_sha256']
    assert set(material)=={'size','ids','factor','factor_sha256','patch','patch_sha256'}
    for key in ['patch','patch_sha256']:del material[key]
    material.update(ids=ids,options=options)
    t=subs(t,(line,'MATERIAL='+repr(material)),
        ("require([self.weights,self.heads]==MATERIAL['ids'][generation-1],'physical identity')",
         """if generation==1:
            expected=MATERIAL['ids'][0]
        else:
            pick=MATERIAL['options'][self.choice]
            expected=[pick['weights_sha256'],pick['seven_heads_sha256']]
        require([self.weights,self.heads]==expected,'physical identity')"""),
        ('    def switch(self):','    def switch(self,s):'),
        ("self.tensors['heads.PRED.bias'][0],3)","self.tensors['heads.PRED.bias'][0],s)"),
        ("require(dig(row)==MATERIAL['patch_sha256'],'HIA exact bytes')","""self.choice=s
        require(dig(row)==MATERIAL['options'][s]['patch_sha256'],'HIA exact bytes')"""))
    score=(HERE/'score.py').read_bytes()
    assert sha(score)==SCRIPT
    t=t[:t.index('def run():')]+'def score('+score.decode().split('def score(')[1]+'\n'+(HERE/'worker.in').read_text()
    compile(t,'model','exec')
    assert 'SERIES' not in t and 'reference.json' not in t and 'score_source' not in t
    return t.encode(),ids
