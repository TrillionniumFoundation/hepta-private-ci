"""Optional provenance check against seven original Git objects. Reads no executable files."""
from pathlib import Path
from hashlib import sha1,sha256
from fractions import Fraction as F
import io,sys,gzip,json
import numpy as np
HERE=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError('Bayes input mismatch')
def main(root):
    data=(HERE/'bayes_inputs.json').read_bytes()
    check(sha256(data).hexdigest()=='fa99812438a7e05a3f3a29f2bc17560dedb26e8c48389f8f09805f1474700e95')
    doc=json.loads(data)
    raw={}
    for key,oid in doc['git'].items():
        p=root/oid
        check(p.is_file() and not p.is_symlink() and p.stat().st_size<2_000_000)
        b=p.read_bytes()
        check(sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
        raw[key]=b
    proof=json.loads(raw['R12753'])
    check(gzip.decompress(raw['P8854'])==raw['R12753'])
    check(proof['binding_sha256']==sha256(raw['R12739']).hexdigest())
    source=json.loads(raw['R12805'])
    check(source['state_weights_sha256']==sha256(raw['P400']).hexdigest())
    check(source['model_digest']==proof['model_digest']==json.loads(raw['R12739'])['model_digest'])
    with np.load(io.BytesIO(raw['P400']),allow_pickle=False)as f:
        check(f['event_weights'].ravel().tolist()==doc['event_weights'])
    meta=json.loads(raw['R12804'])
    check(meta['horizon']==3 and not meta['learned_parameter_count'])
    with np.load(io.BytesIO(raw['P399']),allow_pickle=False)as f:
        for k in f.files:
            spec=meta['tensors'][k]
            check(list(f[k].shape)==spec['shape']and f[k].dtype.str==spec['dtype'])
        for k in ['alpha_3','action_3']:check(f[k].ravel().tolist()==doc[k])
        w=f['transition'][:,None,:,:]*f['emission'].T[None,:,None,:]
        check(w.ravel().tolist()==doc['event_weights'])
        max_error=F(0)
        values=[[F(0),F(0)]]
        for step in (1,2,3):
            old,values=values,[]
            for j,a in enumerate(f['action_'+str(step)]):
                br=f['children_'+str(step)][j]
                vals=[F(f['reward'][a,s])+F(f['discount'][a])*sum(F(w[a,o,s,t])*old[br[o]][t]for o in range(2)for t in range(2))for s in range(2)]
                values.append(vals)
                max_error=max(max_error,*(abs(x-F(v))for x,v in zip(vals,f['alpha_'+str(step)][j])))
        check(max_error<F(1,2**40))
    single=[[a['arguments'][0],a['arguments'][1],a['arguments'][2],a['native_q24']]for a in proof['one_step_results']]
    traces=[dict(init=e['initial_q24'],type=e['schedule'],events=[[2*x['action']+x['observation'],x['native_q24']]for x in e['trajectory']])for e in proof['episodes']]
    check(doc['single']==single and doc['traces']==traces)
    print(json.dumps(dict(git_objects=len(raw),single=len(single),traces=len(traces),max_alpha_error=float(max_error))))
if __name__=='__main__':main(Path(sys.argv[1]))
