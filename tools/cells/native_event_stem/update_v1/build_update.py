"""Immutable native update build attempts with complete logical buffer costs."""
import argparse,hashlib,json,subprocess,sys,time,traceback
from pathlib import Path
from update_contract import *

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=False);started=time.time();ok=False
    try:
        sys.path.insert(0,str(args.compiler))
        from generate_update import generate
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        actual=subprocess.check_output(['git','-C',str(args.compiler),'rev-parse','HEAD'],text=True).strip()
        if actual!=COMPILER_COMMIT:raise ValueError('compiler identity mismatch')
        source=generate();(args.output/'update.hiaasm').write_text(source)
        doc=assemble_program(source,source_name='update.hiaasm')
        receipt=build_program_machine(doc.as_dict(),str(args.output/'event_update.so'),linker='ld',
            foreign_buffer_exports=(('event_forward',1048576),('event_credit',1048576),('event_update',1048576)))
        root=Path(__file__).parent
        receipt.update(experiment_profile=UPDATE_PROFILE,credit_profile=CREDIT_PROFILE,forward_profile=PROFILE,
            compiler_commit=actual,source_commit=SOURCE_COMMIT,
            experiment_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
            update_output_bytes=UPDATE_OUTPUT_WORDS*8,update_main_work_bytes=UPDATE_WORK_WORDS*8,
            update_post_work_bytes=WORK_WORDS*8,candidate_bytes_at_max=credit_input_words(MAX_EVENTS)*8,
            peak_owned_logical_bytes=(UPDATE_WORK_WORDS+WORK_WORDS+credit_input_words(MAX_EVENTS))*8,
            foreign_input_bytes_at_max=update_input_words(MAX_EVENTS)*8)
        for field,directory in (('update_sources',root),('credit_sources',root.parent/'eligibility_v1'),('forward_sources',root.parent)):
            receipt[field]={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in directory.glob('*.py')}
        (args.output/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        ok=receipt.get('ok',False)
        print(json.dumps({k:receipt.get(k) for k in ('ok','status','artifact_sha256','artifact_bytes',
            'update_output_bytes','peak_owned_logical_bytes','foreign_input_bytes_at_max')}))
    except BaseException:
        error=traceback.format_exc();(args.output/'failure.txt').write_text(error);print(error)
    finally:(args.output/'build_cost.json').write_text(json.dumps({'ok':ok,'wall_seconds':time.time()-started})+'\n')
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
