"""Independent exact-arithmetic audit of seven sealed submissions.
No predictor is imported. No raw example, per-row score, key or order escapes.
Use only cached original source fragments; no network in this verifier.
"""
from pathlib import Path
from fractions import Fraction
from collections import Counter,defaultdict
from hashlib import sha256
import json,math,os,re,sys,zipfile,io
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
import pilot_source as archive
PILOT=Path(archive.__file__).resolve().parent
SEAL='89efa8a894011e3f042a162733c7c6f26ea67b6e40c6e81ecbefa6b1104c7a3c'
PROGRAM='0945ef0148602e79778d2487d6e2d4126c77b95d194a244f3c7c0146365151a3'
SCORE='95a0bf833eafe1183ede534a6e71f658f90231b3e23556d48334b6250668070c'
RESULT='c9a1759401e5af27f87fd608d8f1b574487a6fd158b718be2e8517a04541b76d'
SECRET='65a866b63898cc9e27d7f2121ed03aaee282b8b0b4bb116d39cb6d5fbfb1c645'
PROJECTION='b789b10fbcfc7c5dd0176be4fa1bf23025b83f905abe8503113d6e4b345b0721'
TRAIN='618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0'
NAMES='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
SOURCE='b6decd3ce96cdcc7aaccfb93dabfda82165c9a42673a4f1ef3af57b9256fc57f'
ARCHIVES='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
ORDER='5e23a7f2f2acc6ef9a7ccde370dfeb338ecde1d3e3eb8e8a9a5e0c18ab99c4fc'
ARMS=['raw','renewal','theta','mixed','untyped','bound','shift']
HOPS=('1-hop','2-hop','3-hop')
LENGTHS=(9947,14872,14274)
KEYS=('subject','top10','route','joint','exact','first','joint_and_exact','empty')
READS=('answers','submitted_subject_and_route_graph','true_subject_predicted_route','predicted_subject_true_route','official_fields_graph')
VOCAB={'actor':'A','director':'D','writer':'W','genre':'G','year':'Y','language':'L',
       'tag':'T','tags':'T','imdbrating':'R','imdbvotes':'V'}
REL=dict(zip(('starred_actors','directed_by','written_by','has_genre','release_year',
              'in_language','has_tags','has_imdb_rating','has_imdb_votes'),'ADWGYLTRV',strict=True))

def check(x):
    if not x:raise ValueError('seven-arm confirmation failed')
def digest(b):return sha256(b).hexdigest()
def pin(path,identity):
    check(path.is_file()and not path.is_symlink())
    b=path.read_bytes();check(digest(b)==identity)
    return b
def readall(directory,seal):
    manifest=json.loads(pin(seal,SEAL))
    check(manifest['program']==PROGRAM and manifest['test']==PROJECTION and set(manifest['files'])==set(ARMS))
    decoded={}
    for a in ARMS:
        rec=manifest['files'][a]
        check(set(rec)=={'relations','answers','subjects','top10'})
        d={}
        for k,info in rec.items():
            f=a+'_'+k+'.jsonl'
            check(info['name']==f)
            d[k]=[json.loads(line)for line in pin(directory/f,info['sha256']).splitlines()]
            check(len(d[k])==384)
        for s,top,q,v in zip(d['subjects'],d['top10'],d['relations'],d['answers'],strict=True):
            check(type(s)is int and -1<=s<43234)
            check(type(top)is list and len(top)<=10 and len(set(top))==len(top))
            check(all(type(i)is int and 0<=i<43234 for i in top)and (top[0]if top else -1)==s)
            check(type(q)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',q))
            check(type(v)is list and len(set(v))==len(v) and all(type(x)is str and x for x in v))
        decoded[a]=d
    for k in ('subjects','top10'):
        v=decoded['mixed'][k]
        check(decoded['shift'][k]==v[-1:]+v[:-1])
    check(decoded['shift']['relations']==decoded['mixed']['relations'])
    return decoded
def ordered(seed,cat):
    check(digest(b'MetaQA-disjoint-v1\0'+seed)==SECRET)
    by_rank={};previous=[]
    saved=archive.section
    def off(*args):raise ValueError('missing cached archive')
    archive.section=off
    try:
        for h,count in enumerate(LENGTHS,1):
            prior=set(json.loads((PILOT/'panels'/f'{h}-test'/'indices.json').read_bytes()))
            check(len(prior)==96)
            previous.extend((h,j)for j in prior)
            meta=cat[f'{h}-hop/audio/qa_test.npz']
            members=archive.central(meta,'test',count,[])
            physical=[i for off,i in sorted((m[0],j)for j,m in members.items())]
            for t in range(8):
                start=t*count//8;stop=(t+1)*count//8
                eligible={}
                for i in range(start,stop):
                    if i+16>stop:continue
                    selected=physical[i:i+16]
                    if not any(j in prior for j in selected):
                        key=digest(b'MetaQA-384-choice-v1\0'+seed+b'%u:%u:%u'%(h,t,i))
                        eligible[key]=selected
                check(eligible)
                for j in eligible[min(eligible)]:
                    key=digest(b'MetaQA-384-output-v1\0'+seed+b'%u:%u'%(h,j))
                    by_rank[key]=(h,j)
    finally:archive.section=saved
    result=[by_rank[r]for r in sorted(by_rank)]
    check(len(set(result))==len(result)==384 and set(result).isdisjoint(previous))
    check(digest((json.dumps(result,separators=(',',':'))+'\n').encode())==ORDER)
    return result,previous
def physical_keys(path,pin_hash,count):
    data=pin(path,pin_hash);out=[]
    with zipfile.ZipFile(io.BytesIO(data))as z:
        check(len(z.namelist())==count)
        for i in range(count):
            raw=z.read(f'row_{i:06d}.npy')
            x=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=1024)
            check(x.dtype.str=='<f8'and x.ndim==2 and x.shape[1]==20 and np.isfinite(x).all())
            out.append(x.tobytes())
    return out
def topic(q):
    m=re.fullmatch(r'[^\[\]]*\[([^\[\]]+)\][^\[\]]*',q)
    check(m)
    return m.group(1)
def route(code,h):
    raw=code.split('_to_');check(len(raw)==h+1)
    out=[]
    for x,y in zip(raw,raw[1:]):
        check((x=='movie')!=(y=='movie'))
        out.append(VOCAB[y]if x=='movie'else VOCAB[x].lower())
    return ''.join(out)
def readbank(source,pinfile):
    records=json.loads(pin(pinfile,SOURCE))
    def data(k):
        n,hashkey=records[k]
        b=pin(source/k,hashkey);check(len(b)==n)
        return b.decode('utf8').splitlines()
    bank={};db=defaultdict(set)
    for row in data('kb.txt'):
        x,r,y=row.split('|')
        p=REL[r];db[x,p].add(y);db[y,p.lower()].add(x)
    check(sum(map(len,db.values()))==267164)
    for h,n in enumerate(LENGTHS,1):
        lines=data(f'{h}-hop/vanilla/qa_test.txt');tags=data(f'{h}-hop/qa_test_qtype.txt')
        check(n==len(lines)==len(tags))
        bank[h]=(lines,tags)
    return db,bank
def walk(db,start,p):
    if start is None or not p:return []
    s={start}
    for edge in p:s={end for head in s for end in db[head,edge]if end!=start}
    return sorted(s)
def measure(answer,target):
    guessed=frozenset(answer)
    n=len(guessed);m=len(target);hit=len(guessed.intersection(target))
    return dict(empty=int(n==0),exact_set=int(guessed==target),top1=int(bool(answer)and answer[0]in target),
                predicted_items=n,target_items=m,intersection=hit,fraction=Fraction(2*hit,n+m))
def compare(held,stats):
    for k,v in stats.items():
        if k=='fraction':
            check(abs(held['macro_f1']-float(v/stats['n']))<1e-12)
            check(abs(held['micro_f1']-2*stats['intersection']/(stats['predicted_items']+stats['target_items']))<1e-12)
        else:check(held[k]==v)

def audit(source,pinfile,metadata,owner,public,dictionary,training,submissions,seal,frozen):
    original=json.loads(pin(frozen,RESULT))
    check(original['score_sha256']==SCORE and original['seal_sha256']==SEAL)
    arms=readall(submissions,seal)
    seed=(owner/'secret.bin').read_bytes()
    order,prior=ordered(seed,json.loads(pin(metadata,ARCHIVES)))
    old=set(physical_keys(PILOT/'isolated/test.npz','bd5cd0072697a494732bf66231bc4d4b075d7bef44f0cc317b0ebd8a750adfe3',288))
    new=physical_keys(public/'test.npz',PROJECTION,384)
    known={topic(json.loads(b))for b in pin(training,TRAIN).splitlines()};check(len(known)==287)
    catalog={int(i):s for i,s in (r.split('\t')for r in pin(dictionary,NAMES).decode('utf8').splitlines())}
    check(len(catalog)==len(set(catalog.values()))==43234)
    names=set(catalog.values())
    db,bank=readbank(source,pinfile)
    before={bank[h][0][j].partition('\t')[0] for h,j in prior}
    combined={arm:defaultdict(lambda:defaultdict(Counter))for arm in arms}
    matched={a:defaultdict(lambda:defaultdict(Counter))for a in arms if a!='mixed'}
    flags=Counter();topics=set()
    for i,(h,j)in enumerate(order):
        q,ans=bank[h][0][j].split('\t')
        s=topic(q);rel=route(bank[h][1][j],h);gold=frozenset(ans.split('|'))
        topics.add(s);check(''not in gold)
        flags['n']+=1;flags['exact_old_question']+=q in before;flags['exact_old_array']+=new[i]in old
        repeated=q in before or new[i]in old
        flags['exact_old_either']+=repeated;flags['not_in_old_by_either']+=not repeated
        flags['seen_in_old_train_sample']+=s in known;flags['topic_not_in_entity_dictionary']+=s not in names
        strata=['all',f'{h}-hop','seen' if s in known else 'unseen']
        if not repeated:strata.extend(['independent',f'{h}-hop/independent'])
        face={}
        for arm,r in arms.items():
            name=catalog.get(r['subjects'][i]);p=r['relations'][i];a=r['answers'][i]
            top=tuple(catalog[m]for m in r['top10'][i])
            results=[a,walk(db,name,p),walk(db,s,p),walk(db,name,rel),walk(db,s,rel)]
            v=[measure(x,gold)for x in results]
            equal=v[0]['exact_set'];m=name==s;t=rel==p
            direct=dict(topic_correct=m,topic_top10=s in top,topic_refusal=name is None,path_correct=t,path_refusal=not p,
                both_input_fields_correct=m and t,all_fields_and_answer_correct=m and t and equal,
                correct_set_wrong_topic=equal and not m,correct_set_wrong_path=equal and not t,
                topic_absent_from_dictionary=s not in names,replay_order_matches_submission=a==results[1],
                replay_set_matches_submission=set(a)==set(results[1]),top1_empty_with_answer=name is None and bool(a))
            for k in strata:
                e=combined[arm][k];e['direct']['n']+=1;e['direct'].update(direct)
                for key,value in zip(READS,v,strict=True):e[key]['n']+=1;e[key].update(value)
            face[arm]=dict(zip(KEYS,(m,s in top,t,m and t,equal,v[0]['top1'],m and t and equal,not a),strict=True))
            face[arm]['f1']=v[0]['fraction']
        for arm,buckets in matched.items():
            baseline=face[arm];mix=face['mixed']
            for group in strata[:2]:
                for key in KEYS:
                    z=buckets[group][key];oldval=baseline[key];newval=mix[key]
                    z['gains']+=newval and not oldval;z['losses']+=oldval and not newval
                    z['before']+=oldval;z['after']+=newval
                z=buckets[group]['f1'];t=mix['f1']-baseline['f1']
                z['improved']+=t>0;z['declined']+=t<0;z['n']+=1;z['sum']+=t
    flags['unique_topics']=len(topics)
    check(dict(flags)==original['overlaps'])
    compact={}
    for a,c in combined.items():
        compact[a]={}
        for group,z in c.items():
            held=original['arms'][a][group]
            check(dict(z['direct'])==held['direct'])
            for k in READS:compare(held[k],z[k])
            if group in ('all',*HOPS):
                d=z['direct'];u=z['answers']
                compact[a][group]=[d['n'],d['topic_correct'],d['topic_top10'],d['path_correct'],
                   d['both_input_fields_correct'],d['all_fields_and_answer_correct'],u['exact_set'],
                   u['empty'],u['top1'],float(u['fraction']/d['n']),held['answers']['micro_f1'],
                   z['true_subject_predicted_route']['exact_set'],z['predicted_subject_true_route']['exact_set'],
                   z['official_fields_graph']['exact_set'],d['replay_order_matches_submission']]
    changes={}
    for a,z in matched.items():
        changes[a]={}
        for k,v in z.items():
            q={}
            for t in KEYS:
                r=v[t];check(r['after']-r['before']==r['gains']-r['losses'])
                q[t]=[r['before'],r['after'],r['gains'],r['losses']]
            f=v['f1'];delta=f['sum']/f['n']
            q['macro_f1_delta']=float(delta)
            q['row_f1_improved_declined']=[f['improved'],f['declined']]
            changes[a][k]=q
    def strict(a,keys):
        row=matched[a]['all']
        return {k:row[k]['after']>row[k]['before']for k in keys}|{'macro_f1':row['f1']['sum']>0}
    structure={a:strict(a,('subject','joint','exact'))for a in ('bound','untyped')}
    time=strict('raw',('joint','exact'))
    hops={k:matched['raw'][k]['exact']['after']>=matched['raw'][k]['exact']['before']for k in HOPS}
    return dict(program=digest(Path(__file__).read_bytes()),original=RESULT,
        seal=SEAL,implementation=PROGRAM,entries_pinned=28,
        checks=dict(verified_all_frozen_metrics=True,independent_physical_reconstruction=True,
                    original_indices_disjoint=True,shift_subject_roll_one_and_unchanged_paths=True,
                    exact_fraction_thresholds=True),
        comparisons=dict(structure=structure,temporal=time,temporal_by_hop=hops,
                         structure_passed=all(all(x.values())for x in structure.values()),
                         temporal_passed=all(time.values())and all(hops.values())),
        overlap=dict(flags),columns=['n','subject_top1','subject_top10','route','subject_and_route','fields_and_set',
            'set','empty','answer_top1','macro_f1','micro_f1','true_subject','true_route','both_true','replay_order'],
        main=compact,paired_to_mixed=changes,paired_columns=['before','after','gains','losses'])
if __name__=='__main__':
    os.umask(0o077);check(len(sys.argv)==11)
    print(json.dumps(audit(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
