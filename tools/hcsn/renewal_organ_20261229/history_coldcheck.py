"""Safe numerical and storage checks only. Never import a checkpoint or extract archive paths."""
from pathlib import Path
import json, hashlib, argparse, io, zlib, tarfile, zipfile, re, itertools, statistics
from fractions import Fraction as F

def check(value):
    if not value:raise ValueError('integrity or comparison')

def git(b):
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()

def digest(b):return hashlib.sha256(b).hexdigest()

def blocks(z):
    check(len(z.infolist())<128 and sum(f.file_size for f in z.infolist())<12*1024**2)
    for f in z.infolist():
        check(f.compress_type in (0,8)and 0<=f.file_size<=524288 and not f.flag_bits&1)
        yield f

def run(ids,cache):
    def read(k):
        oid=ids[k];f=cache/oid
        check(re.fullmatch('[a-f0-9]{40}',oid) and not f.is_symlink() and f.is_file() and f.stat().st_size<524288)
        b=f.read_bytes();check(git(b)==oid)
        return b
    raw=b''.join(read('P'+str(i))for i in range(1223,1238))
    check(len(raw)==7071204 and git(raw)==ids['P1222'])
    storage={}
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        files={Path(f.filename).name:f for f in blocks(z)}
        check(len(files)==len(z.infolist())==25)
        info=json.loads(z.read(files['seal.json']))
        measured={}
        for name,r in info['fits'].items():
            check(re.fullmatch(r'(lif|literal|sdpa|smooth)-(137|311|557)',name) and r['first_nonzero_grad_elements']>0)
            check(set(r['checkpoints'])=={'time12','updates78'})
            for idx,c in r['checkpoints'].items():
                f=files[name+'-'+idx+'.pt'];b=z.read(f)
                check(digest(b)==c['sha256'])
                # Inspect numbered storage bytes only. No pickle, object decoding, or dynamic evaluation.
                with zipfile.ZipFile(io.BytesIO(b))as inner:
                    data={f.filename.rsplit('/',1)[-1]:inner.read(f) for f in blocks(inner)
                          if re.fullmatch('[^/]+/data/[0-9]+',f.filename)}
                    check(len(data)in (43,54))
                    storage[name,idx]=data
            x,y=storage[name,'time12'],storage[name,'updates78']
            check(x.keys()==y.keys())
            measured[name]=dict(storage_entries=len(x),storage_bytes=sum(map(len,x.values())),
                identical_storage_entries=sum(x[k]==y[k]for k in x),
                identical_storage_bytes=sum(len(x[k])for k in x if x[k]==y[k]),
                largest_storage_bytes=max(map(len,x.values())),parameters_reported=r['parameters'],
                nonzero_gradient_elements_reported=r['first_nonzero_grad_elements'])
    panel={}
    for m in ['lif','literal','smooth','sdpa']:
        fits=[info['fits'][m+'-'+str(i)]for i in (137,311,557)]
        result={}
        for idx in ('updates78','time12'):
            rows=[f['checkpoints'][idx]for f in fits]
            result[idx]=dict(steps=[e['steps']for e in rows],
                  mean_dev_nll=statistics.fmean(e['development']['nll']for e in rows),
                  mean_dev_top1=statistics.fmean(e['development']['top1']for e in rows))
        panel[m]=result
    def tgz(k):
        b=read(k)
        de=zlib.decompressobj(wbits=31);raw=de.decompress(b,33554432)
        check(de.eof and not de.unused_data and not de.unconsumed_tail)
        return tarfile.open(fileobj=io.BytesIO(raw),mode='r:')
    def entries(k):
        with tgz(k)as t:
            for i,f in enumerate(t):
                check(i<128 and f.size<2**22)
                n=f.name.split('/')[-1]
                if f.isfile()and not f.sparse and n in ('QUALIFICATION.json','RECORDS.json','RESULT.json','BASELINE.json'):
                    yield n,json.loads(t.extractfile(f).read())
    fixture=[]
    for k in ('P8412','P8413'):
        ev=dict(entries(k));base=ev['BASELINE.json'];rr=ev['RECORDS.json']
        check(base['synthetic_engineering_fixture_only'] and rr[0]['control']=='archive_roundtrip')
        fixture.append(dict(tests=ev['RESULT.json']['tests'],cases=len(rr),sealed=base['sealed_gate_checkpoints'],
               missing=len(base['missing_gate_checkpoints']),retained=len(base['retained_files']),members=rr[0]['members'],
               mismatches=rr[0]['mismatches']))
    legacy=rr[1]
    check(legacy['control']=='legacy_recovery'and not legacy['complete']and not legacy['missing_gate_scores_created'])
    items=[x for name,x in entries('P1242')if name=='QUALIFICATION.json']
    q=next(r for r in items if 'cases'in r);pr=next(r for r in items if 'journal_audit'in r)
    u,v=[q[k]['weights']for k in ('actual_bank_before','actual_bank_after')]
    diff=[[i,j]for i in range(4)for j in range(65)if u[i][j]!=v[i][j]]
    check(diff==[[1,63],[2,63],[3,63]]and [r[63]for r in v]==q['applied_price_coefficients'])
    check(all(x['report']['accepted'] and x['report']['optimizer_steps']==x['report']['model_gradient_evaluations']==0 for x in q['cases']))
    check(pr['physical_events']==2 and pr['generations']==[1,2,3])
    def endpoint(w):return sum(F(x)*k for x,k in zip(w,[1,2,10,1]))
    Q=2**24
    panel2={}
    for key,weights,target in [('bank',q['applied_price_coefficients'],q['price_target'][1]),
                               ('provider',pr['applied_coefficients'],pr['endpoint'][1]),
                               ('other_document',[0.,.06495327102803738,.05414953271028036,.12859813084112148],.8)]:
        ticks=[round(F(x)*Q)for x in weights]
        gap=round(F(target)*Q)-int(endpoint(ticks))
        candidates=[(a,b,c)for a,b,c in itertools.product(range(-2,3),repeat=3)if 2*a+10*b+c==gap]
        best=min(candidates,key=lambda v:(max(map(abs,v)),sum(x*x for x in v)))
        panel2[key]=dict(materialized_endpoint=str(endpoint(weights)),declared=float(target),
             exact_minus_declared_binary64=str(endpoint(weights)-F(target)),
             q24=ticks,missing_endpoint_ticks=gap,minimum_maximum_tick_change_then_l2=best)
    return dict(reconstructed_from_15_parts=dict(git=git(raw),sha256=digest(raw),bytes=len(raw),checkpoints=len(storage)),
        development_aggregated_from_seal=panel,ridge_reported_dev_nll=info['ridge']['development_nll'],
        static_storage=measured,synthetic_retention=fixture,legacy_missing_created=False,
        bank_shape=[4,65],bank_changed=diff,archive_cases=len(q['cases']),endpoints=panel2,
        upstream_root_values=[pr['roots_before'],pr['roots_after']],actions_reported=pr['actions'],
        executed_archive_code=False,recomputed_training_or_dev_predictions=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path);args=p.parse_args()
    print(json.dumps(run(json.loads(args.index.read_text()),args.cache),sort_keys=True,indent=1))
