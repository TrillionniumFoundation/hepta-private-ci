"""Adapt the pinned six-task implementation, without changing its released files."""
from fetch import HERE,UP,put
from pathlib import Path
import sys,json,hashlib
sha=lambda b:hashlib.sha256(b).hexdigest()
BASE={"acquire.py":"c2c10cf4266858f303505a0dfb59b341425a3b763aeb1a0303cfe948515fae11","compile_plan.py":"0b1b335bbd18492e0d03b7d31be5e05265b2ec04d2aba91fd38966e32c893ab5","identity.py":"d509090e0f81e2062f01c84c90e7dfc52c4af1c92b48c4f1db2f21ca0e8a2bfe","model.py":"88b1f64d5a756f3326ef2e8ea4408f99598340106859c169d0243a807794f052","prompts.py":"87c6eaf5b6c1c3409ae2bef5393fb1eefc1109006299505c1cb7d48046211bcc","solver.py":"2b140439ef042177e56835bc269e5f758478ac3e524dfdf16657bc641d620be8","contexts.py":"af5d9fcd3e6512829dd6ddc69b1720659197ce7ae9f7a2888033115fbbe9477f","evaluate.py":"2b0d7cb779c8893a695c76d4b88eda85d5412db7c726d996fc2d9562febf673b"}
TASKS={
 'smol':{
  'W4_assoc_1':[(' kettle',' comet')],
  'W4_assoc_4':[(' lemon',' violin')],
  'W4c_colour_1':[(s,' paint') for s in [' red',' blue',' green']],
  'W4l_late_1':[(' candle',' anchor')],
  'W4m_multi_1':[(' garden',' trumpet'),(' pencil',' volcano'),(' ticket',' glacier')],
  'W5_phrase_1':[(' golden kettle',' anchor')]},
 'olmo':{
  'W4_assoc_2':[(' anchor',' trumpet')],
  'W5_phrase_2':[(' velvet lantern',' comet')]}}
def get(f):
    raw=(UP/f).read_bytes()
    assert sha(raw)==BASE[f],f
    return raw.decode()
def change(s,old,new):
    assert s.count(old)==1,old
    return s.replace(old,new)
def build(key):
    assert __debug__ and key in TASKS
    dst=HERE/key
    r,=[q for q in json.loads((HERE/'models.json').read_bytes()) if q['slug']==key]
    assert r['rev'] in (dst/'acquire.py').read_text()
    pre=key=='smol'
    p=get('prompts.py')
    p=p[:p.index('TASKS=')]+'TASKS='+repr(TASKS[key])+'\n'+p[p.index('FIT='):]
    p=change(p,"    if name.startswith('W5'):",'''    nouns=[v if ' '+v not in {a for a,b in pairs} else 'notebook' for v in nouns]
    if name.startswith('W5'):
        adjective,noun=pairs[0][0].split()''')
    p=change(p,"+' ladder' for j","+ ' '+noun for j")
    p=change(p,"p+' silver '+nouns","p+' '+adjective+' '+nouns")
    put(dst/'prompts.py',p)
    l=get('model.py')
    l=change(l,"self.meta['depth']==24 and self.h==896", "self.meta['depth']==32 and self.h==960" if pre else
                         "self.meta['depth']==16 and self.h==2048")
    l=change(l,"[' ladder',' kettle',' silver',' paint',' violin',' trumpet',' anchor']",
        repr(sorted({t for ps in TASKS[key].values() for _,t in ps})))
    l=change(l,'        net,info=',"""        if self.tok.pad_token_id is None:
            assert self.tok.eos_token_id is not None
            self.tok.pad_token=self.tok.eos_token
        net,info=""")
    if not pre:
        l=change(l,"self.layer.post_attention_layernorm,'r'","self.layer.mlp,'r'")
        l=change(l,'return z[1]+self.proj(z[0])','return z[1]+self.layer.post_feedforward_layernorm(self.proj(z[0]))')
    put(dst/'model.py',l)
    c=get('compile_plan.py')
    c=change(c,'m.h==896 and m.d==4864','m.h==960 and m.d==2560' if pre else 'm.h==2048 and m.d>2048')
    c=change(c,"'alignment.json','smoke.json']","'alignment.json','smoke.json','generation.json','postnorm.py']")
    if not pre:
        c=change(c,"vec,r,note=target(z[2][:k].float().numpy(),on,output,ids,m.eps)",
                 "from postnorm import ray\n    vec,r,note=ray(m,z,k,on,output,ids)")
    put(dst/'compile_plan.py',c)
    for f in ('identity.py','solver.py','contexts.py'):put(dst/f,get(f))
    for f in ('postnorm.py','PROTOCOL.zh.md'):
        put(dst/(f if f.endswith('.py') else 'PROTOCOL.md'),(HERE/f).read_text())
    record=dict(sources=BASE,key=key,base=r['rev'],code={n:sha((HERE/n).read_bytes())
        for n in ('fetch.py','build.py','postnorm.py','PROTOCOL.zh.md','models.json')})
    put(dst/'generation.json',json.dumps(record,sort_keys=True)+'\n')
if __name__=='__main__':build(sys.argv[1])
