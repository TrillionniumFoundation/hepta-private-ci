"""Immutable build attempts for complete-forward plus native temporal credit."""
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
    args.output.mkdir(parents=True,exist_ok=False);start=time.time();ok=False
    try:
        sys.path.insert(0,str(args.compiler))
        from generate_credit import generate
        from contract import CREDIT_PROFILE,CREDIT_OUTPUT_WORDS,CREDIT_WORK_WORDS
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        source=generate();(args.output/'credit.hiaasm').write_text(source)
        doc=assemble_program(source,source_name='credit.hiaasm')
        receipt=build_program_machine(doc.as_dict(),str(args.output/'event_credit.so'),linker='ld',
            foreign_buffer_exports=(('event_forward',1048576),('event_credit',1048576)))
        receipt.update(experiment_profile=CREDIT_PROFILE,experiment_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                       credit_output_bytes=CREDIT_OUTPUT_WORDS*8,credit_work_bytes=CREDIT_WORK_WORDS*8)
        root=Path(__file__).parent
        receipt['credit_sources']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in root.glob('*.py')}
        receipt['forward_sources']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in root.parent.glob('*.py')}
        (args.output/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        print(json.dumps({k:receipt.get(k) for k in ('ok','status','artifact_sha256','artifact_bytes','credit_output_bytes','credit_work_bytes')}))
        ok=receipt.get('ok',False)
    except BaseException:
        error=traceback.format_exc();(args.output/'failure.txt').write_text(error);print(error)
    finally:(args.output/'build_cost.json').write_text(json.dumps({'ok':ok,'wall_seconds':time.time()-start})+'\n')
    return 0 if ok else 1


if __name__=='__main__':raise SystemExit(main())
