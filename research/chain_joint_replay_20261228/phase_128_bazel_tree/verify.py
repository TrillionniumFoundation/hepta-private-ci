"""Reconcile the redacted projections. No checkouts or network required."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
SHA=lambda raw:hashlib.sha256(raw).hexdigest()
CHAIN='047e78c0d887b9f75fff2e8b3a58612d7edad3b0'
TREE='334b2648b39900ad350e2b0770d02f339139a8e8'
PINS={'projection.json':'c411d3c003c1dd53b9113b4546be869add2690fb7a58858d854154ebac322e3e',
      'source.json':'593db87177a280b0145f58ccdcf62b484b04079724bf25a6ae84e2b37a23b611',
      'collection.json':'8395f297d46f8a6b0cdb241dcdeb7c44c2fb585231da259b0b6eb986a8ee610d'}


def require(ok,label):
    if not ok:
        raise ValueError(label)


def read():
    records=[]
    for path,pin in PINS.items():
        b=(HERE/path).read_bytes()
        require(SHA(b)==pin,path)
        records.append(json.loads(b))
    return records


def check(d,s,h):
    require(d['tree']==s['tree']==TREE and d['index_sha256']==s['index_sha256'] and
            d['entries']==s['entries']==22106 and d['exceptions']==0,'staged tree')
    require(all(x['state']=='succeeded' and x['exit']==0 and x['stderr_bytes']==0 for x in h.values()),'collection')
    notes=(f"source {TREE} 2682684\nartifacts 4 9\nactual {s['entries']} 0 {d['finished']}\n"
           f"pack 225792 {d['receipt_sha256']} 38704 {d['transfer_sha256']}\n").encode()
    require(SHA(notes)==h['collection']['stdout_sha256'] and len(notes)==h['collection']['stdout_bytes']
            and d['seal_script_sha256']==h['collection']['script_sha256'],'collection binding')
    require(h['source']['stdout_sha256']==PINS['source.json'] and
            h['source']['script_sha256']==SHA((HERE/'check_source.py').read_bytes()),'metadata binding')
    require(s['bazelversion_requested']=='9.2.0' and s['lock_format']==28 and
            s['module_lock_exact_rev_occurrences']==6 and len(d['lock_files'])==7 and
            all(s['sha256'][k]==v for k,v in d['lock_files'].items()),'locked files')
    labels=['trnm-crypto-primitives','trnm-protocol','trnm-release-bundle']
    require(sorted(s['packages'])==labels,'three crates')
    for name,where in zip(labels,[None,24,25]):
        rec=s['packages'][name]
        key=f'git+https://github.com/TrillionniumFoundation/Trillionnium-Chain.git?rev={CHAIN}#{CHAIN}_{name}'
        require(rec['version']=='0.1.0' and rec['rev']==rec['fragment']==CHAIN and
                rec['direct_manifest_line']==where and rec['bazel_fact_key_sha256']==SHA(key.encode()),'Git fact')
    for item,actions,hits in [(d['build'],4449,9686),(d['test'],58,2121)]:
        require(item['actions']==item['processes'][0]==actions and item['processes'][1]==hits and
                item['log_success_marker'] is True and item['original_outer_exit'] is None,'Bazel outcome')
    require(d['prefix_bytes']==2302 and d['test']['file']['bytes']==4589 and
            d['prefix_sha256']!=d['test']['file']['sha256'],'separate log states')
    libs=d['libraries']
    require(len(libs)==4 and sorted(k.split('/')[2] for k in libs)==
            ['hepta-agentd','hepta-fleet','hepta-infer-worker-host','hepta-neuron'] and
            all(x['bytes']>0 and x['metadata']==1 and x['objects']==16 for x in libs.values()),'library outputs')
    passed={k for k,v in d['targets'].items() if v=='PASSED'}
    skipped={k for k,v in d['targets'].items() if v=='SKIPPED'}
    require(len(d['targets'])==14 and len(passed)==9 and len(skipped)==5 and set(d['tests'])==passed and
            skipped=={k+'-windows-cross' for k in passed if k.endswith('-test')} and
            s['cross']=='WINDOWS_GNULLVM_ONLY' and s['default_incompatible'] is True,'platform')
    totals={'hepta-fleet':0,'hepta-neuron':0}
    zero=[]
    for label,r in d['tests'].items():
        require(r['status']=='run' and r['xml_counts']==[1,0,0] and r['xml_stdout_match'] is True,'JUnit')
        require(r['unique_ok']==r['passed']==r['headings'][0] and
                all(r[k]==0 for k in ['failed','ignored','measured','filtered']),'libtest')
        require(all(r[k]['sha256']==r[k]['scrubbed'] for k in ['xml','log']),'inner logs')
        totals[label.split('/')[0]]+=r['passed']
        if not r['passed']:
            zero.append(label)
    require(len(zero)==2 and list(totals.values())==[54,322],'native totals')
    return dict(tree=TREE,head_observed=d['head'],locked_chain=CHAIN,index_entries=s['entries'],
        manifest_direct_dependencies=labels[1:],lock_sources=labels,lock_format=s['lock_format'],
        bazel_version_requested=s['bazelversion_requested'],executed_bazel_version=None,
        build_actions=d['build']['actions'],build_cache_hits=d['build']['processes'][1],
        test_actions=d['test']['actions'],test_cache_hits=d['test']['processes'][1],
        libraries=len(libs),library_bytes=sum(x['bytes'] for x in libs.values()),
        bazel_test_targets=len(d['targets']),target_pass=len(passed),windows_cross_skipped=len(skipped),
        xml_run=len(d['tests']),nonempty_native_targets=len(passed)-len(zero),empty_targets=sorted(zero),
        native_pass_by_package=totals,native_pass=sum(totals.values()),native_failed=0,
        native_ignored=0,native_measured=0,native_filtered=0,
        native_count_on_skipped_platform=None,original_build_exit=None,original_test_exit=None,
        collection_exit=h['collection']['exit'],metadata_check_exit=h['source']['exit'],
        commit_of_staged_tree=None,production_activation=False)


if __name__=='__main__':
    print(json.dumps(check(*read()),indent=2,sort_keys=True))
