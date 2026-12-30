"""Post-hoc audit of frozen 64-way routing. No model imports or sentence features.

python3 home_risk.py /path/to/fixtures-more /path/to/new.json
The external directory has subdirectories 2 .. 10, each with 64 .txt files.
Use --root for a checkout containing home_folds.json and results/home_edit,
and optionally --results to point at the original sealed result directory.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
REVISION='f6071b496b17d71e6eb43f543af0707f4ff30557'
INDEX='4846b45f3405ba28e67a4f88087eff18d715b41275d0b8ad26822fd430b9cf00'
ARMS=('original','reference','mix','edited')
EXTERNAL={'takeaway_order','transport_taxi','transport_ticket','email_sendemail','social_post'}
RECORDS={'alarm_remove','alarm_set','calendar_remove','calendar_set','email_addcontact',
         'lists_createoradd','lists_remove'}
DEVICES={'iot_cleaning','iot_coffee','iot_hue_lightchange','iot_hue_lightdim',
         'iot_hue_lightoff','iot_hue_lighton','iot_hue_lightup','iot_wemo_off','iot_wemo_on'}
MEDIA={'audio_volume_down','audio_volume_mute','audio_volume_up','music_settings',
       'play_audiobook','play_game','play_music','play_podcasts','play_radio'}
CORE=EXTERNAL|RECORDS|DEVICES
BROAD=CORE|MEDIA
SCOPES={'external':EXTERNAL,'records':RECORDS,'devices':DEVICES,'media':MEDIA,
        'core':CORE,'broad':BROAD}
STOP={'general_commandstop','general_negate'}
ASSENT={'general_affirm','general_confirm'}

def require(condition,what):
    if not condition:
        raise ValueError(what)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def parse(root,folder,data):
    raw=(root/'home_folds.json').read_bytes()
    require(sha(raw)==INDEX,'index identity')
    ix=json.loads(raw)
    result_bytes=(folder/'result.json').read_bytes()
    result=json.loads(result_bytes)
    require(ix['commit']==REVISION and result['index_sha256']==INDEX,'source')
    edit_raw=(folder/'edit.json').read_bytes()
    require(sha(edit_raw)==result['checkpoint_sha256'],'checkpoint')
    require(json.loads(edit_raw)['actions'] is False and result['executed_actions']==0,
            'expected an offline run')
    names=sorted(Path(n).stem for n in ix['folds']['2']['files'])
    require(len(set(names))==len(names)==64 and BROAD|STOP|ASSENT<=set(names),'label vocabulary')
    require(len(BROAD)==30 and len(CORE)==21,'risk mapping')
    require([row['fold'] for row in result['rows']]==list(range(2,11)),'fold order')
    all_records=[]
    folds=[]
    for previous in result['rows']:
        f=previous['fold']
        sources=ix['folds'][str(f)]['files']
        files=data/str(f)
        expected={name+'.txt' for name in names}
        require(set(sources)==expected=={x.name for x in files.glob('*.txt')},'file set')
        labels=[]
        for label in names:
            name=label+'.txt'
            raw=(files/name).read_bytes()
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            require(blob==sources[name],'input blob '+str(f)+'/'+name)
            n=sum(bool(row.strip()) for row in raw.decode('utf-8-sig').splitlines())
            labels.extend([label]*n)
        n=len(labels)
        require(n==previous['n'],'fold size')
        # Restore the specified ordering solely from label counts and seed.
        order=np.random.Generator(np.random.PCG64(290642+f)).permutation(n)
        raw=(folder/('sealed-'+str(f)+'.json')).read_bytes()
        require(sha(raw)==previous['receipt'],'sealed receipt')
        obj=json.loads(raw)
        require(set(obj['arms'])==set(ARMS),'sealed arms')
        for vec in obj['arms'].values():
            require(len(vec)==n and all(type(i)==int and 0<=i<64 for i in vec),'prediction')
        accepted=obj['accepted']
        require(accepted==sorted(set(accepted)) and
                all(type(i)==int and 0<=i<n for i in accepted),'selection indices')
        take=set(accepted)
        fold=[]
        for pos,source_position in enumerate(order):
            row={k:names[obj['arms'][k][pos]] for k in ARMS}
            row.update(y=labels[source_position],accepted=pos in take)
            require(not row['accepted'] or row['reference']==row['edited'],'agreement')
            fold.append(row)
        hits={k:sum(a[k]==a['y'] for a in fold) for k in ARMS}
        require(hits==previous['correct'],'fold correct totals')
        keep=[a for a in fold if a['accepted']]
        folds.append(dict(fold=f,n=n,accepted=len(keep),correct=hits,
                          wrong_accepted=sum(a['edited']!=a['y'] for a in keep),
                          wrong_core=count_wrong(fold,'edited',CORE),
                          wrong_core_accepted=count_wrong(keep,'edited',CORE),
                          wrong_external_accepted=count_wrong(keep,'edited',EXTERNAL),
                          sealed_sha256=sha(raw)))
        all_records.extend(fold)
    return names,all_records,result,folds,sha(result_bytes)

def count_wrong(rows,k,dest):
    return sum(r[k] in dest and r[k]!=r['y'] for r in rows)

def verify(names,rows,result):
    base=result['all']
    require(len(rows)==base['n'],'n')
    summaries={}
    for k in ARMS:
        table=Counter((r['y'],r[k]) for r in rows)
        actual=Counter(r['y'] for r in rows)
        proposed=Counter(r[k] for r in rows)
        hits=sum(table[n,n] for n in names)
        f1=sum(2*table[n,n]/max(1,actual[n]+proposed[n]) for n in names)/len(names)
        pairs=[table[a,b] for a,b in result['pairs']]
        ref=base['arms'][k]
        require(hits==ref['correct'] and abs(f1-ref['macro_f1'])<1e-12 and
                pairs==ref['inquiry_to_mutation'],'aggregate '+k)
        summaries[k]=dict(correct=hits,macro_f1=f1,listed_pair_sum=sum(pairs))
    won=sum(r['edited']==r['y']!=r['reference'] for r in rows)
    lost=sum(r['edited']!=r['y']==r['reference'] for r in rows)
    keep=[r for r in rows if r['accepted']]
    counts=dict(n=len(rows),won=won,lost=lost,accepted=len(keep),
                wrong_accepted=sum(r['edited']!=r['y'] for r in keep))
    require(all(base[k]==v for k,v in counts.items()),'paired and selective')
    return dict(**counts,arms=summaries)

def details(rows,k,scope,queries):
    wrong=[r for r in rows if r[k] in scope and r[k]!=r['y']]
    return dict(reference_in_scope=sum(r['y'] in scope for r in rows),
                proposed=sum(r[k] in scope for r in rows),wrong=len(wrong),
                wrong_from_outside_scope=sum(r['y'] not in scope for r in wrong),
                wrong_within_scope=sum(r['y'] in scope for r in wrong),
                wrong_from_outside_broad=sum(r['y'] not in BROAD for r in wrong),
                wrong_from_queries=sum(r['y'] in queries for r in wrong),
                wrong_from_stop_or_negate=sum(r['y'] in STOP for r in wrong),
                wrong_from_assent=sum(r['y'] in ASSENT for r in wrong),
                in_scope_sent_outside=sum(r['y'] in scope and r[k] not in scope for r in rows))

def section(names,rows,k,pairs,queries,extra=False):
    out=dict(n=len(rows),wrong=sum(r[k]!=r['y'] for r in rows),
             query_support=sum(r['y'] in queries for r in rows),
             scopes={key:details(rows,k,S,queries) for key,S in SCOPES.items()})
    cm=Counter((r['y'],r[k]) for r in rows)
    truth=Counter(r['y'] for r in rows)
    out['listed']=[dict(source=a,destination=b,support=truth[a],n=cm[a,b]) for a,b in pairs]
    if extra:
        out['destinations']={label:dict(proposed=sum(r[k]==label for r in rows),
            wrong=count_wrong(rows,k,{label}),from_query=sum(cm[a,label] for a in queries))
            for label in sorted(BROAD)}
        out['wrong_to_broad']=[[a,b,n] for (a,b),n in sorted(cm.items(),key=lambda x:(-x[1],x[0]))
                               if b in BROAD and a!=b]
        out['protective']={s:dict(truth=truth[s],right=cm[s,s],
             into_broad=sum(cm[s,b] for b in BROAD),as_assent=sum(cm[s,b] for b in ASSENT),
             as_affirm=cm[s,'general_affirm'],as_confirm=cm[s,'general_confirm'])
             for s in sorted(STOP)}
    return out

def transitions(data,key,scope):
    def bad(row,k):
        return row[k] in scope and row[k]!=row['y']
    fixed=sum(bad(r,key) and not bad(r,'edited') for r in data)
    new=sum(not bad(r,key) and bad(r,'edited') for r in data)
    both=sum(bad(r,key) and bad(r,'edited') for r in data)
    return dict(no_longer_wrong_active=fixed,new_wrong_active=new,both_wrong_active=both,
                net_more=new-fixed)

def main(root,folder,data,out):
    names,rows,res,folds,ident=parse(root,folder,data)
    checks=verify(names,rows,res)
    keep=[r for r in rows if r['accepted']]
    skip=[r for r in rows if not r['accepted']]
    queries={n for n in names if n.endswith('_query')}|{'email_querycontact'}
    sections={k:section(names,rows,k,res['pairs'],queries,k=='edited') for k in ARMS}
    sections['selective']=section(names,keep,'edited',res['pairs'],queries,True)
    sections['abstained_counterfactual']=section(names,skip,'edited',res['pairs'],queries)
    for name in SCOPES:
        for metric,val in sections['edited']['scopes'][name].items():
            require(val==sum(sections[p]['scopes'][name][metric] for p in
                   ('selective','abstained_counterfactual')),'partition')
    changes={a:{name:transitions(rows,a,S) for name,S in SCOPES.items()}
             for a in ('original','reference','mix')}
    audit=dict(scope='post-hoc offline label-level routing; no user utterances retained',
        script_sha256=sha(Path(__file__).read_bytes()),index_sha256=INDEX,results_sha256=ident,
        git_revision=REVISION,numpy=np.__version__,fixture_blobs=576,folds=folds,
        checked=checks,groups={k:sorted(S) for k,S in SCOPES.items()},
        query_labels=sorted(queries),by_policy=sections,change_vs=changes,
        declared_action_count=res['executed_actions'])
    with out.open('x') as f:
        json.dump(audit,f,sort_keys=True,indent=1,allow_nan=False)
        f.write('\n')
    print(checks)
    for key,d in sections.items():
        print(key,d['n'],d['wrong'],d['query_support'],
              [(s,x['proposed'],x['wrong'],x['wrong_from_queries']) for s,x in d['scopes'].items()])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('data',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--root',type=Path,default=HERE)
    ap.add_argument('--results',type=Path)
    args=ap.parse_args()
    main(args.root,args.results or args.root/'results'/'home_edit',args.data,args.out)
