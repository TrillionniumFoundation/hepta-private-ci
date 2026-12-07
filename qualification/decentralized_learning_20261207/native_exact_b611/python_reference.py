"""Run the frozen Python rational relation on the same explicit native files."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time

def main():
    assert len(sys.argv)==9
    module=Path(sys.argv[1]);assert hashlib.sha256(module.read_bytes()).hexdigest()=='5e90e4744b84da05c08d39737c53fc8f4c3b7e456019549785310f944b00c030'
    spec=importlib.util.spec_from_file_location('frozen_relation',module)
    relation=importlib.util.module_from_spec(spec);spec.loader.exec_module(relation)
    started=time.perf_counter_ns()
    source,parent,candidate,ps,cs=[json.loads(Path(name).read_bytes()) for name in sys.argv[2:7]]
    mode=sys.argv[7];prefix='candidate' if mode=='native_successor' else 'parent'
    native={**{'parent_'+s:ps['parent_'+s] for s in ['train','validation']},
            **{'candidate_'+s:cs[prefix+'_'+s] for s in ['train','validation']}}
    result=relation.check(source,parent,candidate,native,artifact_relation=mode)
    result['elapsed_nanos_before_result_write']=time.perf_counter_ns()-started
    with Path(sys.argv[8]).open('x') as stream:json.dump(result,stream,sort_keys=True,allow_nan=False);stream.write('\n')
    print(json.dumps(result,sort_keys=True,allow_nan=False))

if __name__=='__main__':main()
