#!/usr/bin/python3
"""Root-invoked one-create then saved-inspection review. Never dispatch Start.
Import/help do no device I/O. This wrapper is not executed during HOST preparation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path('/home/qq/hepta-razr-final-e20-20261229/controller568766020-r1/controller')
DRIVER = ROOT/'source/ordinary_task_driver.py'
REVIEW = ROOT/'REVIEW_START.py'

def need(value,message):
    if not value:
        raise RuntimeError(message)

def regular(path,maximum=1048576):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size <= maximum,'canonical bounded HOST file required')
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before,k) == getattr(after,k) for k in
         ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')) and len(raw) == before.st_size,
         'HOST file changed while reading')
    return raw

def summarize(process):
    raw = process.stdout.decode('utf-8','strict')
    try:
        value = json.loads(raw)
    except ValueError:
        value = None
    return dict(returncode=process.returncode,record=value,
        stdout_original=raw,stderr_original=process.stderr.decode('utf-8','strict'))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--session',type=Path,required=True)
    ap.add_argument('--instruction',required=True)
    ap.add_argument('--target-package',required=True)
    ap.add_argument('--expected-profile',required=True)
    ap.add_argument('--expected-compute',choices=('gpu','npu'),default='gpu')
    ap.add_argument('--business-seconds',type=int,choices=(300,600),default=300)
    ap.add_argument('--ordinary-main-vd',action='store_true')
    ap.add_argument('--note-target-set',type=Path)
    a = ap.parse_args()
    need(a.note_target_set is None and (
        (a.expected_profile == 'hepta-hcsn-razr-edit1-gles' and a.expected_compute == 'gpu')
        or (a.expected_profile == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and a.expected_compute == 'npu' and a.target_package == 'com.philkes.notallyx')),
        'only the exact GPU profile or explicit NPU Notes profile is admitted')
    need(sys.flags.isolated == 1 and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
    need(Path(__file__).resolve().parent == ROOT,'fixed final300 wrapper path required')
    need(a.session.is_absolute() and a.session.resolve() == a.session
         and a.session.parent == ROOT/'source/sessions' and not a.session.exists()
         and re.fullmatch('[A-Za-z0-9._-]+',a.session.name),'new uncreated session required; no create retry')
    need(a.business_seconds in (300,600),'exact App initial task budget required')
    binding_raw = regular(ROOT/'BINDING.json',maximum=2097152)
    binding = json.loads(binding_raw)
    need(binding['root'] == str(ROOT) and binding['product']['version_code'] == 568766020
         and binding['product']['version_name'] == '0.568766020.0-hcsn-local-bg',
         'actual completed300 controller binding required')
    for name,pin in binding['sources'].items():
        raw = regular(ROOT/name)
        need(len(raw) == pin['bytes'] and hashlib.sha256(raw).hexdigest() == pin['sha256'],
             'bound controller source differs')
    delivery = json.loads(regular(ROOT/'DELIVERY.json'))
    need(delivery['passed'] is True and delivery['binding']['sha256'] == hashlib.sha256(binding_raw).hexdigest(),
         'complete HOST publication required')
    review_pin = delivery['review_helper']
    review_raw = regular(REVIEW)
    need(review_pin['path'] == str(REVIEW) and review_pin['bytes'] == len(review_raw)
         and review_pin['sha256'] == hashlib.sha256(review_raw).hexdigest(),'saved review helper differs')
    product,helper = binding['product'],binding['helper']
    argv = ['/usr/bin/python3','-I','-B',str(DRIVER),'create','--session',str(a.session),
        '--dex',helper['path'],'--instruction',a.instruction,'--target-package',a.target_package,
        '--target-user','10','--selection-mode','general','--expected-profile',a.expected_profile,
        '--expected-compute',a.expected_compute,'--apk-sha256',product['apk_sha256'],
        '--version-code',str(product['version_code']),'--version-name',product['version_name']]
    if a.ordinary_main_vd:
        argv.append('--ordinary-main-vd')
    if a.note_target_set is not None:
        argv.extend(['--note-target-set', str(a.note_target_set)])
    # One invocation only. The durable job and created session retain the original
    # result if the caller's transport becomes uncertain. Never recreate or Start.
    created = subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True)
    result = dict(schema='hepta300.create-then-review.v1',create=summarize(created),
        automatic_retry=False,start_dispatched=False,create_must_not_be_retried=True,
        session=str(a.session),review=None)
    if created.returncode == 0:
        review = subprocess.run(['/usr/bin/python3','-I','-B',str(REVIEW),
            '--session',str(a.session),'--business-seconds',str(a.business_seconds)],
            stdin=subprocess.DEVNULL,capture_output=True)
        result['review'] = summarize(review)
        result['image_review_still_required'] = True
        result['review_does_not_dispatch_start'] = True
        preview = subprocess.run(['/usr/bin/python3','-I','-B',str(ROOT/'OBSERVE.py'),
            '--session',str(a.session)],stdin=subprocess.DEVNULL,capture_output=True)
        result['preview'] = summarize(preview)
    print(json.dumps(result,ensure_ascii=False),flush=True)
    return 0 if created.returncode == 0 and result['review']['returncode'] == 0 else 2

if __name__ == '__main__':
    raise SystemExit(main())
