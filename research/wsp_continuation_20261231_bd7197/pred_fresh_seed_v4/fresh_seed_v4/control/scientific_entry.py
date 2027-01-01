"""Verify the actual child venv before unchanged scientific entry; no extra process."""
import sys
STARTUP_SYS_PATH=tuple(sys.path)
sys.dont_write_bytecode=True
import argparse,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import PACKAGE,need,wire,loads,identity,read_desc,create,exact_path,package_check,require_interpreter

def main():
    p=argparse.ArgumentParser()
    for name in ('environment','environment-sha256','freeze-sha256','output','startup-receipt'):p.add_argument('--'+name,required=True)
    p.add_argument('--environment-bytes',type=int,required=True)
    a=p.parse_args()
    d={'path':a.environment,'bytes':a.environment_bytes,'sha256':a.environment_sha256}
    e=loads(read_desc(d))
    need(e['schema']=='hepta.pred-fresh-environment.v4' and e['status']=='METADATA_PREPARED' and
         e['source_freeze_sha256']==a.freeze_sha256 and e['package_root']==str(PACKAGE),'CHILD_BOUND_ENVIRONMENT')
    package_check(a.freeze_sha256)
    observed=require_interpreter(e['snapshot'],STARTUP_SYS_PATH)
    output=exact_path(a.output);receipt=exact_path(a.startup_receipt)
    need(not output.exists() and receipt.parent==output.parent and receipt.name=='CHILD_INTERPRETER.json','FIXED_CHILD_STARTUP_RECEIPT')
    protocol=PACKAGE/'PROTOCOL.v3.json'
    need(e['source_protocol']==identity(protocol),'CHILD_PROTOCOL_IDENTITY')
    create(receipt,wire({'schema':'hepta.pred-fresh-child-interpreter.v4','pre_science_startup_verified':True,
         'source_freeze_sha256':a.freeze_sha256,'environment':d,'interpreter':observed,
         'scientific_execution_completion_not_claimed':True,'same_process_next_entry':'source/run_diagnostic.py'}))
    sys.argv=[str(PACKAGE/'source/run_diagnostic.py'),'--protocol',str(protocol),
              '--protocol-sha256',identity(protocol)['sha256'],'--output',str(output)]
    runpy.run_path(str(PACKAGE/'source/run_diagnostic.py'),run_name='__main__')

if __name__=='__main__':main()
