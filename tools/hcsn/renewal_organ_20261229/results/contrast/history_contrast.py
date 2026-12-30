"""Historical content and numerical checks. Archived sources remain inert."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,zlib
from collections import Counter,defaultdict
from statistics import fmean
from pathlib import Path
REUSED={
  "R14175": "1103cee350f6e13a8b1d76fd36240db789ab1552",
  "R14177": "6d3160e8583ea5e11304e8ae2b40cda97cd1b523",
  "R13395": "8eba679c3ab27af18fb9a3fc1f028e60bd5cfed3",
  "R13380": "8ec0eb24de3a6f1fa9ae3efbcc418e6bd2cef453",
  "R13378": "afc013c7668249319e023c9c173972ee5e7d7850",
  "R14196": "d6fab91ca7d932c0ab1a3f8f292ffcb4e3adf57b"
}
ROOT=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def pack(x):return json.dumps(x,separators=(',',':'),sort_keys=True).encode()
def check(condition,reason='consistency'):
    if not condition:raise ValueError(reason)
def exact_json(data):
    def valid(pairs):
        v=dict(pairs)
        check(len(v)==len(pairs))
        return v
    def reject(value):
        raise ValueError('non-finite number')
    return json.loads(data,object_pairs_hook=valid,parse_constant=reject)
def decode(body):
    limit=4<<20
    if body.startswith(b'H4s'):
        body=base64.b64decode(b''.join(body.split()),validate=True)
    if body[:2]==b'\x1f\x8b':
        d=zlib.decompressobj(31)
        data=d.decompress(body,limit)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return data
    if body.startswith(b'\xfd7zXZ\x00'):
        d=lzma.LZMADecompressor(memlimit=128<<20)
        data=d.decompress(body,max_length=limit)
        check(d.eof and not d.unused_data)
        return data
    return body

def integrate(a):
    ledger=a.ledger.read_bytes()
    check(sha(ledger)=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    ordered=list(map(json.loads,ledger.splitlines()))
    rank={g+str(i) if g!='-' else 'B'+str(j):j for j,(b,c,g,i,s,p,t) in enumerate(ordered)}
    check(len(rank)==44762)
    bound=exact_json(a.previous.read_bytes())
    bits=int(bound['remaining_zero_based_ledger_hex'],16)
    missing={r[0] for j,r in enumerate(ordered) if bits>>j&1}
    check(sha(pack(sorted(missing)))=='3fe5e050e779d10ff5a8782bec6f00282ba7c1ba90e20e7dc398a2392fc7ae06')
    check(bits.bit_count()==3386)
    raw=(ROOT/'history_contrast_map.json').read_bytes()
    check(sha(raw)=='c98f2def4fcb24cc965f15d7815b1989c6c3833a793fd5b4560b58a1b5cde89e')
    selected=exact_json(raw)
    check(len(set(selected.values())&missing)==len(selected)==151)
    check(len(REUSED)==6 and not missing&set(REUSED.values()))
    counts=Counter()
    categories=Counter()
    sizes=Counter()
    examples={}
    identity=hashlib.sha256()
    for label,b in sorted((selected|REUSED).items()):
        i=rank[label]
        oid,c,g,num,state,path,tip=ordered[i]
        check(oid==b)
        item=a.cache/b
        check(item.is_file() and not item.is_symlink() and item.stat().st_size<3_000_000)
        body=item.read_bytes()
        check(hashlib.sha1(b'blob %d\0'%len(body)+body).hexdigest()==b)
        buf=decode(body)
        text=buf.decode('utf-8')
        check('\x00' not in text)
        lc=path.lower()
        if lc.endswith('.jsonl'):
            v=list(map(exact_json,text.splitlines()))
            kind='jsonl'
        elif text.lstrip().startswith(('{','[')) and not lc.endswith(('.lock','.toml')):
            v=exact_json(buf)
            kind='json'
        elif lc.endswith(('.csv','.tsv')):
            delim=',' if lc.endswith('.csv') else '\t'
            rows=list(csv.reader(io.StringIO(text),delimiter=delim,strict=True))
            check(len(rows)>0)
            v=[dict(zip(rows[0],r)) for r in rows[1:]]
            kind='rectangular_table' if len({len(row) for row in rows})==1 else 'ragged_table'
        elif lc.endswith(('.svg','.svg.gz')):
            check('<svg' in text[:2000] and '</svg>' in text[-300:])
            v=None
            kind='svg_envelope'
        elif lc.endswith('.vector'):
            v=buf
            kind='vector'
        else:
            check(len(text.strip())>0)
            v=None
            kind='text_only'
        examples[label]=v
        if label in selected:
            counts[kind]+=1
            categories[c]+=1
            sizes['original']+=len(body)
            sizes['decoded']+=len(buf)
            sizes['inflated_files']+=body!=buf
            identity.update(pack([label,b,len(body),sha(body),len(buf),sha(buf),kind])+b'\n')
            bits^=1<<i
    left=[r for i,r in enumerate(ordered) if bits>>i&1]
    used=[r[0] for i,r in enumerate(ordered) if not bits>>i&1]
    check(len(used)==41527 and len(left)==3235)
    report=dict(prior=41376,added=len(selected),covered=len(used),remaining=len(left),covered_ids_sha256=sha(pack(used)),
        remaining_ids_sha256=sha(pack([r[0] for r in left])),remaining_zero_based_ledger_hex=hex(bits)[2:],
        categories=dict(categories),formats=dict(counts),size=dict(sizes),pair_digest=identity.hexdigest(),
        remaining_by_category=dict(Counter(r[1] for r in left)),remaining_by_queue=dict(Counter(r[2] for r in left)),
        related_prior=len(REUSED),script_sha256=sha(Path(__file__).read_bytes()))
    return report,examples
def oracle(kind,buf,output):
    words=106 if kind=='f64_dot53_rne' else 2
    if len(buf)!=words*8 or len(output)!=8:return 3,None
    data=struct.unpack('<%dd'%words,buf)
    pairs=[(data[0],data[1])] if words==2 else zip(data[:53],data[53:])
    result=0.0
    for a,b in pairs:
        if not (math.isfinite(a) and math.isfinite(b)):return 1,None
        if words==2:
            result=a+b if kind=='f64_add_rne' else a*b
        else:
            result+=a*b
        if not math.isfinite(result):return 2,None
    return 0,struct.pack('>d',result).hex()
def replay(raw):
    got=Counter()
    errors=[]
    for line in raw.decode().splitlines():
        case,kind,buf,out,num,expected=line.split('|')
        status,result=oracle(kind,bytes.fromhex(buf),bytes.fromhex(out))
        if status:result='7ff800000000000'+str(status)
        got[kind+'_'+str(status)]+=1
        if result!=expected or str(status)!=num:
            errors.append((case,num,status,expected,result))
    return got,errors

def vectors(items):
    report={}
    for key in ['P1411','P1412','P1413','P1414']:
        errors=[]
        extra={}
        samples=items[key].decode('ascii').strip().split('\n\n')
        params=[]
        for sample in samples:
            v=dict(x.split('=',1) for x in sample.splitlines())
            w=list(map(float,v['weights'].split(',')))
            f=list(map(float,v['features'].split(',')))
            params.append(len(w))
            payload=bytes.fromhex(v['payload'])
            offset=104 if key=='P1414' else 113
            check(payload[offset:]==struct.pack('>%dd'%len(w),*w))
            if key=='P1414':
                out=[struct.unpack('>d',bytes.fromhex(v['output_word']))[0]]
            else:
                out=list(map(float,v['outputs'].split(',')))
            n,m=len(f),len(out)
            check(len(w)==m*n)
            predicted=[math.fsum(w[j*m+k]*f[j] for j in range(n))for k in range(m)]
            errors.extend(abs(predicted[j]-out[j]) for j in range(m))
            solver=exact_json(bytes.fromhex(v['solver_hex']))
            evaluation=exact_json(bytes.fromhex(v['evaluation_hex']))
            cost=exact_json(bytes.fromhex(v['cost_hex']))
            if key=='P1411':
                s=solver['body']
                z=[a+b for a,b in zip(s['weights_before'][0],s['delta'][0])]
                check(z==w==s['weights_after'][0] and s['features']==[f])
                check(not s['query_features_used'] and not s['query_labels_used'])
                extra=dict(unprotected_dimension=n,protected_columns=len(s['protected_columns'][0]),
                    measured_simplex_error=abs(sum(predicted)-1),synthetic=s['evidence_kind']=='synthetic_analytic_fixture',
                    reported_robust_gap=s['robust_gap'],production_claim=s['production_claim'])
            if key=='P1412':
                s=solver['body']
                extra=dict(synthetic=s['synthetic_only'],full_training=s['full_network_training'],updates=int(v['updates']))
            if key=='P1413':
                extra=dict(quality_claim=evaluation['body']['quality_improvement_claim'],updates=int(v['updates']))
            if key=='P1414':
                check(evaluation['native_expected_output_hex']==bytes.fromhex(v['output_word'])[::-1].hex())
        check(max(errors)<1e-12)
        report[key]=dict(rows=len(samples),features=n,output_channels=m,stored_weights=sum(params),max_direct_error=max(errors),**extra)
    for key in ['P1415','P1416']:
        freq,err=replay(items[key])
        check(not err)
        report[key]=dict(cases=sum(freq.values()),counts=dict(freq),mismatch=len(err))
    return report

def aggregate(table,domain='model',identifier='actor',metric='risk'):
    groups=defaultdict(dict)
    for row in table:
        group=row[domain]
        person=row[identifier]
        check(person not in groups[group])
        groups[group][person]=[float(row['accuracy']),float(row[metric])]
    return groups
def margin(values):
    mean=fmean(values)
    sign=1 if mean>=0 else -1
    contrib=sorted((sign*x for x in values),reverse=True)
    k=next((j for j in range(len(contrib)) if math.fsum(contrib[j:])<=1e-12),None)
    return dict(mean=mean,positive=sum(z>1e-12 for z in values),negative=sum(z<-1e-12 for z in values),
        min_remove_to_erase_mean_direction=k,leave_one_range=[(math.fsum(values)-v)/(len(values)-1) for v in (max(values),min(values))])
def comparison(groups,new,base):
    x,y=groups[new],groups[base]
    check(x.keys()==y.keys())
    acc=margin([x[k][0]-y[k][0]for k in x])
    loss=margin([y[k][1]-x[k][1]for k in x])
    return dict(groups=len(x),acc_gain=acc,loss_reduction=loss)
def summary(groups,which=None):
    return {k:[fmean(col)for col in zip(*groups[k].values())] for k in (which or sorted(groups))}
def panels(items):
    joint=aggregate(items['B30976'])
    check(len(joint)==73 and len(joint['hx/orth'])==27)
    focus=['hx/audio','hx/audio_map','hx/orth','leak/orth','none/orth','stats/sum','stats/orth','no_call/orth','no_risk/orth','poly/orth']
    gains={k:comparison(joint,'hx/orth',k) for k in focus if k!='hx/orth'}
    panel=aggregate(items['B41845'])
    check(len(panel)==13 and all(len(rows)==64 for rows in panel.values()))
    for r in items['B13436']:
        sub=[x for x in items['B41845'] if x['model']==r['model'] and x['fold']==r['split']]
        check(len(sub)==16 and sum(int(x['clips']) for x in sub)==int(r['n']))
        for k in ('accuracy','risk'):
            check(abs(fmean(float(x[k]) for x in sub)-float(r[k]))<1e-12)
    preserve=aggregate([dict(x,model=x['method']+'/'+x['mask'])for x in items['B27565']],identifier='group',metric='loss')
    check(len(preserve)==36)
    for mask in ['a','v','av']:
        ref='frozen' if mask=='av' else 'joint'
        check(preserve['copy_joint/'+mask]==preserve[ref+'/'+mask])
    comparisons={m:comparison(preserve,'copy_joint/'+m,'pair_0.03/'+m) for m in ['av','a','v']}
    return dict(AV_equal_group=summary(joint,focus),hx_orth_minus_controls=gains,
                compression=summary(panel),crossfold_aggregate_rows=len(items['B13436']),
                hx75_vs_raw=comparison(panel,'75/hx/gate','raw'),hx75_vs_dpcm=comparison(panel,'75/hx/gate','75/dpcm/gate'),
                hx48_vs_dpcm=comparison(panel,'48/hx/gate','48/dpcm/gate'),preserve=summary(preserve),
                exact_end_group_pairs=sum(len(preserve['copy_joint/'+m]) for m in ['av','a','v']),
                hardmask_minus_pair=comparisons)
def language(items):
    report={}
    check(items['R13380']['hash']==items['R13378']['hash'])
    for k in ['R13380','R13378']:
        rr=items[k]['rows']
        check(len(rr)==3 and all(r['lag']['targets']==r['matched']['targets']for r in rr))
        report[k]=dict(steps=items[k]['config'][0],targets=rr[0]['lag']['targets'],test_n=items[k]['test_n'],
                     local_bpc=fmean(x['lag']['test'] for x in rr),matched_bpc=fmean(x['matched']['test'] for x in rr),
                     local_minus_matched=[r['lag']['test']-r['matched']['test'] for r in rr])
    report['reported_finite_difference_max']={k:max(row[k]for row in items['R13396'].values())for k in ('impulse','second','combined','reset')}
    report['validation_counts']=[len(items[k])for k in ('R13390','R13391')]
    return report
def trace(items):
    F=1<<37
    def trunc(v,n):
        return (1 if v>=0 else -1)*(abs(v)//n)
    counters=Counter()
    states={}
    for row in items['R13584']:
        item=row['generation'],row['partition']
        dt=row['dt_micros']
        tau=row['tau_micros']
        for j,(d,s,p) in enumerate(zip(row['drive_q24'],row['trace_q61'],row['projection_q24'],strict=True)):
            k=item+(j,)
            if k in states:
                x,lossy=states[k]
                check(int(row['prior_q61'][j])==x and dt>0)
                step=lambda v:trunc(tau*v+dt*d*F,tau+dt)
                current=step(x)
                once=step(trunc(x,F)*F)
                approx=step(trunc(lossy,F)*F)
                counters['one_q61']+=current!=once
                counters['one_q24']+=p!=trunc(once,F)
                counters['iterated_q24']+=p!=trunc(approx,F)
            else:
                check(dt is None and row['prior_q61'] is None)
                current=approx=d*F
            states[k]=(current,approx)
            counters['elements']+=1
            check(current==int(s) and trunc(current,F)==p)
    return dict(counters)
def ancillary(items):
    witnesses=items['P8236']
    result={}
    for port in sorted(set(z['port']for z in witnesses)):
        rows=[z for z in witnesses if z['port']==port]
        error=max(abs(math.fsum(z[tag])-1)for z in rows for tag in ('p_plus','p_minus'))
        check(error<1e-8 and all(len(z['p_minus'])==z['atoms']==len(z['p_plus'])for z in rows))
        result[port]=dict(n=len(rows),mass_error=error,max_reported_interval=max(abs(z['upper']-z['lower']) for z in rows))
    for n in range(8823,8827):
        z=items['P'+str(n)]
        check(len(z['states_x_h_z'])==len(z['boundary'])==1201)
        check(all(len(v)==3 and all(len(h)==3 and all(map(math.isfinite,h)) for h in v) for v in z['states_x_h_z']))
        check(all(len(v)==3 and all(map(math.isfinite,v)) for v in z['boundary']))
    return dict(witnesses=result,teacher_paths=4,teacher_steps=4804,
                original_activation={k:items[k]['production_activation'] for k in ['P3225','P3226','P3228','P3229','R16878']},
                p1_ood_and_p=items['P3229']['registered_ood_effect_and_p_pass'])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['ledger','previous','cache','out']:
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    report,content=integrate(a)
    report.update(vectors=vectors(content),panels=panels(content),language=language(content),time=trace(content),other=ancillary(content))
    with a.out.open('x') as f:
        json.dump(report,f,indent=2,ensure_ascii=True,allow_nan=False,sort_keys=True)
        f.write('\n')
    print(report['covered'],report['remaining'],report['covered_ids_sha256'],report['formats'],report['size'])
