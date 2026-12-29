"""Read a fixed public specification and existing summaries. No project code execution."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

D=Path(__file__).resolve().parent.parent
CORE='660e56ddb933c9a30740599d86ea932d07dc6f5e'
TREE='2cf04cbc100c84c59eb8c834532816dcbf116673'
ARCHIVES={17919531726:'f5e8e07659fe23f331be6f2637eaa32bc2a0ff3b203a0ea3615701f54d3f1921',
          17922745514:'cd9773d963952b88fc9298e0f3b45a6df15049da0df40b29d64452fb9b4b87de'}
sha=lambda b: hashlib.sha256(b).hexdigest()
def check(ok):
    if not ok:
        raise ValueError('unexpected frozen input')
def source(rel,pin):
    b=(D/rel).read_bytes()
    check(sha(b)==pin)
    return b
def public(rel,oid):
    data=(D/rel).read_bytes()
    check(hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==oid)
    return data.decode('utf8')
def spec():
    doc=public('src441/docs/development/specs/pon/CELL_COMPLETE_VERSION_V1.md',
               '57dd17738107d501fa19e35597110a33bd632e31')
    plan=public('src443/docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md',
                'a80c2c3157f6c55e7e9583d4f71ae7b5abe72432')
    ledger=json.loads(public('src441/config/pon/ledger-v1.json','f7d8dba05cd0267b716834d76774a7ce94a1276b'))
    check(all(x in ledger['hash'] for x in ('SHA256','TRNM-PON1','LE16','LE32')))
    section=doc.split('## Publisher signature')[1].split('Verification requires')[0]
    widths=[int(v) for v in re.findall(r'(?m)^\|[^\n]+?\| (\d+) \|$',section)]
    header=int(re.search(r'(\d+)-byte statement',section)[1])
    sig=int(re.search(r'([0-9,]+)-byte signature',section)[1].replace(',',''))
    tag=re.search(r'version (\d+), algorithm `(0x[0-9a-f]+)`',section)
    check(sum(widths)==header and all(x in section for x in ('ML-DSA-65','CPR2','separate profile')))
    check('TCV2/CPV4' in plan and 'payload and chunk SHA-512' in plan and
          'Legacy SHA-256 CAS IDs remain locators' in plan)
    check('ML-DSA-87 2/3 AND SLH-DSA-SHA2-256s 2/3' in plan)
    check('M15 root identity/checkpoint remain SHA-256' in plan)
    return dict(publisher=dict(magic='CPV3',version=int(tag[1]),algorithm_tag=tag[2],
                               algorithm='ML-DSA-65',field_bytes=widths,statement_bytes=header,signature_bytes=sig),
                ledger_schema=ledger['schema'],scope=ledger['network_scope'],legacy='CPR2',
                separate_content='TCV2/CPV4',reference_lines={'cell':[32,72],'plan':[10002,12243,12548,12587]})

def modules(z):
    out=[]
    for group in ('root-native-v3','root-continuation-v4','root-witness-v5'):
        raw=z.read(group+'/summary.json')
        result=json.loads(raw)
        check(result['source']==CORE)
        counts=[]
        for c in result['commands']:
            args=c['argv']
            check(c['source']==CORE and args[:3]==['cargo','test','--locked'])
            f=z.read(group+'/'+c['log'])
            check(c['sha256']==sha(f) and len(f)==c['bytes'])
            obs=c['observation']
            names=obs['tests']
            check(len(names)==obs['passed'] and len(set(names))==len(names))
            check(c['exit_code']==0 and not c['error'])
            # Only identities of the already recorded test labels are retained.
            counts.append(dict(name=c['name'],package=args[args.index('-p')+1],
                target=args[args.index('--test')+1] if '--test' in args else 'lib',
                feature=args[args.index('--features')+1] if '--features' in args else None,
                release='--release' in args,exit=c['exit_code'],log_sha256=sha(f),
                passed=obs['passed'],filtered=obs['filtered_out'],
                label_sha256=[sha(n.encode()) for n in names]))
        flags={k:result[k] for k in ('status','component_execution_passed','production_activation',
               'migration_authorized','native_m15_production_integration_complete') if k in result}
        out.append(dict(name=group,sha256=sha(raw),commands=counts,**flags))
    return out

def main():
    interoperability=json.loads(source('p2_interop/summary.json',
        '7951fd55f08a9cb0357be412e10cd9cbc9d51ee5f2823decf2366b448d167a7e'))
    check(interoperability['revision']==CORE and interoperability['status']=='PASS')
    prior={k:interoperability[k] for k in ('original_rust_tests','ed25519_rfc8032','tuf_tap21',
        'tuf_fixed_signature_openssl','wycheproof_valid_65','chain_empty_context_65',
        'nist_positive_openssl','nist_positive_rustcrypto','production_qualification')}
    flags=json.loads(source('local382/config/consensus-mainline.json',
        'a3a703bd9fc1244f0c0190fee52b9cfae68c2a2c0008bbdf704bf0c0b03416f3'))
    enabled={k:flags[k] for k in ('production_candidate','production_consensus_activation',
                                  'public_testnet_ready','release_ready')}
    baseline=json.loads(source('p3_baseline/observations.json',
        '7f878e146e0a1f874d350d42bb1a38b9dee9043f0b991d0f14b579170876b9ea'))
    check(baseline['commit']==CORE and baseline['tree']==TREE)
    builds=[]
    for aid,pin in ARCHIVES.items():
        path=D/f'p6/work/confirm/{aid}.zip'
        check(sha(path.read_bytes())==pin)
        with zipfile.ZipFile(path) as z:
            origin=json.loads(z.read('source.json'))
            check(origin['tested_commit']==CORE and origin['tested_tree']==TREE and origin['tracked_worktree_verified'])
            build=json.loads(z.read('from-zero-native/build/process.json'))
            cmd=build['command']
            binary=z.read('from-zero-native/public_v3_from_zero')
            check(baseline['native'][str(aid)]['native_binary_sha256']==sha(binary))
            check(cmd[:4]==['cargo','test','--locked','--release'])
            builds.append(dict(artifact=aid,zip_sha256=pin,package=cmd[cmd.index('-p')+1],
                test=cmd[cmd.index('--test')+1],compiled_only='--no-run' in cmd,release='--release' in cmd,
                exit=build['exit_code'],binary_sha256=sha(binary),binary_bytes=len(binary)))
            if aid==17922745514:
                groups=modules(z)
    print(json.dumps(dict(commit=CORE,tree=TREE,spec=spec(),flags=enabled,prior_positive=prior,
                          ci_modules=groups,builds=builds),sort_keys=True,indent=2))
if __name__=='__main__':
    main()
