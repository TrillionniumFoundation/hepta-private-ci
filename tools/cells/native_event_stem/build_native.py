"""Immutable attempt directory for the fixed compiler's direct HIA backend."""
import argparse
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path


def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    start=time.time();ok=False
    try:
        sys.path.insert(0,str(args.compiler))
        from generate_hia import generate
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        source=generate();(args.output/'event_stem_q40.hiaasm').write_text(source)
        document=assemble_program(source,source_name='event_stem_q40.hiaasm')
        receipt=build_program_machine(document.as_dict(),str(args.output/'event_stem.so'),linker='ld',foreign_buffer_exports=(('event_forward',1048576),))
        from profile import PROFILE
        receipt['experiment_profile']=PROFILE
        receipt['experiment_source_sha256']=hashlib.sha256(source.encode()).hexdigest()
        receipt['source_files']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in Path(__file__).parent.glob('*.py')}
        receipt['experiment_scope']='complete bounded Q40 smoke forward; execution requires a separate receipt'
        (args.output/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        print(json.dumps({k:receipt.get(k) for k in ('ok','status','artifact_sha256','artifact_bytes','experiment_source_sha256')}))
        ok=receipt.get('ok',False)
    except BaseException:
        err=traceback.format_exc();(args.output/'failure.txt').write_text(err);print(err)
    finally:
        (args.output/'build_cost.json').write_text(json.dumps({'wall_seconds':time.time()-start,'ok':ok})+'\n')
    return 0 if ok else 1


if __name__=='__main__':raise SystemExit(main())
