"""Trusted local reader for a fixed sealed input and the two transfer studies."""
import hashlib, io, json, sys
from pathlib import Path
import numpy as np
import torch
from tools.hcsn.event_encoder_task_20261228.models import Classifier
from tools.hcsn.event_encoder_task_20261228.shared import source_identities,forward_batches


def need(ok,k):
    if not ok:
        raise ValueError(k)


def h(b):
    return hashlib.sha256(b).hexdigest()


def receive():
    wire=sys.stdin.buffer.read(2000041)
    cursor=io.BytesIO(wire)
    parts=[]
    for _ in range(5):
        n=int.from_bytes(cursor.read(8),'big')
        need(0<n<=2000000,'length')
        raw=cursor.read(n)
        need(len(raw)==n,'record size')
        parts.append(raw)
    need(not cursor.read(1) and len(wire)<=2000040,'trailing bytes')
    return h(wire),parts


def restore(seed,raw):
    model=Classifier('hcsn_full',seed).eval()
    tensors={}
    with np.load(io.BytesIO(raw),allow_pickle=False)as source:
        expected=model.state_dict()
        need(sorted(source.files)==sorted(expected),'fields')
        for name,t in expected.items():
            a=source[name]
            need(tuple(t.shape)==a.shape and a.dtype==np.float32 and np.isfinite(a).all(),'parameter')
            tensors[name]=torch.from_numpy(a.copy())
    model.load_state_dict(tensors,strict=True)
    return model.requires_grad_(False)



def body_key(model):
    # All instances are constructed by restore() from this one fixed implementation.
    need(type(model) is Classifier and model.arm=='hcsn_full' and model.width==64,'fixed model')
    need(not any(m.training for m in model.modules()),'evaluation only')
    need(not any(q.requires_grad for q in model.parameters()),'frozen')
    fields=[]
    for name,tensor in model.body.state_dict().items():
        need(tensor.device.type=='cpu','fixed implementation')
        a=tensor.numpy()
        fields.append((name,a.dtype.str,a.shape,a.tobytes()))
    need(fields,'body parameters')
    return tuple(fields)


def group_models(networks,share):
    if not share or len(networks)==1:
        return list(range(len(networks)))
    keys={}
    return [keys.setdefault(body_key(model),i)for i,model in enumerate(networks)]


class Fold:
    def __init__(self,groups,inputs):
        self.groups=groups
        self.input=inputs
        self.slots={}
        self.calls=0
        self.peak=0

    def one(self,seed,model):
        group=self.groups[seed]
        if group==seed:
            with torch.inference_mode():
                value=forward_batches(model,self.input,features=True).numpy().copy()
            value.flags.writeable=False
            self.calls+=1
        else:
            value=self.slots[group]
        if group in self.groups[seed+1:]:
            self.slots[group]=value
        else:
            self.slots.pop(group,None)
        self.peak=max(self.peak,sum(a.nbytes for a in self.slots.values()))
        return value

    def summary(self):
        need(not self.slots and self.calls==len(set(self.groups)),'fold lifetime')
        return dict(total=len(self.groups),calls=self.calls,reused=len(self.groups)-self.calls,
                    peak_retained_bytes=self.peak)


def task(path,dataset,schema,heads,networks,parts,mode,state,groups):
    spec=schema['datasets'][dataset]
    for src,field in [('windows.npz','windows'),('PLAN_ZH.md','design'),
                      ('study/frozen.json','frozen'),('study/evaluation.json','evaluation')]:
        need(h((path/src).read_bytes())==spec[field],src)
    frozen=json.loads((path/'study/frozen.json').read_bytes())
    prior=json.loads((path/'study/evaluation.json').read_bytes())
    need(frozen['plan']==prior['plan']and prior['frozen']==spec['frozen'],'freeze')
    need(frozen['source']['hepta']==schema['source'],'task codes')
    with np.load(path/'windows.npz',allow_pickle=False)as windows:
        x,y,g=(windows[k]for k in ('x','y','g'))
    n=spec['n']
    counts=np.bincount(g)[1:]
    need(len(counts)==2*n and counts.min()>0,'people')
    hits=np.zeros((len(networks),2*n),dtype=int)
    rows=[]
    stats=[]
    selected=range(n)if mode=='review'else [0]
    for i in selected:
        test=(g-1)//2==i
        train=~(test|((g-1)//2==(i+1)%n))
        a=x[train].astype('float64')
        center=a.mean((0,1))
        scale=a.std((0,1))
        need(np.array_equal([center,scale],frozen['folds'][i]['norm']),'input moments')
        inputs=torch.from_numpy((np.clip((x[test].astype('float64')-center)/scale,-5,5)/5).astype('float32'))
        target=y[test]
        people=g[test]
        work=Fold(groups,inputs)
        for seed,model in enumerate(networks):
            tag=f'hcsn_full_seed{seed}_{state}'
            checkpoint,=[q['checkpoint']for q in frozen['plan']if q['key']==tag]
            need(h(parts[2+seed])==checkpoint['sha256'],'checkpoint')
            name=f'{i}_{tag}'
            meta=prior['rows'][name]
            features=work.one(seed,model)
            pin=h(features.tobytes())
            need(pin==meta['feature_pin'],'exact features '+name)
            prefix=f'{dataset}_{i}_{seed}_'
            value=(features.astype(np.float64)-heads[prefix+'center'])/heads[prefix+'scale']
            logits=np.column_stack((value,np.ones(len(value))))@heads[prefix+'weight']
            z=frozen['rows'][name]['result']
            t=int(heads[prefix+'temperature'].item())
            need(t==z['temperature_index'],'temperature')
            expected=path/'study/test'/(name+'.npz')
            need(h(expected.read_bytes())==meta['result']['archive'],'logit archive')
            pin_z=h(logits.tobytes())
            with np.load(expected,allow_pickle=False)as saved:
                need(h(saved['logits'].tobytes())==pin_z,'exact scores '+name)
            good=logits.argmax(1)==target
            hits[seed]+=np.bincount(people[good],minlength=2*n+1)[1:]
            scaled=logits/schema['temperature'][t]
            ce=(np.logaddexp.reduce(scaled,axis=1)-scaled[np.arange(len(target)),target]).mean()
            need(int(good.sum())==meta['result']['raw']['hits'] and
                 abs(ce-meta['result']['calibrated']['ce'])<1e-11,'score')
            rows.append(dict(key=name,features=pin,logits=pin_z,correct=int(good.sum()),windows=len(target)))
        stats.append(work.summary())
    return dict(stats=stats,records=rows,counts=counts.tolist() if mode=='review'else counts[:2].tolist(),
        hits=hits.tolist() if mode=='review'else hits[:,:2].tolist())


def analyze(mode,state,paths,digest,parts,share):
    torch.set_num_threads(2)
    need(mode in ('review','consume') and state in ('initial','selected')and len(paths)==2,'usage')
    schema=json.loads(parts[1])
    need(schema['source']==source_identities(),'source identities')
    seeds=schema['seeds'] if mode=='review'else [0]
    nets=[restore(s,parts[2+s])for s in seeds]
    # No equality search on the selected catalog. Each distinct seed runs directly.
    groups=group_models(nets,share and state=='initial')
    with np.load(io.BytesIO(parts[0]),allow_pickle=False)as heads:
        need(len(heads.files)==108,'readout tensors')
        tasks={n:task(Path(p),n,schema,heads,nets,parts,mode,state,groups)for n,p in zip(['dsads','mhealth'],paths)}
    result=dict(mode=mode,state=state,wire=digest,tasks=tasks,members=sum(len(t['records'])for t in tasks.values()))
    return result


def main(mode,state,*paths):
    digest,parts=receive()
    print(json.dumps(analyze(mode,state,paths,digest,parts,True),sort_keys=True,allow_nan=False))


if __name__=='__main__':
    main(*sys.argv[1:])
