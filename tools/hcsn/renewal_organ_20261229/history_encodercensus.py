"""Recalculate two historical CREMA-D dev archives without deserializing checkpoints."""
from pathlib import Path
import argparse,json,math,hashlib,io,tarfile,gzip,zipfile,re
import numpy as np

def check(ok):
    if not ok:raise ValueError("audit failed")

def digest(raw):return hashlib.sha256(raw).hexdigest()
def raw(key):
    ident=ids[key]
    check(re.fullmatch('[0-9a-f]{40}',ident))
    f=cache/ident
    check(not f.is_symlink() and f.is_file() and f.stat().st_size<=3_000_000)
    data=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==ident)
    return data
def rec(i):return json.loads(raw('R'+str(i)))

def logits(data):
    with zipfile.ZipFile(io.BytesIO(data))as z:
        items=z.infolist()
        check(len(items)==1 and items[0].filename=='logits.npy' and items[0].file_size<=400000)
        b=z.read(items[0])
    check(b[:8]==b'\x93NUMPY\x01\x00')
    dims,order,dtype=np.lib.format.read_array_header_1_0(io.BytesIO(b[8:]))
    check(dims==(1147,72)and dtype.str=='<f4'and not order)
    x=np.load(io.BytesIO(b),allow_pickle=False)
    check(np.isfinite(x).all())
    return x

def epoch(m,first,ref):
    blocks=[]
    for i,t in enumerate(m['parts']):
        b=raw('P'+str(first+i))
        check(len(b)==t['bytes']and digest(b)==t['sha256'])
        blocks.append(b)
    b=b''.join(blocks)
    blocks.clear()
    check(digest(b)==m['archive_sha256']and len(b)==m['archive_bytes'])
    with gzip.GzipFile(fileobj=io.BytesIO(b))as f:r=f.read(60_000_001)
    check(len(r)<=60_000_000)
    out={}
    with tarfile.open(fileobj=io.BytesIO(r),mode='r:')as bundle:
        for z in bundle:
            check(z.isfile()and z.size<=12_000_000)
            p=re.fullmatch(r'(stationary|irreversible|returning|lif|sdpa)-(137|311|557)/step(\d+)-dev\.npz',z.name)
            if not p:continue
            k=p[1],int(p[2]);check(k not in out)
            t=ref[z.name]
            x=logits(bundle.extractfile(z).read())
            check(x.size==t['score_count']and digest(x.tobytes())==t['original_logit_sha256']==t['replayed_logit_sha256'])
            out[k]=x.astype(np.float64)
        check(len(bundle.getmembers())==m['native_files']==31)
    check(len(out)==15)
    return out

def distance(x,y):
    def logprob(u):
        a=u-u.max(1,keepdims=True)
        return a-np.log(np.exp(a).sum(1,keepdims=True))
    p=logprob(x);q=logprob(y)
    half=np.logaddexp(p,q)-math.log(2)
    return int(np.count_nonzero(x.argmax(1)!=y.argmax(1))),float(0.5*np.mean((np.exp(p)*(p-half)+np.exp(q)*(q-half)).sum(axis=1)))

def report(recorded):
    early,later=rec(9162),rec(9163)
    ref=rec(9161);recipe=rec(9164);partial=rec(9170)
    check(len(ref['arrays'])==30 and ref['logits']==2477520 and all(ref['arrays'][k]==v for k,v in partial['arrays'].items()))
    check(len(early['parts'])==197 and early['archive_sha256']=='7684e92a789625b6d5a540c2e7c22e8fe133c93db54b058b5542a6a68c8134a5')
    check(len(later['parts'])==199 and later['archive_sha256']=='897969efc407d3d4c2db9ad1a68154281fe6be76eae99078f493a1d8e55e57ef')
    # Recorded only after the independent byte-level run; the default path recomputes every row.
    observed=dict(stationary=[3042,.3227764723],irreversible=[3023,.3462728281],returning=[2921,.3504889057],sdpa=[3060,.4563849790],lif=[3212,.3398048551])
    if not recorded:
        u=epoch(early,5682,ref['arrays']);v=epoch(later,6862,ref['arrays'])
        for arm in recipe['arms']:
            n,j=zip(*(distance(u[arm,s],v[arm,s])for s in recipe['seeds']))
            check(sum(n)==observed[arm][0] and abs(sum(j)/3-observed[arm][1])<1.e-9)
    panels=rec(9166)['panels']
    means={}
    for arm in recipe['arms']:
        values=[]
        for s in recipe['seeds']:
            row=panels[f'{arm}-{s}']
            values.append([[row[k]['quality'][u]for u in ['nll','top1']]for k in sorted((k for k in row if k.isdigit()),key=int)])
        means[arm]=np.mean(values,axis=0).round(10).tolist()
    q=rec(9169);audit=rec(9167)
    check(audit['terminal_sha']==digest(raw('R9169'))and len(q['models'])==audit['models']==36 and audit['all_bitwise_equal'])
    changes={}
    for j,key in enumerate(['epoch1','time120','time900','time2600']):
        values=[]
        for seed in recipe['seeds']:
            base=panels[f'returning-{seed}']
            row=base[sorted((k for k in base if k.isdigit()),key=int)[j]]
            data=[q['models'][f'{seed}-{key}-{method}']['held']['nll']for method in ['parent','forward_grid','scalar_bp']]
            check(abs(row['quality']['nll']-data[0])<1.e-5)
            values.append(data)
        v=np.array(values)
        for l,r,label in [(1,0,'forward_grid-minus-parent'),(2,0,'scalar_bp-minus-parent'),(1,2,'forward_grid-minus-scalar_bp')]:
            d=v[:,l]-v[:,r];bucket=key+'-'+label;published=q['paired'][bucket]
            check(abs(float(np.mean(d))-published['mean'])<1.e-10)
            changes[bucket]=dict(delta_by_seed=d.round(10).tolist(),mean=round(float(np.mean(d)),10),archived_interval=published['interval'])
    return dict(archives=[[m['rung'],m['archive_sha256'],m['archive_bytes'],len(m['parts'])]for m in [early,later]],
        measured_argmax_change_and_js_nats=observed,raw_recomputed_in_this_invocation=not recorded,
        unique_objects=len(ids),development_array_count=30,logits=2477520,held_summary_by_step=means,scalar_changes=changes)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--recorded',action='store_true',help='Use previously measured array aggregates; recheck the eight report files only.')
    args=p.parse_args();ids=json.loads(args.index.read_text());cache=args.cache
    print(json.dumps(report(args.recorded),indent=1,sort_keys=True))
