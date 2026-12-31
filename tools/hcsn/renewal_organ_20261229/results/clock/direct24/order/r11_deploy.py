"""Install only for a fresh 64-step stream following a separate admissible block."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_route import Monitor,moments,sha,need
from r11_tail import SELECT
from r11_test import fields,next_table,c
from r10_release import live,f
from r10_load import CHILD,receipt
PINS={'r11_uniform.json':'4ade877b55f6696f59247c95f056744e2b92c0b20ef291bdbef915e6aee337ad',
      'r11_local.json':'72f9f771dce1354bacacb1b5ca67cf39f2c82ea736ef038427ed2612b13072e4',
      'r11_grade.json':'3c10e4e618494cd0cb3035076adb788eecbf0ffb7c64b514a0f93aa7a9b4e216'}
def reviewed(k):
    raw=(HERE/k).read_bytes()
    need(sha(raw)==PINS[k],'receipt')
    return json.loads(raw)
def main():
    v=reviewed('r11_uniform.json')
    w=reviewed('r11_local.json')
    t=reviewed('r11_grade.json')
    need(v['toggles']==SELECT and all(v['expanded'][k]['passed']and w[k]['minimum']>0 and
          w[k]['conditional']<10**9 for k in ('vs_r9','vs_r10')),'uniform test')
    need(len(t)==26 and all(value for z in t.values()for k,value in z.items()if k.endswith('_ok')),'historical check')
    v9,v10=fields()
    v11=next_table(v10,[SELECT,[],[]])
    before=live.install(f.origin()[-1],v10)
    changed=live.install(f.origin()[-1],v11)
    need(receipt()['after']==sha(before),'R10 field')
    edits=c.edits(before,changed)
    need(c.apply(changed,edits)==before and set(edits)<=set(live.FREE),'reversible')
    need(set(live.decode(changed))^set(live.decode(before))==set(SELECT),'new support')
    return dict(checked=PINS,cell=CHILD,previous=sha(before),sha256=sha(changed),
               count=list(map(len,v11)),flips=len(edits),bytes=len(changed),u8_hex=changed.hex())
def field(cell):
    z=json.loads((HERE/'r11_weights.json').read_bytes())
    need(cell.identity==CHILD and z==main(),'child binding')
    return bytes.fromhex(z['u8_hex'])
class Controller:
    # The caller must provide a trusted sensor contract and disjoint, earlier calibration data.
    def __init__(self,cell):
        self.cell=cell
        self.monitor=Monitor()
        self.active=None
    def calibrate(self,batches,*,assumptions=False):
        self.active=None
        if assumptions is not True:return 'unidentified'
        totals=[0,0,0];n=0
        for X in batches:
            vals=moments(X)
            for j,x in enumerate(vals):totals[j]+=x
            n+=len(X)
        decision=self.monitor.inspect(totals,n,assumptions=True)
        if decision=='eligible':self.active=field(self.cell)
        return decision
    def run(self,observations):
        if self.active is None:return None
        need(len(observations)==64,'64-step scope only')
        st=self.cell.initial(),0
        for sign in observations:st=live.step(self.cell,st,sign)
        return live.query(self.cell,st,self.active)
    def clear(self):self.active=None
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
