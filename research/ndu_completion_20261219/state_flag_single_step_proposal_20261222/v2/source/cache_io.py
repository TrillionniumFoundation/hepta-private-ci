"""Read exactly twelve baseline members per old archive; create-only output helpers."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np
from model_bridge import need,raw,same
from proposal_math import cached,propose

FIELDS=('ids','quality','reward','physical_p0_probability','physical_pt_probability','physical_pit_probability',
        'p0_logits_0','p0_logits_1','p0_logits_2','p0_actions_0','p0_actions_1','p0_actions_2')
SHAPES=((32,),(32,320),(32,320),(32,10),(32,10,10),(32,10,10),
        (32,10,3),(32,10,10,3),(32,10,3),(32,10,3),(32,10,10,3),(32,10,3))


def write_json(path,value):
    with path.open('x',encoding='utf-8') as f:
        json.dump(value,f,sort_keys=True,separators=(',',':'),allow_nan=False)
        f.write('\n');f.flush();os.fsync(f.fileno())


def write_arrays(path,arrays):
    values={k:(v.detach().cpu().numpy() if hasattr(v,'detach') else v) for k,v in arrays.items()}
    need(all(isinstance(v,np.ndarray) and not v.dtype.hasobject for v in values.values()),'plain_arrays')
    with path.open('xb') as f:
        np.savez_compressed(f,**values);f.flush();os.fsync(f.fileno())


class Journal:
    def __init__(self,path):self.stream=path.open('x',encoding='utf-8');self.rows=0
    def append(self,value):
        self.stream.write(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
        self.stream.flush();os.fsync(self.stream.fileno());self.rows+=1
    def close(self):self.stream.close()


def load_seed(bindings,seed,data,work):
    old=bindings['baseline_cache'][str(seed)];need(len(old['batch_files'])==16,'sixteen_fixed_batches')
    batches=[];values=[]
    for index,entry in enumerate(old['batch_files']):
        start=index*32;path=Path(entry['path'])
        need(path.name=='BATCH_'+str(start).zfill(3)+'.npz','ordered_baseline_batch')
        with work.phase('baseline_cache_decode'),np.load(path,allow_pickle=False) as f:
            need(set(FIELDS).issubset(f.files),'baseline_fields_present')
            row={name:f[name].copy() for name in FIELDS}
        work.count('cached_npz_decodes');work.count('selected_cached_members',12)
        for name,shape in zip(FIELDS,SHAPES):
            a=row[name];dtype=np.int64 if name=='ids' else np.float64
            need(a.shape==shape and a.dtype==dtype and np.isfinite(a).all(),'cached_layout:'+name)
        same(data['id'][start:start+32],row['ids'],'input_ids')
        need(((0<=row['quality'])&(row['quality']<=1)).all(),'cached_quality_range')
        work.count('leaf_quality_values',32*320)
        with work.phase('cached_exact_reference'):
            for i in range(32):
                physical=[row['physical_'+n+'_probability'][i] for n in ('p0','pt','pit')]
                actor=[row['p0_actions_'+str(j)][i] for j in range(3)]
                values.append(cached(physical,actor,row['reward'][i]))
                work.count('proposal_Pstar_node_vectors',141)
        batches.append(row)
    with work.phase('single_proposal'):proposal=propose(values)
    return dict(batches=batches,values=values,proposal=proposal)


def baseline_check(tree,quality,reward,logits,probabilities,cache):
    for name in ('p0','pt','pit'):same(tree[name],cache['physical_'+name+'_probability'],name)
    for j in range(3):
        same(logits[j],cache['p0_logits_'+str(j)],'logits_'+str(j))
        same(probabilities[j],cache['p0_actions_'+str(j)],'actor_'+str(j))
    same(quality,cache['quality'],'quality');same(reward,cache['reward'],'reward')


def file_manifest(root,exclude=('MANIFEST.json',)):
    rows=[]
    for path in sorted(root.rglob('*')):
        if path.is_dir():continue
        rel=path.relative_to(root).as_posix()
        if rel in exclude:continue
        need(path.is_file() and not path.is_symlink(),'ordinary_output_member')
        h=hashlib.sha256();size=0
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk);size+=len(chunk)
        rows.append(dict(path=rel,bytes=size,sha256=h.hexdigest()))
    write_json(root/'MANIFEST.json',dict(schema='hepta.scalar-c.output-manifest.v1',files=rows))
    return rows
