"""Pinned HIA static build; no model execution or candidate measurement."""
import argparse,hashlib,json,subprocess,sys,time,traceback
from pathlib import Path
from full_update_contract import *

def sha(x):return hashlib.sha256(x).hexdigest()
def main():
    p=argparse.ArgumentParser();p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=False);start=time.perf_counter_ns();cpu=time.process_time_ns();ok=False
    try:
        actual=subprocess.check_output(['git','-C',str(a.compiler),'rev-parse','HEAD'],text=True).strip()
        if actual!=COMPILER_COMMIT:raise ValueError('compiler identity')
        root=Path(__file__).parent
        directories={'update_sources':root,'full_sources':root.parent/'full_credit_v1',
                     'forward_sources':root.parent,'partial_sources':root.parent/'eligibility_v1'}
        sources={str(f.relative_to(root.parent)):f.read_text() for d in directories.values() for f in sorted(d.glob('*.py'))}
        (a.output/'SOURCE_SNAPSHOT.json').write_text(json.dumps(sources,indent=2,sort_keys=True)+'\n')
        sys.path.insert(0,str(a.compiler))
        from generate_full_update import generate
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_native import build_program_machine
        source=generate();(a.output/'full_update.hiaasm').write_text(source)
        core=assemble_program(source,source_name='full_update.hiaasm')
        receipt=build_program_machine(core.as_dict(),str(a.output/'event_full_update.so'),linker='ld',
                                     foreign_buffer_exports=(('event_full_update',1048576),))
        receipt.update(experiment_profile=FULL_UPDATE_PROFILE,source_commit=SOURCE_COMMIT,compiler_commit=actual,
            ambient_parameter_coordinates=PARAMETERS,writable_parameter_coordinates=WRITABLE_PARAMETERS,
            frozen_parameter_coordinates=FROZEN_PARAMETERS,active_parameter_blocks=len(active_blocks()),
            output_bytes=FULL_UPDATE_OUTPUT_WORDS*8,foreign_input_bytes_at_max=full_update_input_words(MAX_EVENTS)*8,
            owned_buffer_bytes=[FULL_WORK_WORDS*8,full_input_words(MAX_EVENTS)*8,FULL_WORK_WORDS*8],
            peak_owned_bytes=FULL_UPDATE_PEAK_OWNED_BYTES,maximum_native_allocation_count=3,
            experiment_source_sha256=sha(source.encode()),
            source_snapshot_sha256=sha((a.output/'SOURCE_SNAPSHOT.json').read_bytes()),
            premeasurement_design_sha256='4ab0671d1394971c4d86b44c3b712c1a94ecc6379a5ec221d02fe7113fa2e1ab')
        for key,d in directories.items():receipt[key]={f.name:sha(f.read_bytes()) for f in sorted(d.glob('*.py'))}
        (a.output/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
        ok=receipt['ok'];print(json.dumps({k:receipt.get(k) for k in ('ok','status','artifact_sha256','artifact_bytes','output_bytes','peak_owned_bytes')}))
    except BaseException:
        error=traceback.format_exc();(a.output/'failure.txt').write_text(error);print(error)
    finally:
        (a.output/'build_cost.json').write_text(json.dumps({'ok':ok,'wall_ns':time.perf_counter_ns()-start,
           'cpu_ns':time.process_time_ns()-cpu,'scientific_model_evaluations':0})+'\n')
    return 0 if ok else 1

if __name__=='__main__':raise SystemExit(main())
