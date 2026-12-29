"""Offline check of summary counts, registered file IDs and the two process variants."""
from run import ROOT, H, TESTS, REOPEN, BASE, WORKER, require
import sys
import hashlib
import json
import source
sys.path.insert(0,str(H/'causal_timed_20261229'))
from build import patch,code


def main():
    rec=json.loads((ROOT/'TESTS.json').read_bytes())
    require((rec['host_commit'],rec['tree'],rec['regular_files'],rec['manifest_sha256'])==
            (source.HOST,source.TREE,source.COUNT,source.REGULAR),'source identity')
    record=rec['records']
    require(patch==(H/'causal_timed_20261229/sample.patch').read_text(),'sample patch')
    expected=json.loads((REOPEN/'LOCAL.json').read_bytes())['temporary_three_module_tree']
    sha=lambda a:hashlib.sha256(a).hexdigest()
    one={key:sha((BASE/key).read_bytes()) for key in ['readouts.json','causal_registered.rs']}
    one['lib.rs']=expected['lib.rs']
    two=dict(one,**{'causal_registered.rs':expected['causal_registered.rs'],
                    'causal_worker.rs':sha((WORKER/'causal_worker.rs').read_bytes())})
    timed=dict(expected,**{'causal_reopen.rs':sha(code.encode())})
    require(sha((REOPEN/'causal_reopen.rs').read_bytes())==expected['causal_reopen.rs'],'process source')
    for key,k,files in [('layer1',1,one),('layer2',2,two),('layer3',3,expected),('timed',3,timed)]:
        need=['test '+s+' ... ok' for s in TESTS[:k]]
        if key=='timed':need[-1]=need[-1].replace('process_reopen','timed_response')
        for name,group,count,filt in [(key,need[-1:],1,346+k),(key+'_suite',need,347+k,0)]:
            row=record[name]
            require(set(group)==set(row['tests']) and len(group)==len(row['tests']),'test identities')
            require(row['result'].startswith(f'test result: ok. {count} passed; 0 failed; 0 ignored; 0 measured; {filt} filtered out;'),'counts')
            if count>1:require(row['files']==files,'file mismatch')
    raw=json.loads((H/'causal_runtime_20261229/RESULT.json').read_bytes())
    require(record['head_projection']['result'].endswith(raw['rust_probe_expected_stdout_sha256']),'probe')
    print(json.dumps(dict(suites=[348,349,350,350],overlapping=True,ran_rust=False,projection=True)))


if __name__=='__main__': main()
