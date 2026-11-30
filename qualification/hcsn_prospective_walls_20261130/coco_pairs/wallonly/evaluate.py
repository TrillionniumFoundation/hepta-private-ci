"""After freezing all nine models, evaluate known and prospective untouched image galleries."""
import io
import json
from pathlib import Path
import sys
from time import perf_counter
from zipfile import ZipFile
import numpy as np
import torch
from net import WallPair,MODES,ROOT
from seal import HERE,WORK,SEEDS,sha,read
from weights import load_state
sys.path.insert(0,str(ROOT/'independent'))
from rank_reference import independent_scores
from model import Pair

def metrics(net,img,tokens,clocks=None):
    output=[]
    for key,tower,inp in (('image',net.img,img),('caption',net.txt,tokens)):
        start=perf_counter()
        output.append(torch.cat([tower(x) for x in inp.split(64)]).numpy())
        if clocks is not None:clocks[key]=perf_counter()-start
    return output


def raw(ws,images,tokens,clocks=None):
    def norm(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12)
    start=perf_counter()
    vi=images.flatten(1).double().numpy()@ws['image.weight'].numpy().T+ws['image.bias'].numpy()
    vi=norm(vi)
    if clocks is not None:clocks['image']=perf_counter()-start
    start=perf_counter()
    tok=tokens.numpy();tbl=ws['tokens.weight'].numpy();b=ws['text_bias'].numpy()
    vt=np.stack([tbl[idx[idx!=0]].mean(0) if np.any(idx) else np.zeros(32) for idx in tok])+b
    vt=norm(vt)
    if clocks is not None:clocks['caption']=perf_counter()-start
    return vi,vt


@torch.inference_mode()
def main():
    seal=read(HERE/'training-seal.json');sel=seal['selections'];assert len(sel)==9
    for f,h in seal['source_sha256'].items():assert sha(HERE/f)==h
    prior=read(ROOT/'training_seal.json')
    packed=torch.load(ROOT/'checkpoints.pt',weights_only=True,map_location='cpu')
    with ZipFile(ROOT/'direct/direct_weights.zip') as z:
        blob=z.read('raw.pt');s=json.loads(z.read('head_seal.json'))
        import hashlib
        assert hashlib.sha256(blob).hexdigest()==s['rows']['raw']['deployed_sha256']
        raw_weights=torch.load(io.BytesIO(blob),weights_only=True,map_location='cpu')
    gates={};counts={};contrasts={};quote=read(ROOT/'quotes.json');stats={}
    bygroup=ROOT/'working';old=np.load(bygroup/'cohort.npz');new1=np.load(bygroup/'external_512.npz')
    path=WORK/'third_512.npz';new2=np.load(path);meta=read(HERE/'external_source.json')
    assert sha(path)==meta['prepared_sha'] and meta['images']==512 and meta['disjoint_from_entire_original']
    assert len(set(np.concatenate([old['image_ids'],new1['image_ids'],new2['image_ids']])))==2816+512+512
    for tag,data,lo in [('first',old,2304),('second',new1,0),('third',new2,0)]:
        mask=data['owners']>=lo;own=data['owners'][mask]-lo
        img=torch.from_numpy(data['images'][lo:]);tok=torch.from_numpy(data['captions'][mask].astype(np.int64))
        assert len(img)==512 and set(own)==set(range(512))
        counts[tag]={'images':len(img),'captions':len(own)};table={};per={}
        def record(name,arrays):
            report,vec=independent_scores(*arrays,own)
            table[name]={k:v.tolist() for k,v in report.items()};per[name]=vec
        timings={}
        def timing(name):
            if tag!='third':return None
            timings[name]={}
            return timings[name]
        record('cca',raw(raw_weights,img,tok,timing('cca')))
        for seed in SEEDS:
            for arm in MODES:
                name=f'{arm}-{seed}'
                m=load_state(WallPair(arm,2048,quote),name,sel[name]).eval()
                record(name,metrics(m,img,tok,timing(name)))
            for arm in ('price','lif','transformer'):
                name=f'{arm}-{seed}';pred=Pair(arm,2048,quote).eval()
                rec=packed['selected'][name]
                assert rec['raw_weights_sha256']==prior[name]['selected_sha256'] and rec['step']==prior[name]['selected']
                state=packed['weights'][name];shared={k:packed['shared'][k] for k in dict(pred.named_buffers())}
                pred.load_state_dict({**state,**shared}); record('legacy-'+name,metrics(pred,img,tok,timing('legacy-'+name)))
        # Confirm every overlapping pre-existing archived control and panel as an invariant.
        if tag=='first':
            earlier=read(ROOT/'results.json')
            assert np.max(np.abs(np.asarray(table['cca']['mean'])-earlier['cca']['held']['mean']))<1e-11
            for seed in SEEDS:
                for arm in ('price','lif','transformer'):
                    name=f'{arm}-{seed}'
                    assert np.max(np.abs(np.asarray(table['legacy-'+name]['mean'])-earlier['rows'][name]['mean']))<1e-11
        if tag=='second':
            earlier=read(ROOT/'direct/results.json')['panels']['new']['rows']
            assert np.max(np.abs(np.asarray(table['cca']['mean'])-earlier['raw']['mean']))<1e-11
            for seed in SEEDS:
                for arm in ('price','transformer'):
                    assert np.max(np.abs(np.asarray(table[f'legacy-{arm}-{seed}']['mean'])-earlier[f'native-{arm}-bp-{seed}']['mean']))<1e-11
        idx=np.random.default_rng(44091).integers(512,size=(5000,512))
        cc={}
        for cmp in ('no_put','constant','legacy-price','legacy-lif','legacy-transformer','cca'):
            diff=np.mean([per[f'full-{seed}']-per['cca' if cmp=='cca' else f'{cmp}-{seed}'] for seed in SEEDS],axis=0)
            cc[cmp]=dict(mean=diff.mean(0).tolist(),interval=np.quantile(diff[idx].mean(1),[.025,.975],axis=0).T.tolist())
        gates[tag]=table;contrasts[tag]=cc
        if tag=='third':stats=timings
        np.savez_compressed(HERE/f'{tag}-per-image.npz',**per)
        print(tag,counts[tag],'full R5',[table[f'full-{s}']['mean'][1] for s in SEEDS],flush=True)
    result={'third_cpu_encoder_seconds':stats,'gallery_counts':counts,'rows':gates,'paired':contrasts,'training_seal_sha':sha(HERE/'training-seal.json'),
            'third_sha':sha(path),'source_sha':sha(HERE/'external_source.json'),
            'per_sha':{k:sha(HERE/f'{k}-per-image.npz') for k in counts},'evaluation_source_sha':sha(Path(__file__))}
    (HERE/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1);main()
