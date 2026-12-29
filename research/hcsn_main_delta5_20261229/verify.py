"""Verify public frozen files and replay a separate archived role panel. Offline."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from collections import Counter
import guard
import roles

HEAD='26b5b860643ba82f8ce475b364257d4a92e355b2'
BEFORE='b46b15eb8009597e4dda0f06fd6603537869bed5'
FOLDER='research/ndu_portfolio_audit_20261228/'
INDEX=FOLDER+'ARTIFACTS_SHA256.json'
ANCHOR='acc84ae9b36388ffa542fff2ded63edcfd0afba3647f8995e277bd88e4f59243'
PINS={
    'selection.tsv':'e4f103b150462cb0e9e3ccbb6913f707d22e7cde5e6b91d81a82546fb52eea98',
    'objects.jsonl':'f8d0e625df6525a0aaf77695ee4f6d4e17d969a7318d93b6817cdf14135b5e27',
    'research/hcsn_role_contract_20261228/inputs.jsonl':'6aa2ff1ecc1a3597e00b590ba6b7a9e2a58d14ca9c9ef3a0ec2f19a903a56918',
    'research/hcsn_role_contract_20261228/logits.jsonl':'5af93551852d1e862d148b86fa30220f03fcc268a8c0c384c39990e29b96b268',
    'research/hcsn_role_contract_20261228/rust.jsonl':'12effc18ca95b087d09285e85fb015ab408c8b6ba90658b67798d4eca550d177',
    'research/hcsn_rust_consume_20261228/forward.jsonl':'77cda91e0c0d427af715c8cde06e0abbf47c1fe48b2d4319d8ee59d5cd3d545e',
    'tools/hcsn/role_contract_20261228/role.rs':'1ab9e8de7e787d899bd642177c410e49c345dd33796e3311a3505e7b843b327a',
}
HERE=Path(__file__).resolve().parent


def identify(raw):
    oid=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob_sha1=oid)


class Files:
    def __init__(self, roots):
        self.roots = [root.resolve() for root in roots]
        self.cache = {}

    def verify(self,path,pin):
        p=PurePosixPath(path)
        assert not p.is_absolute() and '..' not in p.parts and '\\' not in path
        assert set(pin)<=set(('bytes','sha256','git_blob_sha1')) and ('sha256' in pin or 'git_blob_sha1' in pin)
        if path not in self.cache:
            for root in self.roots:
                name=root/p
                if not name.is_file():
                    continue
                assert name.resolve()==name and name.stat().st_size<=2**20
                raw=name.read_bytes()
                identity=identify(raw)
                if all(identity[k]==v for k,v in pin.items()):
                    self.cache[path]=(identity,raw)
                    break
        assert path in self.cache, path
        identity,raw=self.cache[path]
        assert all(identity[k]==v for k,v in pin.items()),path
        return raw

    def load(self,path):
        return json.loads(self.cache[path][1])


def prior(folder):
    result={}
    for k in ('selection.tsv','objects.jsonl'):
        data=(folder/k).read_bytes()
        assert identify(data)['sha256']==PINS[k]
        result[k]=data
    objects={v['oid']:v for v in map(json.loads,result['objects.jsonl'].splitlines())}
    paths={p:o for row in result['selection.tsv'].decode().splitlines() for p,o,n in [row.split('\t')]}
    assert len(paths)==2254 and len(objects)==1968
    return paths,objects


def receipts(source):
    index=json.loads(source.verify(INDEX,{'sha256':ANCHOR}))
    assert index['scientific_publication_head']==BEFORE
    sections=['audit_artifacts','canonical_experiment_manifests','c1_rust_sources']
    for k,count in zip(sections,[49,7,9]):
        assert len(index[k])==count
        for name,digest in index[k].items():
            source.verify(name,digest)
    assert len(source.cache)==66
    # The 45-path review delta is a subset of the audit scope.
    already=['GENERAL_NDU_PROOF_REVIEW_ZH.md','GENERAL_NDU_PUBLIC_EXECUTION_RECEIPT.json',
             'GENERAL_NDU_SENSITIVITY_ZH.md','INVENTORY.json','JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json',
             'RUNTIME_COUNTERS_ADDENDUM.json','R3_HCSN_PUBLIC_EXECUTION_RECEIPT.json']
    delta=set(index['audit_artifacts'])-{FOLDER+n for n in already}
    delta.add(INDEX)
    delta.update(k for k in index[sections[1]] if PurePosixPath(k).parent.name in
                 {'robust_joint_20261228','initial_state_hcsn_20261228'})
    assert len(delta)==45
    read=lambda n:source.load(FOLDER+n+'.json')
    receipt=read('C1_GATE_RECEIPT')
    pub=read('C1_PUBLICATION_RECEIPT')
    assert pub['source_gate_receipt_sha256']==source.cache[FOLDER+'C1_GATE_RECEIPT.json'][0]['sha256']
    sealed={k:v for g in pub['groups'] for k,v in g['source_sha256'].items()}
    assert set(sealed)==set(index['c1_rust_sources'])
    changed=[]
    for f in receipt['files']:
        name=f['path']
        assert sealed[name]==f['final_sha256']
        source.verify(name,dict(bytes=f['final_bytes'],sha256=sealed[name],git_blob_sha1=f['final_git_blob']))
        if sealed[name]!=f['tested_candidate_sha256']:
            changed.append(name)
    account=receipt['test_accounting']
    first=account['full_scoped_run']
    second=account['targeted_rerun_after_fixture_build']
    assert first['passed']+first['failed_missing_codex_fixture']==first['run']
    assert first['failed_missing_codex_fixture']==second['passed']==second['run']
    assert first['passed']+second['passed']==account['unique_unskipped_tests_with_passing_result_after_prerequisite']
    c1=dict(exit_codes={k:v['result']['exit_code'] for k,v in receipt['gates'].items()},
            first=first, targeted=second, rerun_final=account['tests_rerun_after_fix_and_fmt'],
            changed_since_tested=changed, final_published_match=len(sealed))
    families={}
    listed={}
    for name in index['canonical_experiment_manifests']:
        exp=source.load(name)
        folder=PurePosixPath(name).parent
        families[folder.name]=len(exp['files'])
        for rel,pin in exp['files'].items():
            path=str(folder/rel)
            source.verify(path,pin)
            listed[path]=pin
        if folder.name=='joint_clock_hcsn_20261228':
            for k in ['dependencies','related_files']:
                for path,pin in exp[k].items():
                    source.verify(path,pin)
    verification=read('CANONICAL_MANIFEST_VERIFICATION')
    total=Counter()
    for exp in verification['experiments']:
        source.verify(exp['manifest_path'],exp['manifest_identity'])
        assert exp['all_checks_match']
        for check in exp['checks']:
            assert check['status']=='match' and check['storage_root']=='repository'
            source.verify(check['path'],check['actual'])
            source.verify(check['path'],check['expected'])
            total[check['category']]+=1
    for check in verification['known_hash_only_reference_checks']:
        if check['storage_root']=='repository':
            source.verify(check['path'],check['actual'])
            source.verify(check['path'],check['expected'])
            total['public_hash_reference']+=1
        else:
            total['non_repository_reference_skipped']+=1
    for check in verification['e2_source_provenance_checks']:
        source.verify(check['path'],check['actual'])
        source.verify(check['path'],{'sha256':check['expected_sha256']})
        total['provenance']+=1
    for check in verification['e2_raw_archive_member_checks']:
        source.verify(check['canonical_path'],check['actual'])
        source.verify(check['canonical_path'],check['expected_from_archive'])
        total['canonical_side_of_saved_archive_comparison']+=1
    assert sum(total.values())==verification['summary']['total_identity_assertions']==143
    docs=read('DOCUMENT_REFERENCE_VERIFICATION')['documents']
    for row in docs:
        source.verify(row['path'],{'sha256':row['sha256']})
    for row in read('FINAL_DOCUMENT_REVIEW')['documents']:
        source.verify(row['path'],{'sha256':row['sha256']})
    detail=read('CONCURRENT_HCSN_DELTA')
    for n in detail['new_files']:
        content=source.verify(n['path'],{k:n[k] for k in ['bytes','sha256','git_blob_sha1']})
        assert len(content.splitlines())==n['lines']
    for n in detail['context_reads']:
        source.verify(n['path'],{'git_blob_sha1':n['git_blob_sha1']})
    allocations=[name for name in index[sections[0]] if name.endswith('PUBLIC_EXECUTION_RECEIPT.json')]
    steps=[]
    for name in allocations:
        r=source.load(name)
        assert not r['missing_expected_artifacts']
        for item in r.get('qualification_steps',[]):
            assert item['exit_code']==0 and not item['timed_out']
            steps.append(item['name'])
    trend=read('PUBLISHED_RESEARCH_COMMITS')['commits']
    assert len({v['sha'] for v in trend})==len(trend)==22
    counts=dict(delta_paths=len(delta), audit_files=49, canonical_manifests=7, rust_files=9,
                listed_by_experiment=families, listed_direct_files=len(listed), earlier_verification=dict(total),
                documented_receipts=len(allocations), steps_with_nested_entries=steps,
                reviewed_document_digests=len(docs), published_commit_ids=len(trend),
                second_order_files=len(detail['new_files']), second_order_dependencies=len(detail['context_reads']),
                checked_files=len(source.cache))
    return counts,c1,delta


def reconstruct(roots,record_repo,old):
    src=Files(roots)
    findings,c1,delta=receipts(src)
    paths,objs=prior(old)
    links=[]
    prior_count=Counter()
    for name,(idn,_) in sorted(src.cache.items()):
        oid=idn['git_blob_sha1']
        if oid in objs:
            assert objs[oid]['sha256']==idn['sha256']
        prior_match=('same' if paths.get(name)==oid else 'changed' if name in paths
                     else 'other_path' if oid in objs else 'new_to_selection')
        prior_count[prior_match]+=1
        links.append('\t'.join([name,oid,str(idn['bytes']),idn['sha256'],prior_match,'delta' if name in delta else 'context']))
    findings['old_selected_objects']=dict(prior_count)
    findings['checked_distinct_objects']=len({v[0]['git_blob_sha1'] for v in src.cache.values()})
    findings['delta_bytes']=sum(src.cache[name][0]['bytes'] for name in delta)
    findings['delta_distinct_objects']=len({src.cache[name][0]['git_blob_sha1'] for name in delta})
    findings['distinct_unmatched']=len({v[0]['git_blob_sha1'] for v in src.cache.values()}-objs.keys())
    role_files=Files([record_repo])
    def bound(name):
        return role_files.verify(name,{'sha256':PINS[name]})
    bound('tools/hcsn/role_contract_20261228/role.rs')
    table=guard.weights()
    qualified=guard.qualification(table)
    results=roles.reconstruct(bound,table)
    audit=dict(head=HEAD, base=BEFORE, root_manifest_sha256=ANCHOR, files=findings,
               c1=c1, role_evidence_sha256=PINS, roles=results, threshold_qualification=qualified,
               four_way_stress=guard.four_way_counterexample())
    def compact(v):
        return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    return {'catalog.tsv':('\n'.join(links)+'\n').encode(),'evidence.json':compact(audit),
            'thresholds.json':compact(table)}


def main():
    if not __debug__:
        raise RuntimeError('requires assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',action='append',required=True,type=Path)
    parser.add_argument('--record-repo',type=Path,required=True)
    parser.add_argument('--old',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    config=parser.parse_args()
    files=reconstruct(config.root,config.record_repo,config.old)
    if config.output:
        config.output.mkdir(exist_ok=True,parents=True)
        for name,data in files.items():
            (config.output/name).write_bytes(data)
    else:
        for name,data in files.items():
            assert (HERE/name).read_bytes()==data,name
        print('OK',HEAD,'and offline role controls')


if __name__=='__main__':
    main()
