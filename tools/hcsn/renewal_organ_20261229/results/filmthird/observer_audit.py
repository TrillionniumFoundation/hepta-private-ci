"""Secondary set-based verification, independent of the primary evaluator.
No prediction program is imported. All output is aggregate only.
"""
import os,sys,json,math,zlib,io,zipfile,re
from pathlib import Path
from hashlib import sha256
from collections import defaultdict,Counter
from fractions import Fraction
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
import pilot_source as audio
from pilot_relation import classes
from pilot_condition import graph,follow
PILOT=Path(audio.__file__).resolve().parent
FROZEN='2b5d615d80fef863a0ace1cc39191f26a85a6090'
PROGRAM='0bec51a188b298aed404b398d4022d2968804104baf8b20728898964044ceee1'
WEIGHT='58e2888f2a32faea1e1c0b34f59d2631d49cf3c578587127c5b1247c54583148'
PRIMARY='2683cebd95b3bea3fd1aaa18ddeb99002a5015f39246f7374096ab02493c20d5'
CURRENT='8e687e59d61cea53e6b4360bc8b255a979b749e73474fcc02ae81809f5ad5029'
OLD='bd5cd0072697a494732bf66231bc4d4b075d7bef44f0cc317b0ebd8a750adfe3'
MID='b789b10fbcfc7c5dd0176be4fa1bf23025b83f905abe8503113d6e4b345b0721'
TRAIN='56065071a22c6a51359dd03a8c3930b590348b4cd611a56babc312be6fc45a42'
TEXT='9cae24a2cf10b6cc25524013aeb1ab96443a8e21d3257360dbda7607385845c7'
DICTIONARY='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
CATS='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
PINS='b6decd3ce96cdcc7aaccfb93dabfda82165c9a42673a4f1ef3af57b9256fc57f'
ROUTES='4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2'
SEEDS=('65a866b63898cc9e27d7f2121ed03aaee282b8b0b4bb116d39cb6d5fbfb1c645',
       '44488d1d8e0cf8185728d6f4ebee0e15e6d185d5b204de5117a6583ae55f2b8d')
ORDERS=('5e23a7f2f2acc6ef9a7ccde370dfeb338ecde1d3e3eb8e8a9a5e0c18ab99c4fc',
        '0a970a21df2d560046cdeae0dad07058e5665f43df944ce37603b08f1b44ab3d')
HOPS=('1-hop','2-hop','3-hop')
FIELDS=('topic','top10','route','joint','triple','exact','first','nonempty','graph_set','graph_order')
def need(ok):
    if not ok:raise ValueError('audit failed')
def sha(b):return sha256(b).hexdigest()
def pin(p,s):
    need(p.is_file()and not p.is_symlink())
    b=p.read_bytes()
    need(sha(b)==s)
    return b
def unseal(folder,identity):
    obj=json.loads(pin(folder/'seal.json',identity))
    need(obj['program']==PROGRAM and obj['test']==CURRENT and len(obj['files'])==16)
    result={}
    for a,files in obj['files'].items():
        need(re.fullmatch('[a-z0-9]+',a) and set(files)=={'subjects','top10','relations','answers'})
        r={}
        for k,v in files.items():
            name=v['name'];need(Path(name).name==name)
            r[k]=[json.loads(b)for b in pin(folder/name,v['sha256']).splitlines()]
            need(len(r[k])==384)
        for s,top,p,ans in zip(r['subjects'],r['top10'],r['relations'],r['answers'],strict=True):
            need(type(s)is int and (top[0]if top else -1)==s)
            need(type(top)is list and len(set(top))==len(top)<=10 and all(type(i)is int and 0<=i<43234 for i in top))
            need(type(p)is str and re.fullmatch('[ADWGYLTRVadwgyltrv]{0,3}',p))
            need(type(ans)is list and len(set(ans))==len(ans)and all(type(t)is str and t for t in ans))
        result[a]=r
    need({'parent','guard4','open4','raw4'}<=result.keys())
    return result
def archive(p,s,n):
    values=[]
    with zipfile.ZipFile(io.BytesIO(pin(p,s)))as z:
        need(len(z.namelist())==n)
        for i in range(n):
            b=z.read('row_%06u.npy'%i)
            x=np.load(io.BytesIO(b),allow_pickle=False,max_header_size=1024)
            need(x.ndim==2 and x.shape[1]==20 and x.dtype.str=='<f8'and np.isfinite(x).all())
            values.append((sha(x.tobytes()),len(b),zlib.crc32(b)))
    return values
def reproduce(meta,prev,owner,public):
    cat=json.loads(pin(meta,CATS))
    panels=[[(h,j) for h in range(1,4)for j in json.loads((PILOT/'panels'/f'{h}-test'/'indices.json').read_bytes())]]
    need(len(set(panels[0]))==288)
    index={}
    saved=audio.section
    def no_fetch(*args):raise ValueError('local archive index required')
    audio.section=no_fetch
    try:
        for h,n in enumerate(audio.TEST,1):
            index[h]=audio.central(cat[f'{h}-hop/audio/qa_test.npz'],'test',n,[])
    finally:audio.section=saved
    timestamps=[(prev/'blind_owner/secret.bin',b'disjoint',b'384',b'output'),
                (owner/'newseed.bin',b'third-panel',b'third',b'mix')]
    for idx,(path,suffix,key,mix)in enumerate(timestamps):
        seed=path.read_bytes()
        need(sha(b'MetaQA-'+suffix+b'-v1\0'+seed)==SEEDS[idx])
        base=b'MetaQA-'+key+b'-'
        joins=[];excluded=set().union(*map(set,panels))
        for h,entries in index.items():
            by_offset=sorted(entries,key=lambda i:entries[i][0])
            used={i for i,j in enumerate(by_offset)if (h,j)in excluded}
            n=len(entries)
            for t in range(8):
                first=t*n//8;last=(t+1)*n//8 - 16
                starts=set(range(first,last+1))
                for i in used:starts.difference_update(range(i-15,i+1))
                chosen=min(starts,key=lambda i:sha(base+b'choice-v1\0'+seed+b'%u:%u:%u'%(h,t,i)))
                joins.extend((h,j)for j in by_offset[chosen:chosen+16])
        joins.sort(key=lambda v:sha(base+mix+b'-v1\0'+seed+b'%u:%u'%v))
        need(sha((json.dumps(joins,separators=(',',':'))+'\n').encode())==ORDERS[idx])
        need(not excluded.intersection(joins)and len(set(joins))==384)
        panels.append(joins)
    x=archive(public/'test.npz',CURRENT,384)
    y=archive(prev/'blind_input/test.npz',MID,384)
    z=archive(PILOT/'isolated/test.npz',OLD,288)
    for claims,members in ((x,panels[2]),(y,panels[1])):
        for (_,length,crc),(h,i)in zip(claims,members,strict=True):
            need(index[h][i][2:4]==(length,crc)or list(index[h][i][2:4])==[length,crc])
    return panels,[u[0]for u in x],{u[0]for u in y+z}
def identity(question):
    m=re.fullmatch(r'([^\[\]]*)\[([^\[\]]+)\]([^\[\]]*)',question)
    need(m)
    return m[2],m[1]+'[]'+m[3]
def references(source,pins,meta,prev,train,public,owner,manual):
    panels,current,prior=reproduce(meta,prev,owner,public)
    index=json.loads(pin(pins,PINS))
    def original(name):
        n,k=index[name]
        b=pin(source/name,k);need(len(b)==n)
        return b.decode('utf8').splitlines()
    db=graph(original('kb.txt'))
    dct={}
    for i,line in enumerate(pin(prev/'entity/kb_entity_dict.txt',DICTIONARY).decode().splitlines()):
        key,name=line.split('\t');need(i==int(key));dct[i]=name
    need(len(set(dct.values()))==43234)
    q={};r={}
    for h,n in enumerate(audio.TEST,1):
        q[h]=original(f'{h}-hop/vanilla/qa_test.txt')
        r[h]=classes(source,index,'test',h)
        need(len(q[h])==len(r[h])==n)
    prior_q={q[h][i].split('\t')[0]for h,i in panels[0]+panels[1]}
    train_q=[json.loads(x)for x in pin(train/'train_questions.jsonl',TEXT).splitlines()]
    train_s={identity(u)[0]for u in train_q}
    train_x={u[0]for u in archive(train/'train.npz',TRAIN,598)}
    old={identity(u)[1]for u in train_q[:288]}
    allforms=sorted({identity(u)[1]for u in train_q})
    paths=[v for l in pin(manual,ROUTES).decode().splitlines()for v in l.split()[1:]]
    inv=dict(zip(allforms,paths,strict=True));need(len(inv)==521 and len(old)==211)
    prior_paths={inv[t]for t in old}
    known_paths=set(paths)
    available=defaultdict(set)
    seenq=set();seenx=set();truth=[]
    for i,(h,j)in enumerate(panels[2]):
        k,cols=q[h][j].split('\t')
        s,t=identity(k);p=r[h][j];target=frozenset(cols.split('|'))
        truth.append((s,p,target))
        x=current[i]
        flags=['all',f'{h}-hop','old'if t in old else 'additional'if t in inv else 'unseen',
               'seen_topic'if s in train_s else 'novel_topic',
               'route_old'if p in prior_paths else 'route_additional'if p in known_paths else 'route_uncovered']
        if k not in prior_q and x not in prior:flags.append('not_prior')
        if k not in train_q and x not in train_x:flags.append('not_train')
        if k not in prior_q and k not in train_q:flags.append('without_text_overlap')
        if x not in prior and x not in train_x:flags.append('without_mfcc_overlap')
        if 'not_prior'in flags and 'not_train'in flags:
            flags.append('not_prior_or_train')
            if k not in seenq and x not in seenx:flags.append('deduplicated')
        seenq.add(k);seenx.add(x)
        for f in flags:available[f].add(i)
    return db,dct,truth,available
def compare_sets(records,dct,db,truth):
    hits=defaultdict(set);scores=[];reference=[];counts=[]
    codes=[]
    for i,(s,p,target)in enumerate(truth):
        entity=dct.get(records['subjects'][i])
        vals=records['answers'][i];t=records['relations'][i]
        top={dct[k]for k in records['top10'][i]}
        predicted=frozenset(vals)
        replay=follow(db,entity,t) if entity is not None else ()
        codes.append(t)
        flags=dict(topic=entity==s,top10=s in top,route=p==t,exact=predicted==target,
                   first=bool(vals)and vals[0]in target,nonempty=bool(vals),
                   graph_set=predicted==set(replay),graph_order=tuple(vals)==replay,
                   refused_topic=entity is None,refused_route=not t,empty=not vals)
        for key,z in flags.items():
            if z:hits[key].add(i)
        num=len(predicted & target)*2;den=len(predicted)+len(target)
        scores.append(Fraction(num,den));counts.append((num,den))
        refs=[follow(db,s,p),follow(db,s,t),follow(db,entity,p)if entity is not None else (),replay]
        reference.append([(target==set(z),Fraction(2*len(target.intersection(z)),len(target)+len(z)))for z in refs])
    hits['joint']=hits['topic']&hits['route']
    hits['triple']=hits['joint']&hits['exact']
    hits['right_set_bad_topic']=hits['exact']-hits['topic']
    hits['right_set_bad_path']=hits['exact']-hits['route']
    hits['right_set_both_fields_wrong']=hits['exact']-(hits['topic']|hits['route'])
    return hits,scores,counts,reference,codes
def check_groups(expected,parts,truth,group):
    hits,f1,counts,refs,codes=parts
    n=0
    for k,v in expected.items():
        rows=group[k]
        if not rows:need(v is None);continue
        need(v['n']==len(rows))
        for metric in (*FIELDS,'empty','refused_topic','refused_route','right_set_bad_topic',
                       'right_set_bad_path','right_set_both_fields_wrong'):
            need(len(hits[metric]&rows)==v[metric])
        need(float(sum(f1[i]for i in rows)/len(rows))==v['macro_f1'])
        need(sum(counts[i][0]for i in rows)/sum(counts[i][1]for i in rows)==v['micro_f1'])
        for j,name in enumerate(('official','topic_given','route_given','graph_only')):
            u,w=zip(*(refs[i][j]for i in rows),strict=True)
            need([sum(u),float(sum(w)/len(rows))]==v['controls'][name])
        target={truth[i][1]for i in rows}
        emitted={codes[i]for i in rows if codes[i]}
        correct={codes[i]for i in hits['route']&rows}
        need(v['route_summary']==dict(reference_types=len(target),emitted_types=len(emitted),
             never_emitted=len(target-emitted),never_right=len(target-correct),wrong_scope=len(emitted-target)))
        n+=1
    return n
def check_pair(expected,left,right,group):
    n=0
    for k,v in expected.items():
        rows=group[k]
        if not rows:need(v is None);continue
        need(v['n']==len(rows))
        for field in FIELDS:
            before=right[0][field] & rows;after=left[0][field] & rows
            need([len(before),len(after),len(after-before),len(before-after)]==v[field])
        d=[left[1][i]-right[1][i]for i in rows]
        need([sum(z>0 for z in d),sum(z<0 for z in d),float(sum(d)/len(rows))]==v['f1'])
        n+=1
    return n
def reduced_pair(arm,base,rows):
    out={}
    for key in ('topic','route','joint','exact','triple'):
        x=base[0][key]&rows;y=arm[0][key]&rows
        out[key]=[len(x),len(y),len(y-x),len(x-y),len(x&y)]
    delta=sum((arm[1][i]-base[1][i])for i in rows)
    out['macro_change']=float(delta/len(rows))if rows else None
    out['macro_strict']=delta>0
    out['strict']={key:v[1]>v[0]for key,v in out.items()if type(v)is list}
    return out
def trajectory(parts,group):
    by_stem={}
    for stem in ('open','guard'):
        names=['parent']+[stem+str(i)for i in range(1,5)]
        history={}
        for g in ('all','old','additional',*HOPS):
            rows=group[g]
            if not rows:continue
            fields={}
            for key in ('topic','route','joint','exact','triple'):
                correct=[parts[a][0][key] & rows for a in names]
                intact=correct[0].copy()
                damaged=set();regained=set();ever=correct[0].copy()
                steps=[]
                for prior,new in zip(correct,correct[1:]):
                    fixed=new-prior;lost=prior-new
                    damaged|=lost;regained|=damaged&new;intact&=new
                    steps.append([len(prior),len(new),len(fixed),len(lost),len(prior&new),
                                  len(intact),len(correct[0]-new),len(new-ever)])
                    ever|=new
                fields[key]=dict(steps=steps,ever_lost=len(damaged),ever_regained=len(regained),
                               parent_always_correct=len(intact),parent_final_retained=len(correct[0]&correct[-1]),
                               parent_final_lost=len(correct[0]-correct[-1]),parent_final_gained=len(correct[-1]-correct[0]))
            history[g]=fields
        by_stem[stem]=history
    return by_stem
def report(source,pins,meta,prev,train,public,owner,manual,folder,primary,seal,goldhash):
    data=unseal(folder,seal)
    result=json.loads(pin(primary,goldhash))
    need(result['score']==PRIMARY and result['submissions']==seal and result['projection']==CURRENT)
    need(result['implementation']==PROGRAM and set(result['arms'])==set(data))
    db,dct,truth,group=references(source,pins,meta,prev,train,public,owner,manual)
    parts={a:compare_sets(r,dct,db,truth)for a,r in data.items()}
    single=sum(check_groups(result['arms'][a],z,truth,group)for a,z in parts.items())
    comparisons=result['comparisons']
    bases={'parent','guard4','open4','raw4'}
    expected={(a,b)for a in data for b in bases if a!=b}
    expected.update((stem+str(i),stem+str(i-1))for stem in ('open','guard')for i in range(2,5))
    need({a+'_vs_'+b for a,b in expected}==set(comparisons))
    paired=sum(check_pair(comparisons[a+'_vs_'+b],parts[a],parts[b],group)for a,b in expected)
    summary={}
    for a,b in (('guard4','parent'),('guard4','raw4'),('guard4','open4'),
                ('open4','parent'),('rawopen','parent'),('open4','rawopen')):
        if not (a in parts and b in parts):continue
        summary[a+'_vs_'+b]={k:reduced_pair(parts[a],parts[b],group[k])for k in
                               ('all','old','additional','not_prior_or_train','deduplicated',*HOPS)if group[k]}
    return dict(code=sha(Path(__file__).read_bytes()),frozen=FROZEN,declared_weights=WEIGHT,implementation=PROGRAM,
                submission_manifest=seal,main_evaluation=goldhash,
                independent=dict(arms=len(parts),nonempty_arm_groups=single,pairs=len(comparisons),
                                 nonempty_pair_groups=paired,member_length_crc=768,selection_commitments=2),
                summary=summary,pair_fields=['before','after','gains','losses','kept'],
                trajectory=trajectory(parts,group),
                stage_fields=['before','after','fixed','lost','retained','parent_always_right',
                              'parent_current_lost','first_ever_fixed'])
def self_test():
    db={('A','root'):{'t'},('D','root'):{'t'}}
    data=dict(subjects=[0,0,-1,0],relations=['A','D','','A'],answers=[['t'],['t'],[],['t']],top10=[[0],[0],[],[0]])
    truth=[('root','A',{'t'})]*4
    z=compare_sets(data,{0:'root'},db,truth)
    need(z[0]['exact']=={0,1,3}and z[0]['joint']=={0,3}and z[0]['graph_order']==set(range(4)))
    rows=set(range(4));book={}
    for i,ids in enumerate(({0,1},{0,2},{2,3},{1,2,3},{0,1,3})):
        p=({k:ids for k in FIELDS},[Fraction(j in ids)for j in range(4)])
        for stem in ('open','guard'):book['parent'if not i else stem+str(i)]=p
    groups=defaultdict(set,all=rows)
    out=trajectory(book,groups)['guard']['all']['joint']
    need(out['parent_always_correct']==0 and out['parent_final_retained']==2)
    need(out['steps'][-1]==[3,3,1,1,2,0,0,0])
    return dict(parent_kept_endpoints=2,parent_continuously_retained=0,
                exact_absent_correct_route=1,source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:value=self_test()
    else:
        need(len(sys.argv)==13)
        value=report(*map(Path,sys.argv[1:11]),*sys.argv[11:])
    print(json.dumps(value,sort_keys=True,separators=(',',':')))
