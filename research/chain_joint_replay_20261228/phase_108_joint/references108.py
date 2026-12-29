"""Read only the frozen step 99 markers and step 106 exported material and calibration records."""
from pathlib import Path
import argparse
import hashlib
import json
import runpy

HERE=Path(__file__).resolve().parent
PIN99={
    'verified99.json':'9a48f2c82dfb1ad584ff69211f905be6731acc312393499b4c653caf9ea73cba',
    'references99.json':'a11e759f41fe727d0054df903890aaf4598e319e8dceaebbbec2f606a02272ab',
    'build_material99.json':'82d0768b229e6ff5f3009711e34a606ba30cb58a3e4bc558939dcbd03131938b',
    'projection99.json':'72144a469c213c3e61defd5ac160ea4500306cedda0b097b08780b58db588d6a',
}
PIN106={'verified106.json':'20f0e586cc58ce497a35995bc02bbea459c0d086bbb1cd1c6aa46aa86eebf9fc'}
PROJECT='beed22ee00129acbc51c8437219493c1f7801cc6feed9d4bcf002f8b606d0ec0'


def need(condition,label):
    if not condition:
        raise ValueError(label)


def sha(d):
    return hashlib.sha256(d).hexdigest()


def projection(old,export):
    need(sha((HERE/'project108.py').read_bytes())==PROJECT,'original verifier')
    files=runpy.run_path(str(HERE/'project108.py'))['SCRIPTS']
    ex={n:h for n,h in files.items() if not n.endswith(('87.json','87.py'))}
    ex.update(PIN106)
    docs={}
    for root,roster in ((old,PIN99),(export,ex)):
        for name,hashval in roster.items():
            raw=(root/name).read_bytes()
            need(sha(raw)==hashval,'source identity')
            if name.endswith('.json'):
                docs[name]=json.loads(raw)
    before=docs['verified99.json']
    source=docs['verified106.json']
    bound=docs['binding.json']
    baseline=docs['baseline.json']
    raw=(export/'manifest.json').read_bytes()
    doc=json.loads(raw)
    entry=doc['cases'][0]
    record=dict(chain_source=doc['chain_source'],schema='hepta-pon-local-reference-v1',manifest_sha256=sha(raw),
        configuration_sha256=doc['configuration_sha256'],packet_sha256=entry['packet_sha256'],role='task',
        target_block=entry['target_block'],packet_bytes=baseline['changed']['task/packet.bin']['actual']['bytes'])
    serialized=json.dumps(record,sort_keys=True,separators=(',',':')).encode()
    need(entry['name']=='task' and bound['reference']==record and len(serialized)==474 and
         sha(serialized)==bound['reference_sha256']==source['private_test_candidate']['reference_sha256'],'reference')
    need(bound['before']==before['hepta_tree'] and bound['hepta']==before['hepta'] and
         before['receiver']==source['source']==doc['chain_source'] and
         before['fixture_export']==source['previous_fixture']!=source['source'],'ancestry')
    calibrated=docs['calibrated106.json']
    need(calibrated['fixture_source']==calibrated['source']==source['source'] and
         calibrated['cli_sha256']==before['cli_sha256'],'controlled CLI')
    expected={}
    for item in before['receipts']:
        name=item['case']
        kind='revoked' if name=='native99revoke' else 'fifth'
        oldrec=docs['projection99.json']['cases'][name]
        need(oldrec['phases']==docs['references99.json']['earlier'][kind]['phases'],'prior criteria')
        need(item['verified_report_sha256']==oldrec['receiver']['report_sha256'],'prior report')
        expected[kind]=dict(selector=item['selector'],report_sha256=item['verified_report_sha256'],
                            caller_sha256=item['caller_sha256'],phases=oldrec['phases'])
    run=export/'runs/cli_only_106'
    commands={}
    for entry in (run/'process').glob('*.json'):
        local=entry.read_bytes()
        item=json.loads(local)
        sub='prime' if entry.stem=='bootstrap' or entry.stem.startswith('init-') else 'normal'
        out=(run/sub/entry.name).read_bytes()
        need(item['fixture_source']==item['receiver_source']==source['source'] and item['production'] is False
             and item['exit']==0 and sha(out)==item['output_sha256'] and len(out)==item['output_bytes'],'calibration')
        if entry.stem!='bootstrap':
            need(out==(export/'baseline'/entry.name).read_bytes(),'independent calibration')
        commands[entry.stem]=dict(action=item['command'], entry_sha256=sha(local), bytes=len(out),
                                  output_sha256=sha(out), exit=item['exit'])
    need(len(commands)==14 and sum(r['action']=='submit' for r in commands.values())==2,'calibrated count')
    after=[]
    for what,depth in [('prefix',1),('task',0)]:
        case=commands['after-'+what]
        after.append(dict(name=what,bytes=case['bytes'],sha256=case['output_sha256'],active_depth=depth))
    post=(json.dumps(after,sort_keys=True,indent=2)+'\n').encode()
    material=docs['build_material99.json']
    changed={name:diff['actual'] for name,diff in baseline['changed'].items()}
    previous={name:diff['prior'] for name,diff in baseline['changed'].items()}
    need(all(changed[k]!=previous[k] and changed[k]['bytes']==previous[k]['bytes'] for k in changed),'new bytes')
    return dict(previous=PIN99,data_sources=ex,binding=bound,earlier=expected,calibration=calibrated,
                original_cli=material['cli'],original_fixture=material['fixture'],previous_binaries=material['binaries'],
                cargo_lock=material['cargo_lock'],bazel_lock=material['bazel_lock'],resolved=before['fleet'],
                pinned_test_inputs=material['pinned_test_inputs'],commands=commands,fixture_pins=changed,
                export_marker=docs['export.json']['export']['stdout'],after=dict(bytes=len(post),sha256=sha(post)),
                helper=docs['built.json']['helper'],prior_helper=material['helper'])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('export',type=Path)
    args=p.parse_args()
    print(json.dumps(projection(args.old,args.export),sort_keys=True,indent=2))
