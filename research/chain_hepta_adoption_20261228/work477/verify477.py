"""Offline calculations over recorded method digests, Git metadata and test outcomes."""
from pathlib import Path
import hashlib
import json

HERE=Path(__file__).resolve().parent
SPARSE='test_actual_git_sparse_layout_and_old_omission'
PINS={
 'projection':'08b8d3d4fa85a4e9c3ab7d40803954ee92940fdeef31336874a8bee87c24ce39',
 'offline':'687a4491a78f4df31e29d9fb800365321fb2a957f31ac21aee9737d4e63927bd',
 'file':'afb1689dda31fbfd379ac4c1f863b8452bb5555b6e3144214292f78480df2698'}
GITS=['git version 2.47.3','git version 2.56.1']
MODES=['full','shallow','shallow_detached_sparse','shallow_detached_sparse_partial']

def check(condition):
    if not condition:
        raise ValueError('inconsistent projection or local test receipt')
def read(name):
    b=(HERE/(name+'477.json')).read_bytes()
    check(hashlib.sha256(b).hexdigest()==PINS[name])
    return json.loads(b)

def oid(kind,b):
    return hashlib.sha1(kind.encode()+b' %d\0'%len(b)+b).hexdigest()
def tree(rows):
    children={}
    for path,blob in rows.items():
        name,sep,tail=path.partition('/')
        if sep:
            children.setdefault(name,{})[tail]=blob
        else:
            children[name]=blob
    raw=[]
    for name,value in children.items():
        sub=isinstance(value,dict)
        blob=tree(value) if sub else value
        entry=(b'40000 ' if sub else b'100644 ')+name.encode()+b'\0'+bytes.fromhex(blob)
        raw.append((name+'/'*sub,entry))
    return oid('tree',b''.join(v for _,v in sorted(raw)))
def commit(rows,parent=None):
    who='fixture <fixture@example.invalid> 978307200 +0000'
    text='tree '+tree(rows)+'\n'
    if parent:
        text+='parent '+parent+'\n'
    text+='author '+who+'\ncommitter '+who+'\n\n'+('fixture' if parent else 'previous')+'\n'
    return oid('commit',text.encode())

def source(p):
    m=p['methods']
    sites=p['sites']
    check(m['original']['unchanged']==m['candidate']['unchanged']==m['upstream']['unchanged'])
    unchanged=set(m['original']['unchanged'])-{'setUp'}
    check(len(unchanged)==7 and unchanged|{SPARSE}==set(sites['upstream']))
    check(sites['original']==sites['candidate'])
    check(all(sites['original'][k]==sites['upstream'][k] for k in unchanged))
    a,b,c=[m[k]['sparse_sites'] for k in ('original','candidate','upstream')]
    check([i[1:] for i in a]==[i[1:] for i in b])
    check(len(a)==6 and len(c)==9 and [i[2] for i in a]==[i[2] for i in c[3:]])
    check(sum(i[1]!=j[1] for i,j in zip(a,c[3:]))==1)
    check(m['original']['commands']['131']=='clone' and m['upstream']['commands']['153']=='checkout')
    counts={k:sum(row[0] for row in v.values()) for k,v in sites.items()}
    check(counts=={'original':29,'candidate':29,'upstream':32})
    ids=p['identities']
    check(len(ids)==p['manifest_file_count']+1==15 and p['readback_count']==3 and p['unavailable_count']==12)
    check(p['delta_entries']==55 and p['changes']==[33,16])
    old=ids['SOURCE_BEFORE.txt']
    new=ids['renewal_inputs_tests.py']
    check(new[0]==p['applied_sha256'] and old[3]+33-16==new[3]==167)
    check(old[:3]==[p['reference_pins']['original'][k] for k in ('sha256','blob','size')])
    check(p['fixture'][p['test_path']][:2]==old[1:3])
    check(new[1]=='d76246d095ec02678f9dde2c9d3e19da6de82a8a')
    r=p['archived_run']
    check(r['run']==52496722335 and r['job']==162408115863 and r['command']==['clone',131,128])
    check(r['head']=='a546cf02c065f827c64e78e4f67b74b3a77018a5' and r['git']=='2.56.1')
    check([r['steps'][str(i)] for i in range(4,8)]==['success','failure','skipped','success'])
    check(r['artifacts']==0 and not r['env_marker_in_log'] and not r['lazy_fetch_diagnostic_in_log'])
    check(r['tests']=={n:'ok' if n in unchanged else 'ERROR' for n in unchanged|{SPARSE}})
    check(r['preserved_old_materialized']==8 and r['local_summaries']['fixed_ci_layout']=='8/8 exit0')
    return counts,dict(run=r['run'],job=r['job'],passed=list(r['tests'].values()).count('ok'),
                  errors=list(r['tests'].values()).count('ERROR'),cpu=r['steps']['6'],artifacts=r['artifacts'],
                  manifest_verified=p['manifest_file_count'],manifest_unavailable_groups=p['unavailable_count'],
                  post_fix_raw_records=0,hosted_cause_confirmed=False)

def cases(p,label,policy):
    records=p['strict_prior']
    if label=='upstream':
        current=read(policy)
        check(current['python']==p['python'] and current['policy']==policy)
        blob=current['version']
        check(blob==p['identities']['renewal_inputs_tests.py'][1])
        groups=[current['tests'][0::2],current['tests'][1::2]]
    else:
        blob=p['reference_pins'][label]['blob']
        groups=[[r for r in group if r['version']==label] for group in records]
    names=sorted(p['sites'][label])
    details=[]
    marker=oid('blob',b'unselected fixture\n')
    for outside,group in enumerate(groups):
        check([r['git'] for r in group]==GITS)
        files={k:v[0] for k,v in p['fixture'].items()}
        files[p['test_path']]=blob
        if outside:
            files['unrelated/docs/anchor.txt']=marker
        projection=commit(files,commit({}))
        attempts=passes=suites=0
        for batch in group:
            check(batch['projection_commit']==projection)
            check([r['profile'] for r in batch['rows']]==(MODES[-1:] if outside else MODES))
            for r in batch['rows']:
                sparse='sparse' in r['profile']
                check(r['source_unchanged'] and r['shallow']==(r['profile']!='full'))
                check(r['history']==2-int(r['shallow']) and r['workflow_from_git']==r['detached']==sparse)
                if outside:
                    check(r['omitted_blob']==marker and r['omitted_remains_unfetched'])
                passed=r['passed'] if label=='upstream' else [names[i] for i in r['passed']]
                check(passed==sorted(set(names)-set(r['errors'])))
                failed=bool(r['errors'])
                check(r['reported_ok']==(not failed) and r['rc']==int(failed))
                check(r['errors'] in ({},{SPARSE:'ERROR'}))
                check(r['clone128']==(failed and label=='original'))
                if label=='upstream':
                    check(r['git_no_lazy_fetch']==('1' if policy=='offline' else None))
                    detail=[r[k] for k in ('subcommands','status','source_lines')]
                    check(detail==([['checkout'],[128],[153]] if failed else [[],[],[]]))
                attempts+=len(names)
                passes+=len(passed)
                suites+=int(not failed)
        details.append(dict(passed=passes,checks=attempts,passed_suites=suites,local_commit=projection))
    return dict(standard=details[0],outside=details[1],passed=sum(d['passed'] for d in details),
                checks=sum(d['checks'] for d in details),passed_suites=sum(d['passed_suites'] for d in details))

def main():
    p=read('projection')
    counts,archive=source(p)
    required={k:v for k,v in p['fixture'].items() if v[2]}
    check(len(p['fixture'])==44 and len(required)==39)
    omitted=sum(k.startswith('tools/hcsn/stochastic_renewal_20261229/') for k in required)
    check(omitted==2 and sum(v[1]==0 for v in required.values())==3)
    table={name:cases(p,name,'offline') for name in ('original','candidate','upstream')}
    supplemental=cases(p,'upstream','file')
    check([r['passed'] for r in table.values()]==[78,80,70] and supplemental['passed']==80)
    print(json.dumps(dict(head=p['commit'],python=p['python'],git=GITS,unique_tests=len(p['sites']['upstream']),
        assertion_sites=counts,current_sparse_sites_added=3,required=len(required),without_stochastic=len(required)-omitted,
        required_bytes=sum(v[1] for v in required.values()),archive=archive,file_protocol_no_lazy_fetch=table,
        file_protocol_default_upstream=supplemental,upstream_failure_location=['checkout',153,128],
        new_suite_runs=20,new_cpu_qualification_runs=0,new_remote_runs=0,current_hosted_status_measured=False),
        sort_keys=True,indent=2))
if __name__=='__main__':
    main()
