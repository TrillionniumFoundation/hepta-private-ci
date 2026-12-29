"""Replay two stock ordinary-turn test reports from saved, unmodified bytes (Python 3.10+)."""
import hashlib, json, re
from pathlib import Path

D=Path(__file__).resolve().parent
SRC="878b8f9bbdd03b642ff9745283126232fa83210e"
REF="1fc7af8ec38b8b701660e010ca139e39920859d2f0562071f3f0221b2cb0c45f"
FIXED={"text162.json":"63fe2e35da760cd94cf0641ef5efa95a6a9e10bae0c8bfabe734c2fc6a4d03e5",
       "twin162.json":"228ce4613af18af94d9a109d68f09e7381bc9b8f0efaaa93c9047aa50f8a478d",
       "projection115.json":"00e8397095941be203fe8de67398abcabdf1e198dff87ed5100187b83cc99269",
       "before162.json":"96e6870b6df5c1221589b47b0b0e77bec78301b0b251c26de96db2b0d36b7a0c",
       "projection162.json":"4b114a48e538f863c9ce0be3af58bcb9be5f91bb539cf53f0e965e898fa951b2"}

def sha(data):
    return hashlib.sha256(data).hexdigest()
def need(x,label):
    if not x:raise ValueError(label)
def load(name):
    raw=(D/name).read_bytes()
    if name in FIXED:need(sha(raw)==FIXED[name],name)
    return json.loads(raw)
def actions():
    out={'bootstrap':'bootstrap','after-prefix':'packet-status','after-task':'packet-status'}
    for p,n in [('init',4),('task',7)]:
        for i in range(n):out[f'{p}-{i}']='submit' if i==1 else 'packet-status'
    return out
def receipt(cal,b):
    need(set(cal)=={k+'.json' for k in actions()},'calibration inventory')
    commands={}
    for name,action in actions().items():
        entry,raw=[v.encode() for v in cal[name+'.json']]
        meta=json.loads(entry)
        is_cli=name!='bootstrap'
        need(meta['production'] is False and meta['development'] is is_cli,'scope')
        need(meta['exit']==0 and meta['command']==action,'invocation')
        need(meta['output_bytes']==len(raw) and meta['output_sha256']==sha(raw),'output')
        need(meta['receiver_source']==meta['fixture_source']==SRC,'receiver source')
        need(meta['program_sha256']==b['cli' if is_cli else 'helper']['sha256'],'executable')
        commands[name]=dict(action=action,bytes=len(raw),output_sha256=sha(raw),entry_sha256=sha(entry),exit=0)
    for name,dep in [('after-prefix',1),('after-task',0)]:
        status=json.loads(cal[name+'.json'][1])['result']
        need(status['stored_exact'] and status['active_chain_member'] and status['active_depth']==dep and
             status['active_tip_height']==2 and status['block_height']==2-dep,'observed height')
        need(all(status[k] is False for k in ('production_activation','finality_authority','execution_authority',
               'global_absence_authority','confirmation_authority')),'scope bits')
    need(len({cal[f'task-{i}.json'][1] for i in range(2,7)}|{cal['after-task.json'][1]})==1,'cold reread')
    return commands

def reconstruct(tag,cal):
    need(re.fullmatch('[0-9a-f]{64}',tag),'session')
    raw=[cal[f'task-{i}.json'][1].encode() for i in range(7)]
    def marker(label,data):return sha(label+b'\0'+tag.encode()+data)
    a=marker(b'B04_NEXT',raw[3])
    b=marker(b'B04_RESUME',a.encode()+b'3'+raw[5])
    c=marker(b'B04_FINISH',b.encode()+raw[6])
    return dict(next_binding=a,resume_binding=b,response_binding=c,session_tag=tag,
        reference_sha256=REF,production=False,submit_calls=1,outputs=[
        dict(action=actions()[f'task-{i}'],index=i,bytes=len(data),sha256=sha(data)) for i,data in enumerate(raw)])

def verify(rows,raw,old,new,pre):
    need(set(rows)=={old['session'],new['session']}==set(raw)-{'cal'},'session set')
    need(pre==dict(build=new['build'],markers=new['phases']['markers']),'before versus after')
    bb,aa=old['build'],new['build']
    need([bb['cargo_lock'],bb['bazel_lock']]==aa['locks'],'lock identities')
    for key in ['fixture','fixture_pins','pinned_test_inputs','receiver','receiver_tree','helper','cli','test']:
        need(bb[key]==aa[key],key)
    need(aa['receiver']==SRC,'fixed external receiver')
    programs=set(aa['binaries'])
    need(len(programs)==5 and programs==set(bb['binaries']),'program inventory')
    same=[name for name in programs if aa['binaries'][name]==bb['binaries'][name]]
    need(same==['hepta-cell-population'],'rebuilt executables')
    cal=raw['cal']
    commands=receipt(cal,aa)
    reports=[]
    original=[]
    for obj,pub in [(old,'fixture115'),(new,'join151')]:
        s=obj['session']
        info=rows[s]
        text=raw[s]
        rec=obj['receiver']
        prog=obj['build']['binaries']['hepta-infer-worker']
        phase=obj['phases']
        git=load(pub+'-published.json')
        need(git['dest']==git['after'] and git['tree']==obj['build']['tree'],'tree')
        if pub=='join151':need(git['dest']==aa['commit'] and git['ancestor']==aa['parent_tree'],'revision')
        need(rec['commands']==commands,'all calibration entry and output pins')
        need({k+'.json':r['entry_sha256'] for k,r in commands.items()}==info['headers'],'per-call pins')
        need(info['report']==sha(text['report'].encode())==rec['report_sha256'],'raw report pin')
        report=json.loads(text['report'])
        need(report==reconstruct(info['tag'],cal),'three stage bindings')
        need(info['keys']==sorted(report) and info['fields']=={k:sha(json.dumps(v,sort_keys=True).encode())
             for k,v in report.items()},'field identities')
        reports.append(report)
        caller=text['caller']
        need(info['caller']==sha(caller.encode())==obj['caller']['sha256'] and
             len(caller.encode())==obj['caller']['bytes'],'caller pin')
        starts='test '+phase['test']+' ... '
        rawlines=[v.removeprefix(starts) for v in caller.splitlines() if 'B04_' in v]
        need(len(rawlines)==66 and rawlines==info['rows'] and caller.count(starts)==1,'unmodified markers')
        original.append(rawlines)
        need(rawlines[0]==f"B04_HOST verified_sha256={prog['sha256']} bytes={prog['bytes']}",'worker')
        need(rawlines[54].endswith(' remaining_ms='+str(phase['remaining_ms'])),'time')
        ending='test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 26 filtered out; finished in '
        need(caller.count('test result:')==1 and caller.endswith(ending+phase['duration_seconds']+'s\n\n'),'caller success')
        markers=[]
        for line in rawlines:
            if 'verified_sha256=' not in line:line=re.sub(r'(?<==)[a-f0-9]{64}(?= |$)','*',line)
            line=re.sub(r'logits=\[[-0-9,\[\]]+\]$','logits=*',line)
            markers.append(re.sub(r'remaining_ms=[0-9]+$','remaining_ms=*',line))
        need(markers==phase['markers'],'full stage order')
        need(phase['stock_completed_reopened_revisions']==phase['source_denied_after_revocations']==[3,5]
             and phase['prefix_recovered'] is False and phase['prefix_only_held'] is True
             and phase['retained_worker'] is False and rec['linked']['external_adoption'] is False,'stage limits')
    changed=[i for i,(a,b) in enumerate(zip(*original,strict=True)) if a!=b]
    need(changed==[0,54] and original[0][54].split('remaining_ms=')[0]==original[1][54].split('remaining_ms=')[0],'observed changes')
    fields=sorted(key for key in reports[0] if reports[0][key]!=reports[1][key])
    need(fields==['next_binding','response_binding','resume_binding','session_tag'],'session variation')
    need({k:v for k,v in old['receiver'].items()if k!='report_sha256'}==
         {k:v for k,v in new['receiver'].items()if k!='report_sha256'},'receiver')
    return dict(ordinary_test_runs=2,cli_calls_per_session=13,helpers_per_session=1,
        equal_raw_markers=64,changed_raw_marker_positions_zero_based=changed,
        identical_call_outputs_per_session=14,recomputed_bindings_per_session=3,
        changed_report_fields=fields,full_session_recovery=[3,5],receiver_source=SRC,
        receiver_task_active_depth=0,unchanged_programs=same,hepta_head=aa['commit'],
        prefix_recovered=False,external_adoption=False,production=False)
def inputs():
    return [load(x+'.json')for x in ('twin162','text162','projection115','projection162','before162')]
if __name__=='__main__':print(json.dumps(verify(*inputs()),indent=2,sort_keys=True))
