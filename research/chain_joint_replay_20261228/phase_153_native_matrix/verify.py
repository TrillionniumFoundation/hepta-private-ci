"""Offline consistency audit of pinned three-version native run, including its previous failures."""
import argparse
import ast
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import zlib

HERE=Path(__file__).resolve().parent
PIN='bf7e6f72d1807ef5c04a9fc9f5b797f9aa974a89c1132919e355a4f3931e25a2'
H=lambda b:sha256(b).hexdigest()
PREFIX='cell::version_retention::tests::shard_plan::capacity::process41::'
RS='provider_identity_survives_budget_refusal_and_consumer_process_restart'
ANC='eaedde85ec8d8591dcb2c5f49f6afdbbcfcbe8e5'
COMMIT={'A':'1b2bedcd13554c7abe07aa0a37b3c27a923fe3a7','B':'f233aef5d0749e14900734eddf900bb8d12d80f9',
        'E':'0fe983d8f9eb10f42748fe63b9a75c374d9d9756'}
PLAN='19762e61dc440ee151362120fc770d40a52e9e9118b8c2661b42e53ee2fbe832'
PROTO='ce5c0fd53ff122fa7fad6a684012ee3c024e85b4d00bf5393e2a9bc44d3fdde0'
FIXTURE='6a7344dcdcaa7292da5751f26eac5b7ede4df695673421f77703952a62d480c0'
N={'A':992,'B':995,'E':996}
HEX='[0-9a-f]{64}'
UTC=r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def only(expr,text):
    vals=re.findall(expr,text,re.M)
    need(len(vals)==1,'expected one '+expr[:32])
    return vals[0]


def read():
    data=(HERE/'bindings.json').read_bytes()
    need(H(data)==PIN,'frozen bindings')
    return json.loads(data)


def outer(evt,rc=0):
    need(type(evt['exit']) is int and evt['exit']==rc and evt['state']==('succeeded' if rc==0 else 'failed'),
         'outer job')
    if not evt['locations_normalized']:
        need(H(evt['output'].encode())==evt['output_sha256'],'unchanged output')
    return evt['output']


def trees(log,expected):
    rows=re.findall(r'^tree (\w+) (\d+) (\d+)$',log,re.M)
    need(rows==[(t,'5694','36222') for t in expected],'source snapshots')


def sources(doc):
    p=doc['releases']
    layouts=doc['schedules']['layouts']
    need([x[0] for x in layouts]==list('ABE') and len(set(x[4] for x in layouts))==3,'three versions')
    prev=p['earlier']
    for version,folder,label,tree,binary,roster in layouts:
        this=p[version]
        need(this['tree']==tree and this['commit']==COMMIT[version] and this['parent']==prev['commit']
             and this['ancestor']==prev['tree'],'metadata chain')
        need(this['review']==dict(exit=0,commit=this['commit'],tree=tree),'reviewed objects')
        prev=this
    expected={k:v for key in ['earlier','A','B'] for k,v in p[key]['files'].items()}
    need(len(expected)==10 and doc['inputs']['s139objects']==doc['inputs']['s139joint']==expected,'B bindings')
    need(len(p['E']['files'])==6 and doc['inputs']['s149stage']==p['E']['files'],'E bindings')
    cap=p['E']['capacity_source']
    need(cap['git_blob']==p['E']['files'][cap['file']] and
         set(map(int,cap['lines_sha256']))=={82,144,149,156,160,186,355,369,370,371,373,374,
                                             1828,1834,1839,1843,1849,1854},'source location')
    return {v:{'tree':t,'binary':b,'roster':h,'commit':COMMIT[v]} for v,_,_,t,b,h in layouts}


def summary(log,case,version,rc,children=0):
    need(rc in (0,101) and log.count('test '+case+' ... ')==children+1,'test identity')
    found=re.findall(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;',log,re.M)
    expected=('ok','1','0') if not rc else ('FAILED','0','1')
    need(found==[expected+('0','0',str(N[version]-1))]*(children+1)
         and log.count('test result:')==children+1,'native outcome')


def matrix(doc,versions,data):
    raw=outer(doc['events']['s148joint'])
    need(H(data)==doc['pins']['redo148/matrix.json'] and
         only(r'^sealed (\d+) (\w+) (\d+)$',raw)==(str(len(data)),H(data),'12'),'matrix seal')
    events=json.loads(data)
    need(events['layouts']==doc['schedules']['layouts'] and
         events['check']=='read-only logical equality' and events['mount']=='ext4' and
         'initialized ext4' in raw,'matrix inputs')
    trees(raw,[versions[v]['tree'] for v in 'ABE'])
    schedule=[]
    for writer,readers in [('E','EAB'),('A','AEB'),('B','BEA')]:
        schedule.append((writer,writer,'cold'))
        schedule.extend((writer,r,'readback') for r in readers)
    lines=re.findall(r'^(\S+\.log) (\d+) (\d+) (\d+|None)$',raw,re.M)
    need(len(lines)==len(events['calls'])==len(schedule),'matrix denominator')
    outputs={}
    pids=set()
    for r,(a,b,phase),line in zip(events['calls'],schedule,lines,strict=True):
        log=r['log']
        target=PREFIX+phase
        need((r['writer'],r['reader'],r['file'])==(a,b,f'{a}-{b}-{phase}.log') and r['rc']==0
             and r['call']==[target,'--exact','--ignored','--test-threads=1','--nocapture']
             and H(log.encode())==r['sha256'] and r['program']==versions[b]['binary'],'native matrix process')
        summary(log,target,b,r['rc'])
        markers=[(k,json.loads(v)) for k,v in re.findall(r'R41_([A-Z]+) (\{[^\n]+\})',log)]
        need(dict(markers)==r['events'] and [k for k,v in markers]==(['INPUT','COLD'] if phase=='cold' else ['READBACK'])
             and r['pid'] not in pids and all(v['pid']==r['pid'] for k,v in markers),'recorded markers')
        pids.add(r['pid'])
        timing=None
        if phase=='cold':
            arg=r['events']['INPUT']
            ident=H(b''.join(bytes(arg[f]) for f in ('version','request','anchor')))
            c=r['events']['COLD']
            timing=c['elapsed_ns']
            need(ident==FIXTURE and c['ok'] is True and c['output'] is True and c['error'] is None
                 and c['expired'] is False and type(timing) is int and 0<timing<10**10,'creation')
            outputs[a]=dict(elapsed_ns=timing,creation_sha256=r['sha256'],readbacks={})
        else:
            ev=r['events']['READBACK']
            need((ev['bytes'],ev['logical'],ev['funding'],bytes(ev['pin']).hex())==
                 (1440802,5529923,768,PROTO),'reader')
            outputs[a]['readbacks'][b]=r['sha256']
        need(line==(r['file'],'0',str(r['pid']),str(timing)),'matrix outer and inner')
    schemas=events['schemas']
    need(set(schemas)==set('ABE') and schemas['A']==schemas['B']==schemas['E'],'schema equality')
    db=schemas['A']
    need(db['plan']==[1440802,PLAN] and db['manifest'][:2]==[770,237076] and db['payload'][:2]==[896,5292847]
         and db['manifest'][1]+db['payload'][1]==5529923,'reference projections')
    return dict(summaries=outputs,processes=len(pids),cold=3,cross=6,same=3,mount=events['mount'],
                schema=db,protocol_pin=PROTO,fixture_digest=FIXTURE)


def commands(text,labels):
    begins=re.findall(r'^begin (\S+) '+UTC+'$',text,re.M)
    need(begins==labels,'command dispatch')
    statuses={}
    for key in labels:
        rc,n,h=only(r'^'+key+r' (\d+) (\d+) ('+HEX+r') ',text)
        need(rc=='0','command exit '+key)
        if 'format' in key:
            need(n=='0' and h==H(b''),'format check')
        if 'dev' in key or key.startswith('staged'):
            msg=only(r'^'+key+r' 0 \d+ \w+ (\{.*\})$',text)
            mode='--dev' if 'dev' in key else '--staged'
            need(len(msg)+1==int(n) and H((msg+'\n').encode())==h and
                 json.loads(msg)==dict(result='PASS',mode=mode,project='trillionnium-chain',packages=26,
                 branch='feature/chain-cell-transition-evidence-20261227-ce49',remote_policy_mutated=False),'preflight')
        statuses[key]=dict(exit=int(rc),output_bytes=int(n),reported_sha256=h)
    return statuses


def inputs(doc,tag,log):
    pairs=re.findall(r'^input (\S+) ([0-9a-f]{40})$',log,re.M)
    need(dict(pairs)==doc['inputs'][tag] and len(pairs)==len(doc['inputs'][tag]),'source inputs')
    edits=ast.literal_eval(only(r'^edits (\[.+\])$',log))
    need(len(set(edits))==len(edits)==6 and set(edits)<=dict(pairs).keys(),'edits')
    return dict(compared=len(pairs),changed=len(edits))


def prepare(doc,versions):
    events=doc['events']
    first=outer(events['s139joint'],1)
    trees(first,[ANC])
    name='trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs'
    need(only(r'^AssertionError: (.+)$',first)==name and 'line 101, in <module>' in first
         and not re.search(r'^(run |terminal |input |codes )',first,re.M),'first prebuild boundary')
    b=versions['B']['tree']
    e=versions['E']['tree']
    prep=outer(events['s149stage'])
    trees(prep,[b,e])
    need(only(r'^restore (\w+)$',prep)==e and only(r'^prepared (\w+) '+UTC+'$',prep)==e
         and not re.search(r'^(run |terminal |codes )',prep,re.M),'stage boundary')
    return dict(initial_B=dict(source=ANC,outer_exit=1,tests_started=0,assertion_file=name,
                     commands=commands(first,['joint-dev'])),
                prepare_E=dict(source=b,target=e,outer_exit=0,tests_started=0,inputs=inputs(doc,'s149stage',prep),
                     commands=commands(prep,['restore-dev-2','restore-format'])))


def unpack(doc,label,packed):
    key='s153raw'+label
    raw=outer(doc['events'][key])
    body=zlib.decompress(base64.b64decode(packed,validate=True))
    count=28 if label=='joint' else 29
    need(H(packed)==doc['pins']['redo148/'+label+'153.zb64'] and
         only(r'^length (\d+)$',raw)==str(count) and
         only(r'^sealed (\d+) (\w+) (\d+) (\w+)$',raw)==(str(len(packed)),H(packed),str(len(body)),H(body)),
         'desktop collection')
    result=json.loads(body)
    need(not re.search(rb'/(?:home|Users|workspace|mnt|tmp|var)/',body),'private path')
    return result


def suite(doc,versions,version,records):
    joint=version=='B'
    key,label=('s139objects','joint') if joint else ('s149run','restore')
    log=outer(doc['events'][key])
    tree=versions[version]['tree']
    trees(log,([ANC] if joint else [])+[tree]*(4 if joint else 3))
    extra={}
    if joint:
        need(only(r'^joint (\w+)$',log)==tree,'joint ID')
        extra=inputs(doc,key,log)
    steps=(['joint-dev-2','joint-format'] if joint else [])+['staged-'+label,'build-'+label,label+'-lint']
    tasks=commands(log,steps)
    binary,sha,roster,count=only(r'^ready '+label+r' (\S+) (\w+) (\w+) (\d+)$',log)
    need(sha!=versions[version]['binary'] and roster==versions[version]['roster'] and
         int(count)==N[version],'corresponding roster')
    need(records['sha']==H(records['attempts'].encode()),'attempts file')
    journal=[json.loads(row) for row in records['attempts'].splitlines()]
    selectors=doc['schedules'][version]
    codes=ast.literal_eval(only(r'^codes (\[.+\])$',log))
    expected_n=28 if joint else 29
    need(len(journal)==len(records['logs'])==len(selectors)==len(set(selectors))==len(codes)==expected_n and
         len(re.findall('^run ',log,re.M))==expected_n,'all tests retained')
    full=[]
    failures=[]
    children=0
    for i,entry in enumerate(journal):
        tag=f'{label}-case-{i}'
        need(entry['label']==tag and entry['file']==tag+'.log' and entry['binary']==binary and
             entry['sha256']==sha and entry['rc']==codes[i] and codes[i] in (0,101),'exact attempt')
        case=entry['argv'][0]
        restart=case.endswith('::'+RS)
        flags=['--exact','--nocapture','--test-threads=1']+(['--ignored'] if restart else [])
        need(case.startswith('cell::') and case.split('::')[-1]==selectors[i] and entry['argv'][1:]==flags,
             'selector and options')
        text=records['logs'][entry['file']]
        need(H(text.encode())==entry['output_sha256'] and len(text.encode())==entry['bytes']
             and entry['elapsed_ns']>0,'entire test log')
        prefix=f"run {tag} {codes[i]} {entry['output_sha256']} "
        need(log.count('\n'+prefix+text[-800:]+' ')==1,'runner suffix and digest')
        child_count=2 if restart and codes[i]==0 else 0
        summary(text,case,version,codes[i],child_count)
        children+=child_count
        full.append(case)
        if codes[i]:
            failure=dict(selector=case,tag=tag,exit=codes[i],log_sha256=entry['output_sha256'])
            if restart and 'last_stage=reply_header' in text:
                pattern=r'last_stage=reply_header elapsed_ns=(\d+) received_bytes=0 failure=Some\(\("io", Some\(WouldBlock\), Some\(11\)\)\)'
                elapsed=int(only(pattern,text))
                need('tests.rs:1445:18:' in text,'reply header marker')
                failure.update(stage='reply_header',received_bytes=0,elapsed_ns=elapsed,kind='WouldBlock',os_code=11)
            elif not joint and i==23:
                need(case.endswith('::retained_shard_plan_batched_source_matches_direct_65_and_128_chunk_plans')
                     and 'tests/shard_plan_capacity.rs:374:14:' in text
                     and 'called `Result::unwrap()` on an `Err` value: CacheWriterBusy' in text,'source batch marker')
                failure.update(stage='write_capacity_batches',kind='CacheWriterBusy',line=374,column=14,
                   source=doc['releases']['E']['capacity_source']['git_blob'],
                   operation='put_chunk_batch_with_deadline',first_batch_succeeded=True,
                   batch_number=None,capacity=None,possible_capacities=[65,128],
                   reached_create_for_failing_capacity=False)
            else:
                raise ValueError('unexpected failure')
            failures.append(failure)
    if joint:
        need([r['tag'] for r in failures]==['joint-case-25'] and failures[0]['elapsed_ns']==204602246,'original failure')
    else:
        need([r['tag'] for r in failures]==['restore-case-23'] and children==2 and
             all(codes[i]==0 for i in (0,24,26)),'restore failures and controls')
    terminal,observed_tree=only(r'^terminal (\d+) (\w+) '+UTC+'$',log)
    need(terminal==str(max(codes)) and tree==observed_tree,'terminal vs native statuses')
    return dict(tree=tree,archive_journal_sha256=records['sha'],binary_sha256=sha,roster_sha256=roster,
         outer_exit=doc['events'][key]['exit'],terminal=int(terminal),codes=codes,attempted=len(codes),
         passed=codes.count(0),failed=codes.count(101),failed_cases=failures,commands=tasks,
         additional_child_summaries=children,selectors=full,**extra)


def audit(doc):
    versions=sources(doc)
    matrix_report=matrix(doc,versions,(HERE/'matrix.json').read_bytes())
    boundary=prepare(doc,versions)
    suites={v:suite(doc,versions,v,unpack(doc,name,(HERE/(name+'153.zb64')).read_bytes()))
            for v,name in [('B','joint'),('E','restore')]}
    repeated=set(suites['B']['selectors'])&set(suites['E']['selectors'])
    need(len(repeated)==26,'overlapping selectors')
    pairs={case:(suites['B']['codes'][suites['B']['selectors'].index(case)],
                 suites['E']['codes'][suites['E']['selectors'].index(case)]) for case in repeated}
    counts={f'{x},{y}':list(pairs.values()).count((x,y)) for x in (0,101) for y in (0,101)}
    need(counts=={'0,0':24,'101,0':1,'0,101':1,'101,101':0},'common selectors outcomes')
    return dict(versions=versions,lock_sha256=doc['lock'],rog=matrix_report,desktop_prepare=boundary,
                desktop=suites,common_desktop_selectors=len(repeated),common_exit_pairs_be=counts,desktop_cross_readers=0,
                scope='frozen functional evidence only; separate from discovery runs; no deployment decision')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--stage96',type=Path)
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    doc=read()
    if args.stage96:
        need(doc==runpy.run_path(str(HERE/'extract.py'))['get'](args.stage96),'fresh projection')
    out=json.dumps(audit(doc),indent=2,sort_keys=True)+'\n'
    if args.check:
        need((HERE/'verified.json').read_text()==out,'result')
        print('OK: ROG three writers and nine readers; Desktop outcomes retained')
    else:
        print(out,end='')
