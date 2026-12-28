"""Immutable pinned-compiler native reverse build; no model execution."""
import argparse,hashlib,json,subprocess,sys,time,traceback
from pathlib import Path
from full_contract import *

def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--scope',choices=('heads','all'),required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=False);started=time.time();ok=False
    try:
        actual=subprocess.check_output(['git','-C',str(args.compiler),'rev-parse','HEAD'],text=True).strip()
        if actual!=COMPILER_COMMIT:raise ValueError('compiler identity mismatch')
        root=Path(__file__).parent
        snapshot={str(f.relative_to(root.parent)):f.read_text() for directory in (root,root.parent,root.parent/'eligibility_v1') for f in directory.glob('*.py')}
        (args.output/'SOURCE_SNAPSHOT.json').write_text(json.dumps(snapshot,indent=2,sort_keys=True)+'\n')
        sys.path.insert(0,str(args.compiler))
        from generate_full import generate
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        source=generate(args.scope);(args.output/'reverse.hiaasm').write_text(source)
        doc=assemble_program(source,source_name='reverse.hiaasm')
        entry='event_full_credit' if args.scope=='all' else 'event_head_credit'
        receipt=build_program_machine(doc.as_dict(),str(args.output/'event_credit.so'),linker='ld',
            foreign_buffer_exports=((entry,1048576),))
        receipt.update(experiment_profile=FULL_PROFILE if args.scope=='all' else HEAD_SLICE_PROFILE,
            scope=args.scope,entry=entry,compiler_commit=actual,source_commit=SOURCE_COMMIT,
            experiment_source_sha256=hashlib.sha256(source.encode()).hexdigest(),
            output_bytes=FULL_OUTPUT_WORDS*8,owned_work_bytes=FULL_WORK_WORDS*8,
            foreign_input_bytes_at_max=full_input_words(MAX_EVENTS)*8,native_allocation_count=1,
            source_snapshot_sha256=hashlib.sha256((args.output/'SOURCE_SNAPSHOT.json').read_bytes()).hexdigest())
        for field,directory in (('full_sources',root),('forward_sources',root.parent),('partial_sources',root.parent/'eligibility_v1')):
            receipt[field]={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in directory.glob('*.py')}
        (args.output/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        ok=receipt.get('ok',False);print(json.dumps({k:receipt.get(k) for k in ('ok','status','scope','artifact_bytes','artifact_sha256','output_bytes','owned_work_bytes')}))
    except BaseException:
        error=traceback.format_exc();(args.output/'failure.txt').write_text(error);print(error)
    finally:(args.output/'build_cost.json').write_text(json.dumps({'ok':ok,'wall_seconds':time.time()-started})+'\n')
    return 0 if ok else 1
if __name__=='__main__':raise SystemExit(main())
