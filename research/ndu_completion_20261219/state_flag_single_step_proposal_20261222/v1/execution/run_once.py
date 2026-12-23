"""Verify bytes, run the fixed interval boundary check, then one frozen scalar workflow."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
import traceback


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module


def main():
    parser=argparse.ArgumentParser()
    for name in ('root','output','receipt'):parser.add_argument('--'+name,type=Path,required=True)
    for name in ('freeze-sha256','publication','receipt-sha256'):parser.add_argument('--'+name,required=True)
    a=parser.parse_args();a.output.mkdir(exist_ok=False)
    began,cpu=time.perf_counter_ns(),time.process_time_ns();gate=before=None;result={}
    driver=dict(passed=False,boundary=None,science_called=False,failures=[],phase_times={})
    def phase(name,action):
        w,c=time.perf_counter_ns(),time.process_time_ns()
        try:return action()
        finally:driver['phase_times'][name]=dict(wall_ns=time.perf_counter_ns()-w,cpu_ns=time.process_time_ns()-c)
    try:
        load('legacy_gate',a.root/'execution/legacy_gate.py')
        gate=load('scalar_gate',a.root/'execution/scalar_gate.py')
        before=phase('source_runtime_input_gate_before',lambda:gate.snapshot(a.root,a.freeze_sha256,a.publication,a.receipt,a.receipt_sha256))
        frozen=json.loads((a.root/'SOURCE_FREEZE.json').read_text())
        gate.need(a.output==Path(frozen['locations']['outer_output'])/'science','declared_output')
        gate.need(os.statvfs(a.output).f_bavail*os.statvfs(a.output).f_frsize>=frozen['plan']['required_output_free_bytes'],
                  'output_reserve')
        gate.save(a.output/'START.json',dict(argv=sys.argv,publication=a.publication,source_freeze=before['files']['SOURCE_FREEZE.json']))
        sys.path[:0]=[str(a.root/'source'),str(a.root/'source/references')]
        gate.need('torch' not in sys.modules and 'numpy' not in sys.modules,'no_science_import_before_boundary')
        import qualify_intervals
        driver['boundary']=phase('fixed_interval_boundary',lambda:qualify_intervals.run(a.output/'BOUNDARY'))
        gate.need(driver['boundary']['passed'] is True and driver['boundary']['cases']==31
                  and driver['boundary']['checks']==71,'boundary_completion')
        gate.need('torch' not in sys.modules and 'numpy' not in sys.modules,'boundary_stdlib_only')
        module=phase('scientific_import',lambda:__import__('run_scalar'))
        bindings=json.loads((a.root/'source/INPUT_BINDINGS.private.json').read_text())
        driver['science_called']=True
        result=phase('declared_scalar_workflow',lambda:module.run(a.root/'source',a.output,bindings))
        gate.need(result['passed'] is True,'scalar_workflow_complete')
        driver['passed']=True
    except BaseException:
        driver['passed']=False;driver['failures'].append(traceback.format_exc())
    finally:
        try:
            if gate is None or before is None:raise RuntimeError('initial_gate_incomplete')
            after=phase('source_runtime_input_gate_after',lambda:gate.snapshot(a.root,a.freeze_sha256,a.publication,a.receipt,a.receipt_sha256))
            gate.need(after==before,'source_inputs_runtime_changed')
            driver['identity_after']=after
            driver['module_locations']=gate.check_modules(a.root,driver['passed'])
        except BaseException:
            driver['passed']=False;driver['failures'].append(traceback.format_exc())
        driver.update(identity_before=before,publication=a.publication,
            before_final_seal_wall_ns=time.perf_counter_ns()-began,before_final_seal_cpu_ns=time.process_time_ns()-cpu)
        if gate is not None:
            gate.save(a.output/'DRIVER_RESULT.json',driver)
            gate.save(a.output/'MANIFEST.json',gate.inventory(a.output))
        else:
            with (a.output/'FAILED_SETUP.json').open('x',encoding='utf-8') as f:
                json.dump(driver,f,sort_keys=True,allow_nan=False);f.flush();os.fsync(f.fileno())
    print(json.dumps(dict(passed=driver['passed'],science_called=driver['science_called'])),flush=True)
    return 0 if driver['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
