"""Offline arithmetic on the original P458 and both fixed P462 extensions.

Standard library only. No book text, imported training code or model execution.
"""
from fractions import Fraction as F
from pathlib import Path
import ast
import base64
import hashlib
import json
import math
import runpy
import struct
import zlib

ROOT=Path(__file__).resolve().parent.parent
SEEDS=(2931,2932,2933)
BOOKS=(12,1342,84)
ORDER=(('hcsn',3),('gru',3),('hcsn',10),('gru',10))
STEPS=(0,100,200,300,400)
NAMES=['hcsn_003','gru_003','hcsn_010','gru_010','bigram']
FILES={
 'work442/run442.py':'21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b',
 'work442/source442.json':'327cea9a1d7624ed793073ca6c9f1aac62c567cc59f687d903bc1c6b3f040b2e',
 'work450b/control447.b64':'7df95f8aada0988ad28e6c2dcc49e7609f8952bfa241b7c13cfbf18f96a3ef9b',
 'work451/verify451.py':'3d0738eb3272c95f0c10346bf2ca7523de006abfe9dda9e2317cb10a3f133f20',
 'work453/control442.b64':'138f02068c6a4f8b3237fd6f1b0b4b06984bf3a2a03a60b0d150b6e404bb0b9a',
 'work456/matrix456.b64':'c36abd0880f3669f61df46d15c0d905b40814af977fbab00df18c9545e5bed67',
 'work458/PROTOCOL458.md':'8178e0c6834c73ad803551280c2ca7a141a753eefb3d3d78f12aebb9702a3253',
 'work458/editions458.json':'7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a',
 'work458/transfer458.b64':'7ca3f05510efa637e2fcfd843a1c7b566530505ffdf81bd6199ebc14d4f0ba00',
 'work458/transfer458.py':'ecd29d285573a74db3f7edad79268b70b7b8ed56152f2ef61394ee2ad90efbe6',
 'work459/results459.json':'d08db7198e148d99a56c151569a7975958557f31f806ccdac3c8efdd0f4db5b4',
 'work461/matches461.json':'71f7bc0fc1dba3a1c7345455f5c41db1cd7264d27997d2802eea419512c1ca7e',
 'work461/results461.json':'99ea27bbfbc92d86f7ddd6c09c6d26951268e66238140cf47737c3000b45ee0c',
 'work462/PLAN462.md':'38f96ae15c018f4af545b2a9f64193fef45315088ca82ca0ef368c709eda831b',
 'work462/transfer462.py':'12fb17cbfd82c40184dfc0026a307741fe8fd215400b727dc3721ee02b9e9f1c',
}
def need(test,why):
    if not test: raise ValueError(why)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def obs(raw):
    return json.loads(zlib.decompress(base64.b64decode(raw.strip(),validate=True)))
def finite(v):
    return all(math.isfinite(x) and x>=0 for x in v)
def mean(values):
    z=list(values)
    return sum(z,F())/len(z)
def signs(values):
    z=list(values)
    return dict(positive=sum(x>0 for x in z),zero=z.count(0),negative=sum(x<0 for x in z))
def summary(v):
    return dict(mean=mean(v),minimum=min(v),maximum=max(v),signs=signs(v))
def identity(s):
    return len(s)==64 and bytes.fromhex(s).hex()==s

def choose(history):
    need(tuple(i for i,x in history)==STEPS and finite(x for i,x in history),'validation schedule')
    return min(history,key=lambda t:(t[1],t[0]))

def pick_rates(runs):
    need(tuple((x['name'],x['milli'])for x in runs)==ORDER,'frozen order')
    return [min((i,i+2),key=lambda k:(choose(runs[k]['validation'])[1],runs[k]['milli']))for i in (0,1)]

def reference(files):
    # P451 is an independent, pure standard-library counter. No other code is loaded.
    v=runpy.run_path(str(ROOT/'work451/verify451.py'))
    g=obs(files['work450b/control447.b64'])
    h=obs(files['work453/control442.b64'])
    e=obs(files['work456/matrix456.b64'])
    sources=json.loads(files['work442/source442.json'])
    mapping={r['name']:[r['bytes'],r['sha256']]for r in sources}
    pins=sha(json.dumps(mapping,sort_keys=True,separators=(',',':')).encode())
    need(h['source_count']==e['source_count']==len(mapping)==9 and
         sum(a[0]for a in mapping.values())==h['source_bytes']==e['source_bytes']==55046,'nine files')
    need(h['pins']==e['pins']==pins and h['book']==e['book']==g['source']==v['BODY'],'same inputs')
    need(h['chapters']==e['chapters']==sha(b''.join(bytes.fromhex(x)for x in g['chapters'])),'chapters')
    need(h['stage']==g['phase']==e['stage']=='complete','older records')
    need([r['spec']for r in g['runs']]==v['LOCKED'],'GRU control rows')
    ref={}
    streams=[]
    # Read the frozen literals, without evaluating the training script.
    nodes=ast.parse(files['work462/transfer462.py']).body
    stamps,=[ast.literal_eval(node.value)for node in nodes if isinstance(node,ast.Assign)
             and getattr(node.targets[0],'id','')=='PINS']
    for n,seed in enumerate(SEEDS):
        p=v['schedule'](seed,400)
        support,_=v['support'](p)
        d=hashlib.sha256(b'PG11-position-v1\0'+bytes.fromhex(v['BODY']))
        for i,x in enumerate(p):
            for j,size in enumerate(v['LENGTHS'][:8],1):
                if x<size-64:
                    d.update(struct.pack('>IBBII',i//8+1,i%8,j,x,64))
                    break
                x-=size-64
            else:
                raise ValueError('sample address')
        expected,starts,locations=stamps[seed]
        need(starts==support['starts'] and d.hexdigest()==locations and support['n_windows']==3200 and
             support['n']==104061 and support['visits']==204800,'ordered stream')
        streams.append(dict(seed=seed,starts=starts,locations=locations,distinct_windows=support['distinct_windows'],
                            targets_seen=support['seen'],config=expected))
        for j,rate in enumerate((3,10)):
            gr=g['runs'][2*n+j]
            hr=([h]+e['runs'])[2*n+j]
            need(hr.get('milli',3)==rate and hr['seed']==seed and
                 hr.get('config',hr.get('configuration'))==expected,'HCSN control')
            w=hr['windows']
            need(w['starts']==gr['starts']==starts and w['locations']==locations and w['n']==3200 and
                 w['exposure']==gr['visits']==support['visit_histogram'] and
                 w['prefixes']==[v['tape'](p[:800*i])for i in range(1,5)],'reference exposure')
            hgs=hr.get('test_groups') or struct.unpack('>48f',base64.b64decode(hr['sums_f32be'],validate=True))
            ggs=gr['test']['groups']
            need(len(hgs)==len(ggs)==48 and hr['test']==[400,23638,370,math.fsum(hgs)/23638] and
                 gr['test']['nll']==math.fsum(ggs)/23638 and gr['test']['n']==23638,'same-book totals')
            ref[seed,'gru',rate]=('P447',gr['prefix'],gr['fingerprint'],gr['selected'],gr['validation'],gr['test']['nll'])
            ref[seed,'hcsn',rate]=('P453' if hr is h else 'P456',hr['initial'],hr['final'],hr['selected'],
                                    [[a,b]for a,targets,count,b in hr['validation']],hr['test'][-1])
    return pins,h['book'],ref,streams

def geometry(files):
    books=json.loads(files['work458/editions458.json'])
    matches=json.loads(files['work461/matches461.json'])
    need(tuple(x[0]for x in books)==tuple(x['id']for x in matches)==BOOKS,'book ids')
    layout={}
    for (b,n,pin,l,r),match in zip(books,matches):
        start=l+(r-l-32769)//2
        stop=start+32769
        need(identity(pin) and 0<=l<=start<stop<=r<=n and start==match['offset'] and
             0<=(r-stop)-(start-l)<=1 and identity(match['segment']),'edition and interval')
        rows=match['matched']
        need(len(rows)==len(set(x['block']for x in rows)),'unique positions')
        need(all(0<=x['block']<512 and x['block']//8==x['group'] and x['matching_chapters'] and
                 set(x['matching_chapters'])<=set(range(1,9))for x in rows),'overlap attribution')
        layout[b]=dict(left=start,right=stop,segment=match['segment'],overlap=len(rows),edition=pin,
                       drop_groups=sorted(set(x['group']for x in rows)))
    need([layout[k]['drop_groups']for k in BOOKS]==[[19,37],[],[]],'registered post hoc groups')
    return layout

def audit_seed(seed,data,pins,book,controls,layout):
    v=458 if seed==2931 else 462
    need(data['schema']=='P%d-v1'%v and data['script']==FILES['work%d/transfer%d.py'%(v,v)] and
         data['driver']==FILES['work442/run442.py'] and data['plan']==FILES['work458/PROTOCOL458.md'] and
         data['editions']==FILES['work458/editions458.json'],'identity')
    runs,books=data['runs'],data['books']
    record=dict(seed=seed,stage=data['stage'],observed_runs=len(runs),observed_books=len(books),
                complete=False,groups=[[len(col)for col in b['groups']]for b in books])
    if data['stage']!='complete' or 'error'in data:
        return record,None,None
    need(data['pins']==pins and data['book']==book and data['removed'] and data['threads']==2,'science references')
    need(len(runs)==4 and tuple(x['id']for x in books)==BOOKS,'external denominator')
    selection=pick_rates(runs)
    matched=[]
    for arm in runs:
        net,rate=arm['name'],arm['milli']
        prior,start,finish,picked,val,nll=controls[seed,net,rate]
        need(arm['seed']==seed and arm['parameters']=={'gru':29312,'hcsn':25088}[net] and
             identity(arm['initial'])and identity(arm['final'])and arm['initial']!=arm['final'],'model')
        need(choose(arm['validation'])[0]==arm['selected'] and finite([arm['test']]),'validation selection')
        matched.append(dict(model=net,milli=rate,prior=prior,selected=arm['selected'],
                            previous_selected=picked,same_initial=arm['initial']==start,same_selected_id=arm['final']==finish,
                            validation=arm['validation'],validation_changes=[a[1]-b[1]for a,b in zip(arm['validation'],val)],
                            test=arm['test'],test_change=arm['test']-nll))
    need(all(runs[i]['initial']==runs[i+2]['initial']and runs[i]['validation'][0]==runs[i+2]['validation'][0]
             for i in (0,1)),'initial pairing')
    scores={}
    for b in books:
        ref=layout[b['id']]
        need(all(b[k]==ref[k]for k in ('left','right','segment','overlap')),'book pin')
        need(b['parameters_after']==[a['final']for a in runs],'no parameter change through external scoring')
        gs=b['groups']
        need(len(gs)==5 and all(len(row)==64 and finite(row)for row in gs),'5 columns x 64 batches')
        need(all(list(struct.unpack('>64f',struct.pack('>64f',*row)))==row for row in gs[:4]),'FP32 totals')
        scores[b['id']]=[[F(x)/512 for x in row]for row in gs]
    record.update(complete=True,software={k:data[k]for k in ('python','numpy','torch','threads','cpu')},
                  elapsed_ns=data['wall_ns'],against_prior=matched,parameter_matches_after_books=12,
                  validation_selection=[NAMES[i]for i in selection])
    return record,scores,selection

def analyze(scores,left,right,drop):
    pairs=[]
    ds=[]
    for key in BOOKS:
        table=scores[key]
        keep=[j for j in range(64)if j not in drop[key]]
        if not keep:
            continue
        delta=[table[right][j]-table[left][j]for j in keep]
        avgs=[mean(col[j]for j in keep)for col in table]
        need(avgs[right]-avgs[left]==mean(delta),'batch vs book equality')
        pairs.append(dict(id=key,batches=len(keep),targets=len(keep)*512,hcsn=avgs[left],gru=avgs[right],
                          bigram=avgs[4],delta=mean(delta),batch_signs=signs(delta),
                          bigram_minus_hcsn=avgs[4]-avgs[left],bigram_minus_gru=avgs[4]-avgs[right],
                          bigram_minus_hcsn_signs=signs(table[4][j]-table[left][j]for j in keep),
                          bigram_minus_gru_signs=signs(table[4][j]-table[right][j]for j in keep)))
        ds.extend(delta)
    avg=mean(p['delta']for p in pairs)
    weighted=sum(p['targets']*p['delta']for p in pairs)/sum(p['targets']for p in pairs)
    need(weighted==mean(ds),'equal-target cross check')
    return dict(books=pairs,equal_book=avg,equal_target=weighted,retained_targets=512*len(ds),batch_signs=signs(ds))

def combine(rows):
    need(tuple(rows)==SEEDS,'three fixed seeds')
    books=[p['id']for p in rows[2931]['books']]
    need(all([p['id']for p in row['books']]==books for row in rows.values()),'common corpus')
    by_book=[]
    for i,b in enumerate(books):
        cells=[x['books'][i]for x in rows.values()]
        delta=[c['delta']for c in cells]
        by_book.append(dict(book=b,deltas=delta,**summary(delta),
                            mean_hcsn=mean(c['hcsn']for c in cells),mean_gru=mean(c['gru']for c in cells),
                            bigram=mean(c['bigram']for c in cells)))
    avg=mean(x['equal_book']for x in rows.values())
    need(avg==mean(x['mean']for x in by_book),'seed and book averaging commute')
    each=[x['equal_book']for x in rows.values()]
    target=mean(x['equal_target']for x in rows.values())
    return dict(by_book=by_book,per_seed=each,seed_mean=avg,seed_mean_exact=str(avg),
                seed_signs=signs(each),cell_signs=signs(x for b in by_book for x in b['deltas']),
                equal_target_mean=target,unique_targets=rows[2931]['retained_targets'])

def verify():
    files={p:(ROOT/p).read_bytes()for p in FILES}
    need(all(sha(data)==FILES[p]for p,data in files.items()),'reference files')
    pins,book,controls,streams=reference(files)
    layout=geometry(files)
    records=[]
    scores={}
    selected={}
    for seed,stream in zip(SEEDS,streams):
        if seed==2931:
            raw=files['work458/transfer458.b64']
        else:
            path=ROOT/('work462/seed%d.b64'%seed)
            if not path.exists():
                path=ROOT/('recap462/seed%d.b64'%seed)
            if not path.exists():
                records.append(dict(seed=seed,stage='not received',complete=False,observed_runs=0,observed_books=0))
                continue
            raw=path.read_bytes()
        d=obs(raw)
        need(len(raw.strip())+1<=16000 and all(x['starts']==stream['starts'] for x in d['runs']),'actual ordered starts')
        row,score,pick=audit_seed(seed,d,pins,book,controls,layout)
        row.update(receipt=sha(raw.strip()),encoded_bytes=len(raw.strip()),ordered_starts_equal=len(d['runs']))
        records.append(row)
        if row['complete']:
            scores[seed]=score
            selected[seed]=pick
    result=dict(protocol='P463-v1',fixed=FILES,seed_order=SEEDS,editions=layout,streams=streams,
                controls=records,source_pins=pins,book=book,planned_runs=12,observed_runs=sum(x['observed_runs']for x in records),
                observed_book_records=sum(x['observed_books']for x in records),complete=len(scores)==3)
    regions={'full':{k:[]for k in BOOKS},
             'omit_two_groups':{k:layout[k]['drop_groups']for k in BOOKS},
             'omit_book_12':{k:(list(range(64))if k==12 else [])for k in BOOKS}}
    results={}
    for scope,drop in regions.items():
        out={}
        for label in ('003','010','validation'):
            rows={}
            for seed in scores:
                pair=selected[seed]if label=='validation' else {'003':(0,1),'010':(2,3)}[label]
                rows[seed]=analyze(scores[seed],*pair,drop)
            item=dict(by_seed=rows)
            if result['complete']:
                item['across_seeds']=combine(rows)
            out[label]=item
        results[scope]=out
    result['analyses']=results
    if result['complete']:
        for b in BOOKS:
            need(scores[2931][b][-1]==scores[2932][b][-1]==scores[2933][b][-1],'seed-invariant baseline')
        prior=json.loads(files['work459/results459.json'])['primary_gru_minus_hcsn']
        deletion=json.loads(files['work461/results461.json'])
        for j,key in enumerate(('003','010')):
            first=results['full'][key]['by_seed'][2931]
            need(first['equal_book']==F(prior[str(int(key))]['mean_ratio']),'P459 match')
            cut=results['omit_two_groups'][key]['by_seed'][2931]
            for criterion in ('equal_book','equal_target'):
                need(float(cut[criterion])==deletion[criterion]['gru_minus_hcsn'][j],'P461 match')
        controls=[x for row in records for x in row['against_prior']]
        result['prior_matches']=dict(steps=sum(x['selected']==x['previous_selected']for x in controls),
              initial=sum(x['same_initial']for x in controls),final=sum(x['same_selected_id']for x in controls),
              validations=sum(y==0 for x in controls for y in x['validation_changes']),
              test=sum(x['test_change']==0 for x in controls),starts=sum(x['ordered_starts_equal']for x in records),
              after_scoring=sum(x['parameter_matches_after_books']for x in records))
        result['denominators']=dict(seeds=3,distinct_works=3,distinct_positions=98304,
            external_totals=3*3*5*64,external_visits=3*3*5*32768,distinct_bigram_batch_positions=192,
            targets_per_book=32768,blocks_per_book=512,batches_per_book=64,targets_per_batch=512,
            same_book_targets_per_validation=26149,same_book_targets_per_test=23638,
            train_window_draws_per_arm=3200,train_target_visits_per_arm=204800,additional_blind_works=0)
    return result

if __name__=='__main__':
    print(json.dumps(verify(),indent=2,sort_keys=True,allow_nan=False,default=float))
