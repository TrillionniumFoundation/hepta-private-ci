"""Bounded structural and synthetic scoring checks; no real media or models."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT/'original/research/ndu_portfolio_continuation_20261229/natural_inputs'
CANDIDATE = ROOT/'candidate'
OUTPUT = ROOT/'structure_actual_v1'
CHECKS = []


def check(name, value):
    CHECKS.append(dict(name=name, passed=bool(value)))
    if not value:
        raise ValueError(name)


def pin(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def reject(name, call):
    try:
        call()
    except (ValueError, TypeError):
        check(name, True)
    else:
        check(name, False)


def entry(kind, frame, raw, offset, shape):
    return dict(kind=kind, frame=frame, offset=offset, shape=shape,
                encoding='float32-little-endian-C', bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest())


def main():
    start = time.perf_counter()
    OUTPUT.mkdir(exist_ok=False)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (256*1024**2, 256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    def alarm(_s, _f):
        raise TimeoutError('15 second structural-check wall bound')
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(15)
    files = sorted(CANDIDATE.rglob('*.py'))+[Path(__file__)]
    before = {str(p.relative_to(ROOT)):pin(p) for p in files}
    record = dict(schema='hepta.future-task-structure-actual.v1', completed=False,
        checks=CHECKS, source_before=before, source_after=None, error=None,
        actual_media_reads=0, neural_calls=0, inverse_roots=0, owner_calls=0,
        tensor_adapter_executed=False, planning_actions_tested=0,
        synthetic_score_calls_attempted=0)
    try:
        sys.path[:0] = [str(CANDIDATE), str(ORIGINAL)]
        from shared_future_portfolio_v1.future_catalog import all_plans, PRICE_SPEC
        from shared_future_portfolio_v1.future_contract import future_image, frame_float32_bytes
        from shared_future_portfolio_v1.future_score import score_outputs
        plans = all_plans()
        check('27 unique plans', len(plans) == len({p['key'] for p in plans}) == 27)
        for p in plans:
            im, vm, n = p['image_mode'], p['video_mode'], p['video']
            image_calls = 2 if im == 'learned' else 1 if im == 'persistence' else 0
            video_calls = 2*n if vm == 'learned' else 1+n if vm == 'persistence' else 0
            physical = [312832 if im == 'learned' else 0,
                        2 if im == 'learned' else 0, 28 if im == 'learned' else 0,
                        3136 if im != 'absent' else 0]
            if vm == 'learned':
                physical[0] += 729088+229376*n+182272*(n-1)
                physical[1] += 2*n
                physical[2] += 256+64*(n-1)
            physical[3] += 12288*n
            actions = [tuple(a) for step in p['steps'] for a in step['actions']]
            record['planning_actions_tested'] += len(actions)
            check(p['key']+' physical closed form', p['physical_cost'] == physical)
            check(p['key']+' members paid once', len(actions) == image_calls+video_calls and
                  p['steps'][-1]['progress_after'] == [image_calls, video_calls])
            check(p['key']+' no fake persistence advance', vm != 'persistence' or
                  sum(a == ('video','initialize') for a in actions) == 1 and
                  sum(a == ('video','readout') for a in actions) == n and
                  ('video','advance') not in actions)
            cleanup = 2+int(im == 'absent')+int(n < 4)
            paid = 8+image_calls+video_calls+cleanup+1
            check(p['key']+' cleanup and total owner bound', p['cleanup_owner_operations'] == cleanup
                  and p['generation_owner_operations']+cleanup+p['close_owner_operations'] == paid
                  and 3+paid <= 32)
            expected_fee = sum(a*b for a,b in zip(physical,PRICE_SPEC['resource_ticks_per_unit']))
            expected_fee += paid*PRICE_SPEC['owner_operation_ticks']
            check(p['key']+' complete generation fee', sum(s['fee_rate_ticks'] for s in p['steps']) == expected_fee)
            video_slots = [s['slot'] for s in p['steps'] if ['video','readout'] in s['actions']]
            image_slots = [s['slot'] for s in p['steps'] if
                ['image', 'readout' if im == 'learned' else 'initialize'] in s['actions']]
            check(p['key']+' physical output clocks', video_slots == [1+2*k for k in range(n)]
                  and image_slots == ([] if im == 'absent' else [1]))
        check('no Torch import', 'torch' not in sys.modules)
        future = bytes(3072)+bytes([64])*3072+bytes([128])*3072+bytes([255])*3072
        fp = dict(bytes=len(future),sha256=hashlib.sha256(future).hexdigest())
        check('future image is frame4 not frame7', future_image(future) == bytes(784))
        reject('external normalization table rejected', lambda: frame_float32_bytes(bytes(3072), (bytes(4),)*256))
        reject('wrong future extent rejected', lambda: future_image(future[:-1]))
        image = bytes(3136)
        image_entry = entry('image',4,image,0,[1,28,28])
        selected = next(p for p in plans if p['key']=='persistence_absent_video0')
        record['synthetic_score_calls_attempted'] += 1
        score = score_outputs(image,[image_entry],future,fp,selected)
        check('frame4 zero image and missing video', score['loss_bits'] ==
              dict(image_mse='0000000000000000',video_frame_mse=['3ff0000000000000']*4)
              and score['terminal_before_any_integer_quantization'] == dict(numerator='-1',denominator='2'))
        bad = dict(image_entry,frame=3)
        record['synthetic_score_calls_attempted'] += 1
        reject('legacy frame3 output rejected', lambda: score_outputs(image,[bad],future,fp,selected))
        record['synthetic_score_calls_attempted'] += 1
        reject('wrong original future digest rejected', lambda: score_outputs(image,[image_entry],future,dict(fp,sha256='0'*64),selected))
        record['synthetic_score_calls_attempted'] += 1
        reject('unlisted output bytes rejected', lambda: score_outputs(image+b'\0',[image_entry],future,fp,selected))
        white = bytes([255])*12288
        white_pin = dict(bytes=len(white),sha256=hashlib.sha256(white).hexdigest())
        video = bytes(12288)
        entries = [image_entry]+[entry('video',4+k,video,3136+12288*k,[1,3,32,32]) for k in range(4)]
        selected = next(p for p in plans if p['key']=='persistence_persistence_video4')
        record['synthetic_score_calls_attempted'] += 1
        score = score_outputs(image+video*4,entries,white,white_pin,selected)
        check('persistence future loss can be one', score['loss_bits'] ==
              dict(image_mse='3ff0000000000000',video_frame_mse=['3ff0000000000000']*4)
              and score['terminal_before_any_integer_quantization'] == dict(numerator='-1',denominator='1'))
        check('no models after scoring', 'torch' not in sys.modules)
        record['source_after'] = {str(p.relative_to(ROOT)):pin(p) for p in files}
        check('source unchanged', record['source_after'] == before)
        record['completed'] = True
    except BaseException as error:
        record['error'] = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        record.update(elapsed_seconds=time.perf_counter()-start,
            passed=sum(c['passed'] for c in CHECKS),failed=sum(not c['passed'] for c in CHECKS))
        data=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode()
        with (OUTPUT/'RESULT.json').open('xb') as f:
            f.write(data);f.flush();os.fsync(f.fileno())
    print(json.dumps({k:record[k] for k in ('completed','passed','failed','planning_actions_tested','synthetic_score_calls_attempted','elapsed_seconds')}))
    return 0 if record['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
