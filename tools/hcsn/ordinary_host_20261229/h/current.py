"""Apply the ten public hepta-neuron source changes together with H, or after H."""
from pathlib import Path
from hashlib import sha256
import json
import argparse
import runtime
import port
from runtime import integrate

HERE=Path(__file__).resolve().parent

def neuron_files(latest,current):
    info=json.loads((HERE/'current.json').read_bytes())
    left={}
    right={}
    for p,old,(mode,oid) in info['changed']:
        key='codex-rs/'+p
        if not p.startswith('hepta-neuron/src/') or mode!='100644' or '..' in p.split('/'):
            raise ValueError('outside pinned delta')
        if old:
            raw=(latest/key).read_bytes()
            if old!=['100644',port.blob(raw)]:
                raise ValueError('wrong old '+p)
            left[key]=raw.decode()
        elif (latest/key).exists():
            raise ValueError('expected a fresh source path')
        raw=(current/key).read_bytes()
        if port.blob(raw)!=oid:
            raise ValueError('wrong current '+p)
        right[key]=raw.decode()
    return left,right

def delta(roots,previous):
    if previous not in ('g','h'):
        raise ValueError('need G or H trial')
    info=json.loads((HERE/'current.json').read_bytes())
    left,right=neuron_files(roots['latest'],roots['current'])
    src=port.render(left,right).encode()
    if sha256(src).hexdigest()!=info['neuron_patch']:
        raise ValueError('neuron delta')
    if previous=='g':
        src=runtime.delta(roots)+src
        if sha256(src).hexdigest()!=info['g_plus_update']:
            raise ValueError('combined delta')
    return src

def build(roots,previous):
    info=json.loads((HERE/'current.json').read_bytes())
    body=delta(roots,previous)
    signature=dict(candidate_tree=info['with_h'])
    signature['after_'+previous]=info['g_plus_update' if previous=='g' else 'neuron_patch']
    job=integrate.runner.driver(roots['latest'],previous,signature,body,'266_h').decode()
    cases=json.loads((HERE.parent/'g/G.json').read_bytes())['test_cases']
    if cases!=runtime.combined.test_names(roots):raise ValueError('suite changed')
    spec=port.once(integrate.HARNESS,"log=dst/'test_g.log'","log=dst/'test_266_h.log'")
    job=port.once(job,'if __name__=="__main__":','CASES='+repr(cases)+'\n'+spec+'\nif __name__=="__main__":')
    job=port.once(job,'    elif sys.argv[1] in ("check","tests"):', '''    elif sys.argv[1]=="suite":
        record=suite(dst)
    elif sys.argv[1] in ("check","tests"):''')
    job=port.once(job,'apply NEW or check NEW or tests NEW','apply NEW or check NEW or tests NEW or suite NEW')
    compile(job,'H','exec')
    return job.encode()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest','current']:p.add_argument(k,type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--previous',choices=('g','h'),default='g')
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in [*port.REVISIONS,'latest','current']},a.previous)
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
