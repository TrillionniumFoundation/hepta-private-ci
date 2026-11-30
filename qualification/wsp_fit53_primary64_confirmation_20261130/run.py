"""New primary64 owner entry. Existing four-arm numerical body is unchanged."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback


def main():
    started = time.monotonic(); source = Path(__file__).resolve().parent
    protocol_path, protocol_sha, config_path, output = sys.argv[1:]
    root = Path(output); root.mkdir(exist_ok=False)
    work, body_work, modules = {}, {}, {}; ctx = None; error = None; result = None
    def pin(raw): return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    def write(name, raw):
        if Path(name).name != name: raise ValueError('flat owned result name')
        with (root/name).open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        if (root/name).read_bytes() != raw: raise IOError('complete output readback')
        fd = os.open(root,os.O_RDONLY|os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
        return pin(raw)
    def record(name, value):
        return write(name,(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode())
    def budget():
        if time.process_time() > 110 or time.monotonic()-started > 135:
            raise TimeoutError('new primary64 science110CPU/135wall; no retry')
    try:
        raw = Path(protocol_path).read_bytes()
        if pin(raw)['sha256'] != protocol_sha: raise ValueError('whole protocol commitment')
        p = json.loads(raw)
        if p['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY' or p['mode'] not in ('DRAW','BATCH'):
            raise ValueError('unfrozen or undeclared primary mode')
        if (not sys.dont_write_bytecode or sys.byteorder!='little' or os.sched_getaffinity(0)!={0}
                or any(os.environ.get(k)!='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'))):
            raise ValueError('frozen explicit primary worker environment')
        for name, expected in p['source_files'].items():
            f=source/name
            if f.is_symlink() or pin(f.read_bytes())!=expected: raise ValueError('complete source closure')
            work['source_files_authenticated']=work.get('source_files_authenticated',0)+1
            budget()
        config_raw=Path(config_path).read_bytes()
        if pin(config_raw)!=p['config_pin']: raise ValueError('complete frozen input configuration')
        sys.path[:0]=[str(source),str(source/'reference')]
        names=('preflight_inputs','primary_inputs','data_contract','value_graph','exact_dag_certificate',
            'own_context','fresh_io','paired_retention','paired_world','world_journal','frame_groups',
            'public_sampling','fresh_schedule','run_batch','draw_schedule')
        if any(n in sys.modules for n in names): raise ValueError('fresh original module namespace')
        for name in names:
            module=importlib.import_module(name);modules[name]=module
            expected=source/(('reference/' if name in p['reference_modules'] else '')+name+'.py')
            if Path(module.__file__).resolve()!=expected.resolve(): raise ValueError('authenticated import origin')
        I,F,dc,vg=(modules[n] for n in ('primary_inputs','fresh_io','data_contract','value_graph'))
        config=I.parsed(config_raw)
        raw=I.authenticate(config,p,work,budget)
        before=F.runtime_record(config['numeric_reader'],p['input_pins']['numeric_reader']['sha256'])
        comparable=lambda c:{k:v for k,v in c.items() if k!='mxcsr_hex'}
        record('NUMERIC_BEFORE.json',before)
        if comparable(before)!=comparable(p['expected_numeric']): raise ValueError('fixed primary numeric capsule')
        record('INPUT_AUTHENTICATION.json',dict(input_pins=p['input_pins'],cohort_seal=p['cohort_seal'],work=dict(work)))
        if p['mode']=='DRAW':
            details=modules['draw_schedule'].prepare(raw,p,work,budget,write,record)
        else:
            seeds,partition=I.batch(raw['draw_archive'],p,work,budget)
            seal,members=I.cohort(raw['cohort_archive'],p,work,budget)
            base,heads,pins,radii=I.models(seal,members,I.parsed(raw['original_protocol']),p,dc,work,budget)
            semantic={n:dict(v,path=str(source/v['path'])) for n,v in p['semantic_sources'].items()}
            ctx=modules['own_context'].load(semantic)
            setup=dict(schema='hepta-fit53-primary64-setup-v1',batch_index=p['batch_index'],
                partition=partition,head_sha256=pins,radius=radii,numeric=before,
                method_protocol_sha256=p['method_protocol_sha256'],draw_seal=p['draw_seal'],
                draw_protocol_sha256=p['draw_protocol_sha256'],draw_owner_admission=p['draw_owner_admission'])
            record('SETUP.json',setup)
            batch=modules['run_batch'].run_batch(root/'retained',seeds,partition,p['schedule_fields'],
                base,heads,pins,20000,ctx,vg,modules['exact_dag_certificate'],dc,body_work,budget)
            details=dict(batch=record('BATCH_RESULT.json',batch),batch_index=p['batch_index'],
                domain=partition['domain'],complete_worlds=64,complete_states=batch['complete_states'])
        after=F.runtime_record(config['numeric_reader'],p['input_pins']['numeric_reader']['sha256'])
        record('NUMERIC_AFTER.json',after)
        if comparable(after)!=comparable(before): raise ValueError('numeric environment changed')
        budget(); result=dict(status='COMPLETE',mode=p['mode'],details=details)
    except BaseException as exc:
        error=exc;result=dict(status='FAILED',error=dict(type=type(exc).__name__,message=str(exc)[:1024]),automatic_retry=False)
        write('TRACEBACK.txt',traceback.format_exc().encode())
    finally:
        result.update(schema='hepta-fit53-primary64-result-v1',protocol_sha256=protocol_sha,
            work=work,body_work=body_work,
            original_work=None if 'value_graph' not in modules else dict(modules['value_graph'].WORK),
            original_arithmetic_audit=None if ctx is None else dict(ctx.arithmetic_audit),
            cost_before_final_receipt=dict(cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-started),
            cost_scope='Absolute self interpreter CPU; whole owner packaging, wait4 and external terminal required.',
            whole_owner_required=True,statistical_confirmation=False,production_adoption=False)
        record('RESULT.json',result)
    if error is not None: raise error


if __name__=='__main__': main()
