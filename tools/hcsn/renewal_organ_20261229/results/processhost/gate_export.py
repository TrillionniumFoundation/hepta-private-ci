"""Freeze portable integer gates and lexical roles from the original CPU reference.
Run inside a new private copy of the tools with the five named artifacts.
"""
import os,sys,json,hashlib,base64,struct
from pathlib import Path
os.umask(0o077)
os.environ['OPENBLAS_NUM_THREADS']='1'
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
from process_guarded import start,write,local,gate_blob,freeze,COEFS,FEATURES,BIAS,TARGETS,compile_gate,score,Gate,Tracker,variant,bits
from process_readout import bank_file
def guard(ok):
    if not ok:raise ValueError("source or field identity")
def sha(b):return hashlib.sha256(b).hexdigest()
def create(path,b):
    if not path.exists():
        with path.open('xb') as f:f.write(b)
    guard(path.read_bytes()==b)
    return dict(bytes=len(b),sha256=sha(b))
def dump(p,d):
    return create(p,(json.dumps(d,sort_keys=True,indent=1)+'\n').encode())
def export():
    for name,h in [('process_readout.json','9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae'),
                   ('selector.json','0c4264d93ae6249074f8330f6faec3572d488d9defd7d62c4e99bcc2a106a7b5'),
                   ('lexical_head.json','ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781'),
                   ('eventfield.b64','8c0e1fe4a61828aa8344f3ee21f577db79f00675fd9cc2e37d019616e7d786ee'),
                   ('story_admitted.json','1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582')]:
        guard(sha((P/name).read_bytes())==h)
    parent,p,e=start(P/'story_admitted.json',P/'lexical_head.json',P/'eventfield.b64')
    updated,a=local(parent,p,e)
    guard(sha(freeze(updated))=='081b89bf53c6b19ee7fb346ff00617b63da4d05a94a51a8f901c619a674811b4')
    guard((P/'selector.json').read_bytes()==gate_blob()and (P/'process_readout.json').read_bytes()==bank_file())
    vals,cert=write(parent,p,e)
    old,child,guarded=(json.loads(x)for x in (bank_file(),freeze(updated),gate_blob()))
    checks={}
    bank=bytearray()
    def put(s):bank.extend((s+'\n').encode('ascii'))
    put('PHG1')
    for name,f in [('parent',old),('proposal',child),('selector',guarded)]:
        put(' '.join(map(str,[f.get('bias',0),*f['coefficients']])))
        checks[name]=[]
        for depth in (24,30,38):
            _,q=compile_gate(bank_file()if f is old else freeze(updated)if f is child else gate_blob(),depth)
            checks[name].append(q)
    for k in ('stop','exclude','transfer'):put(' '.join(parent[k]))
    roles={i:k for k,i in parent['roles'].items()}
    put(' '.join(roles[i] for i in range(1,len(roles)+1)))
    put(str(len(parent['dictionary'])))
    for k,v in sorted(parent['dictionary'].items()):put(k+' '+str(v))
    put(str(len(parent['transition'])))
    for k,v in sorted(parent['transition'].items()):put(k+' '+str(sum(b<<i for i,b in enumerate(v))))
    guard(all(i==x for i,x in enumerate(p.code)))
    for mask in [24,63]:
        q=variant(parent,mask)['weights']
        put(' '.join(str(i+2*j)for i,j in q))
    guard(len(bank)<32000)
    meta=dict(material=create(P/'process_gates.bin',bytes(bank)),certificate=cert,checks=checks,names=FEATURES,
              program={f.name:sha(f.read_bytes())for f in sorted(P.glob('*.py'))if f.name.startswith(('process_','core_','eventfield','lexical','story_','mq_'))})
    return parent,p,e,vals,meta
if __name__=='__main__':
    *_,meta=export()
    print(dump(P/'gate_export.json',meta),meta['material'],meta['certificate']['checks'][0])
