"""Recompute the two local Chain calibrations and the private test-only change. Python 3.11+."""
from pathlib import Path
import argparse
import contextlib
import hashlib
import io
import json
import re
import runpy
import sys

ROOT=Path(__file__).resolve().parent
CRITICAL={
    'export.json':'d34bacf0877fe7e71ada2941e6cd953752201c0510343181254dd1e725c7a87d',
    'baseline.json':'c9a43ea0ad040f10b15c3c753b03c8468c490a02592583076393fa80d231e883',
    'binding.json':'988898b70c8ab7e67987db7789747387a58de941f01ba5e0e6a632addfb6f2ba',
    'adapted.json':'38e51e49153a5919cf513b156d28df08a44083ae34b88c1b87eec1ddc9d704a0',
    'inspected.json':'62197712c515980d61c6e8a4127e8acf230d6298171d85fb3dfef554a01c1a70',
    'launch106.json':'977bfff98d10d4f85c369bed9b19fb3116d59366fd9025890563740749d2a4c0',
    'bind106.py':'15d335247e369dd76ed05bd896683538dc85ac709243f98b69485bbcd7296e76',
    'inspect106.py':'5cf991f235260770ba89ca1e888bf48db66c55fa667a4eeb680e83f20e981552',
}
OLD='660e56ddb933c9a30740599d86ea932d07dc6f5e'
SOURCE='878b8f9bbdd03b642ff9745283126232fa83210e'
TREE='e8c27b7b1dc739044b3caece4ee346994e826513'
CLI='fe3c5633cab000cc0cda4d37d4d28621edd8b27b1aa70e297d3faa65aa759fa9'
LIMIT=54*2**30


def check(v,label):
    if not v:
        raise ValueError(label)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def compact(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw),sha256=digest(raw))


def unique(items):
    pairs=dict(items)
    check(len(pairs)==len(items),'duplicate field')
    return pairs


def read(rel,record=None):
    path=ROOT/rel
    check(path.is_file() and path.resolve()==path,'ordinary local file')
    b=path.read_bytes()
    if rel in CRITICAL:
        check(digest(b)==CRITICAL[rel],rel)
    if record is not None:
        check(pin(b)==record,rel)
    return b


def obj(rel,record=None):
    return json.loads(read(rel,record),object_pairs_hook=unique)


def runners(jobs,meta,bind):
    expected={'106export-a','106sparse','106resume-a','106cal-a','106pin-a','106adapt-a'}
    check(set(jobs)==expected,'actual six process summaries')
    for label,job in jobs.items():
        fail=label=='106export-a'
        s=job['status']
        check(s['state']==('failed' if fail else 'succeeded') and type(s['exit_code']) is int and
              s['exit_code']==int(fail),'actual exit')
        check(all(s[k] is True for k in ('output_complete','terminal_publication_confirmed','output_durable'))
              and all(s[k] is False for k in ('timed_out','automatic_retry','cancelled')),'session terminal')
        for stream in ('stdout','stderr'):
            lengths=s['log_bytes'][stream]
            check(lengths['stored']==lengths['seen'] and s['log_synced'][stream] is True and
                  s['log_errors'][stream] is None and s['log_truncated'][stream] is False,'complete capture')
        check(s['log_bytes']['stdout']['stored']==len(('\n'.join(job['output'])+'\n').encode()),'runner size')
        check(job['error']==('post-build disk floor' if fail else None),'recorded reason')
    interrupted=meta['interrupted']
    sparse=obj('sparse.json')
    check(sparse==interrupted['sparse'] and sparse['before']<LIMIT<=sparse['after'] and
          sparse['tree']==TREE and sparse['omitted']==36222 and interrupted['outer_exit']==1 and
          sparse['target_started'] is interrupted['target_started'] is False,'initial incomplete trial')
    resume='\n'.join(jobs['106resume-a']['output'])
    for k in ('export','build'):
        b=meta[k]
        check(b['before']>=LIMIT and b['after']>=LIMIT and b['exit']==0
              and b['stdout']['sha256'] in resume,'completed stage')
    check(CRITICAL['export.json'] in resume and CRITICAL['baseline.json'] in str(jobs['106cal-a']['output'])
          and bind['patch']['sha256'] in str(jobs['106pin-a']['output'])
          and bind['after'] in str(jobs['106pin-a']['output']),'marked results')


def manifest_checks(meta,m,decoded):
    check(m['chain_source']==SOURCE and m['schema']=='ordinary-pon-npq6-paired-material-v1' and
          m['application_profile']=='pon-native-pq-application-v6' and m['public_test_material'] is True and
          m['production_activation'] is m['target_admitted'] is False,'public test')
    materials=meta['materials']
    check(m['configuration_sha256']==materials['application.json']['sha256'] and
          materials['application.json']['bytes']==28629,'public configuration')
    names=['task','evaluator','owner-mismatch','provider-loader']
    check([v['name'] for v in m['cases']]==names and len(decoded['checks'])==4,'declared cases')
    check(set(materials)=={'manifest.json','application.json'}|{n+'/'+leaf for n in names
             for leaf in ['receiver/native.sqlite','packet.bin']},'all material records')
    for i,name in enumerate(names):
        row=m['cases'][i]
        length=53323 if i==1 else 57412
        check(row['expected_success'] is (i!=2),'case label')
        check(materials[name+'/packet.bin']==dict(bytes=length,sha256=row['packet_sha256']) and
              decoded['checks'][i]==dict(name=name,bytes=length,height=16 if i==1 else 2,
                       exact=True,id=row['target_block'],sha256=row['packet_sha256']),'native codec')
    check(m['cases'][0]['target_block']==m['cases'][2]['target_block']==m['cases'][3]['target_block']!=
          m['cases'][1]['target_block'] and
          m['cases'][0]['packet_sha256']==m['cases'][2]['packet_sha256']==m['cases'][3]['packet_sha256']!=
          m['cases'][1]['packet_sha256'],'two distinct target packet identities')
    check(decoded['source']==SOURCE and decoded['source_height']==1 and decoded['prefix_exact'] is True
          and decoded['production'] is False and decoded['admissions_by_helper']==decoded['receiver_height']==0
          and decoded['fresh_tip']==m['genesis'] and decoded['prefix_bytes']==53571 and
          decoded['manifest_sha256']==materials['manifest.json']['sha256'] and
          decoded['task_block']==m['cases'][0]['target_block'] and
          decoded['task_sha256']==m['cases'][0]['packet_sha256'],'prefix extraction')


def invocation(row,label,blob,m,codec):
    did=label in ('init-1','task-1')
    prefix=label in ('init-0','init-1','init-2','after-prefix')
    subject='prefix' if prefix else 'task'
    block=codec[subject+'_block']
    expected=codec[subject+'_sha256']
    check(row==dict(action='submit' if did else 'packet-status',input=expected,exit=0,name=label,
                    cli=CLI,output=pin(blob)),'command identity')
    data=json.loads(blob,object_pairs_hook=unique)
    ctx={k:m[k] for k in ('network','parameters','genesis','configuration_sha256','network_policy')}
    ctx.update(schema='native-pq-application-local-observation-v1',profile=m['application_profile'],
               owner_profile='network_v2',block=block,packet_sha256=expected)
    check(compact(data)+b'\n'==blob and data['pq_application_context']==ctx and data['local_owner_only'] is True
          and data['clock_scope']=='local-wall' and data['production_activation'] is
          data['whole_node_rollback_protection'] is False,'same public context')
    height=0 if label=='init-0' else 1 if label.startswith('init-') or label=='task-0' else 2
    tip=(m['genesis'],codec['prefix_block'],codec['task_block'])[height]
    r=data['result']
    check(r['block']==block,'packet identity')
    if did:
        s=r['state']
        check(s['generation']==s['height']==height and s['tip']==tip==block and s['stored_blocks']==height+1
              and s['production_activation'] is False,'submission height')
        return
    present=label not in ('init-0','init-3','task-0')
    depth=None if not present else int(label=='after-prefix')
    check(r['active_tip']==tip and r['generation']==r['active_tip_height']==height and
          r['active_chain_member'] is r['stored_exact'] is present and r['active_depth']==depth
          and r['block_height']==((1 if prefix else 2) if present else None),'reopened state')
    check(r['accepted_task'] is None and r['local_target_only'] is True and all(r[n] is False for n in (
        'global_absence_authority','execution_authority','confirmation_authority','finality_authority',
        'production_activation')),'development scope')


def compare(c,m,codec):
    check(c['helper_exit']==0 and c['hepta_caller'] is c['activation'] is False,'separate calibration')
    keys=['init-'+str(i) for i in range(4)]+['task-'+str(i) for i in range(7)]+['after-prefix','after-task']
    total=0
    for label,row in zip(keys,c['calibration'],strict=True):
        blob=read('baseline/'+label+'.json')
        invocation(row,label,blob,m,codec)
        folder='prime/' if label.startswith('init-') else 'normal/'
        check(blob==read('runs/cli_only_106/'+folder+label+'.json'),'second receiver identical bytes')
        total+=len(blob)
    check(total==23659 and len({read('baseline/task-'+str(i)+'.json') for i in range(2,7)})==1 and
          read('baseline/after-task.json')==read('baseline/task-6.json'),'repeated opens')
    return total


def private_patch(binding):
    read('bind106.py')
    module=runpy.run_path(str(ROOT/'bind106.py'))
    plan=module['generate'](ROOT)
    check(all(binding[k]==v for k,v in plan.items()),'predeclared constants')
    patch=read('test-only.patch',binding['patch']).decode()
    chunks=patch.split('diff --git ')
    check(binding['applied'] is binding['production'] is False and binding['check_exit']==0 and
          binding['before']==module['TREE'] and binding['hepta']==module['PARENT'] and
          binding['after']=='c6f7d0ba7cbca8beab71411e826ddff500afba45' and len(chunks)==3,'candidate only')
    for part,row in zip(chunks[1:],binding['files'],strict=True):
        name=row['path']
        checks=binding['updates'][name]
        check(part.startswith('a/'+name+' b/'+name+'\nindex '+row['before']+'..'+row['after']+' 100644\n'),
              'patch scope')
        minus='\n'.join(l[1:] for l in part.splitlines() if l.startswith('-') and not l.startswith('---'))
        plus='\n'.join(l[1:] for l in part.splitlines() if l.startswith('+') and not l.startswith('+++'))
        for a,b in checks.items():
            check(len(a)==len(b) and len(a) in (40,64) and minus.count(a)==1 and plus.count(b)==1,
                  'length-preserving substitutions')
            minus=minus.replace(a,b)
        check(len(checks)==row['updates'] and minus==plus,'only selected constants')
    check([r['updates'] for r in binding['files']]==[5,6],'test-only change count')


def audit(original=None):
    m=obj('export.json')
    a=obj('adapted.json')
    b=obj('binding.json')
    base=obj('baseline.json')
    inspected=obj('inspected.json')
    runners(obj('launch106.json'),m,b)
    check(m['tree']==TREE and m['source']==SOURCE and m['packages']==162 and
          m['features']==['default','pq-native-openssl'] and m['old_cli']==CLI and
          m['lock']=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e' and
          m['original_unchanged'] is m['empty_before'] is True and m['production'] is False,'source and lock')
    for f,d in [('export106.py',m['runner']),('resume106.py',m['resume']),('prefix106.rs',base['helper_source']),
                ('calibrate106.py',base['program']),('adapt106.py',a['adapter']),*a['files'].items()]:
        read(f,d)
    for pf in [m['preflight_before'],m['preflight_after'],base['preflight'],base['after'],a['before'],a['after']]:
        check(pf['free']>=LIMIT and pf['result']=='PASS' and pf['exit']==0 and
              pf['receipt']==m['interrupted']['original_preflight'],'same preflight')
    check(inspected['locked']==162 and inspected['entries']==41911 and inspected['source_files']==8
          and inspected['preflights']==7 and inspected['private_tree']==b['after'] and
          [v['fresh'] for v in inspected['builds']]==[0,132] and all(v['cargo_build_finished']
          and v['artifacts']==132 for v in inspected['builds']),'full-session observations')
    cmd=runpy.run_path(str(ROOT/'export106.py'))
    check(m['build']['argv']==cmd['CARGO']+['--no-run','--message-format=json-render-diagnostics']
          and m['export']['argv']==cmd['CARGO']+cmd['ARGS'],'selected test')
    manifest=read('manifest.json',m['materials']['manifest.json'])
    doc=json.loads(manifest,object_pairs_hook=unique)
    check(read('manifest.sha256')==digest(manifest).encode() and compact(doc)==manifest,'manifest bytes')
    out=read('export.stdout',m['export']['stdout'])
    start=('\nrunning 1 test\ntest '+cmd['EX']+' ... ').encode()+manifest+b'\nok\n\n'
    check(out.startswith(start) and re.fullmatch(rb'test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 5 filtered out; finished in [0-9.]+s\n\n',out[len(start):]),'one exact native export')
    decoded=obj('baseline/prefix-result.json',base['helper_output'])
    manifest_checks(m,doc,decoded)
    check(base['changed']['prefix.bin']['actual']==dict(bytes=53571,sha256=decoded['prefix_sha256']),'actual prefix')
    total=compare(base,doc,decoded)
    check(a['exit']==0 and a['cli_outputs_equal']==13 and a['linked'] is a['production'] is False,'adapter')
    old=sys.argv
    try:
        sys.argv=['verify106.py',str(ROOT/'runs/cli_only_106')]
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            runpy.run_path(str(ROOT/'verify106.py'))['main']()
        check(stream.getvalue().encode()==read('calibrated106.json'),'standalone receiver verification')
    finally:
        sys.argv=old
    private_patch(b)
    if original is not None:
        read('inspect106.py')
        check(runpy.run_path(str(ROOT/'inspect106.py'))['inspect'](original.resolve())==inspected,
              'original evidence')
    return dict(schema='same-source-npq6-export-v1',source=SOURCE,tree=TREE,previous_fixture=OLD,
                first_outer_exit=1,first_test_started=False,recovery_exit=0,
                exporter=dict(test=cmd['EX'],passed=1,filtered=5,manifest_sha256=digest(manifest)),
                material=dict(decoded_files=4,distinct_packets=2,checks=decoded['checks'],
                    prefix_bytes=decoded['prefix_bytes'],prefix_sha256=decoded['prefix_sha256'],prefix_exact=True,
                    previous_byte_changes={k:{f:v[f] for f in ['different','compared','length_delta']} for k,v in base['changed'].items()},
                    changed_configuration_fields=inspected['changed_config_keys']),
                calibration=dict(cli_sha256=CLI,calibrations=2,helper_invocations=2,cli_invocations=26,
                    per_run_aggregate_bytes=total,pair_equal=13,prefix_submits_per_run=1,task_submits_per_run=1,
                    after_depths=[1,0],hepta_caller=False,accepted_task=None),
                private_test_candidate=dict(parent=b['hepta'],tree=b['after'],patch=b['patch'],fields=11,
                        files=2,reference_sha256=b['reference_sha256'],applied_here=False),
                external_adoption=False,production=False,finality=False,training=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original',type=Path,help='original work directory for full byte reread')
    print(json.dumps(audit(parser.parse_args().original),sort_keys=True,indent=2))
