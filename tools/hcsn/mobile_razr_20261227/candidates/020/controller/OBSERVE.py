#!/usr/bin/python3
"""One optional ordinary capture, then a small HOST JPEG of that exact saved PNG."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import types

sys.dont_write_bytecode=True
ROOT=Path('/home/qq/hepta-razr-final-e20-20261229/controller568766020-r1/controller')

def need(ok,message):
    if not ok: raise ValueError(message)

def summarize(process):
    text=process.stdout.decode('utf-8','strict')
    try: record=json.loads(text)
    except ValueError: record=None
    return dict(returncode=process.returncode,record=record,stdout_original=text,
                stderr_original=process.stderr.decode('utf-8','strict'))

def make_preview(png):
    from PIL import Image
    source=Image.open(io.BytesIO(png))
    source.load()
    need(source.format=='PNG','original capture must remain PNG')
    source=source.convert('RGB')
    for size in ((360,997),(300,534),(240,427)):
        image=source.copy()
        image.thumbnail(size,Image.Resampling.LANCZOS)
        for quality in (78,68,58,48,38):
            output=io.BytesIO()
            image.save(output,format='JPEG',quality=quality,optimize=True)
            data=output.getvalue()
            if len(data)<=60000:
                return data,image.width,image.height,quality
    raise ValueError('preview exceeds one bounded read')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--session',type=Path,required=True)
    ap.add_argument('--capture',action='store_true',help='invoke ordinary capture exactly once before preview')
    ap.add_argument('--owner-task-ui',action='store_true',help='pass the existing owner-task UI capture option')
    a=ap.parse_args()
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,'use python3 -I -B')
    need(Path(__file__).resolve()==ROOT/'OBSERVE.py','fixed HOST preview path required')
    driver=ROOT/'source/ordinary_task_driver.py'
    binding=json.loads((ROOT/'BINDING.json').read_bytes())
    raw=driver.read_bytes(); pin=binding['sources']['source/ordinary_task_driver.py']
    need(len(raw)==pin['bytes'] and hashlib.sha256(raw).hexdigest()==pin['sha256'],'driver differs from binding')
    d=types.ModuleType('hepta300_preview_driver')
    d.__file__=str(driver)
    exec(compile(raw,str(driver),'exec'),d.__dict__)
    session=a.session
    need(session.is_absolute() and session.resolve()==session
         and session.parent==driver.parent/'sessions','existing own session path required')
    need(not a.owner_task_ui or a.capture,'owner-task-ui applies only to a requested fresh capture')
    captured=None
    if a.capture:
        argv=['/usr/bin/python3','-I','-B',str(driver),'capture','--session',str(session)]
        if a.owner_task_ui: argv+=['--owner-task-ui']
        process=subprocess.run(argv,stdin=subprocess.DEVNULL,capture_output=True)
        captured=summarize(process)
        if process.returncode:
            print(json.dumps(dict(passed=False,capture=captured,capture_invocations=1,
                                  automatic_retry=False,preview=None),ensure_ascii=False))
            return 2
    state=json.loads(d.regular(session/'STATE.json'))
    d.activation_api().require_product(state)
    need(type(state.get('display_id')) is int and state['display_id']>1,'owned virtual display required')
    record=state.get('latest_inspection')
    need(type(record) is dict and re.fullmatch('[0-9a-f]{64}',str(record.get('sha256'))) is not None,
         'saved inspection reference required')
    receipt=json.loads(d.read_reference(record))
    need(all(receipt[k]==state[k] for k in ('session_id','task','generation','display_id','apk_sha256')),
         'saved inspection belongs to another session')
    png=d.read_reference(receipt['frame'])
    data,width,height,quality=make_preview(png)
    previews=session/'previews'
    previews.mkdir(exist_ok=True)
    path=previews/(record['sha256']+'.jpg')
    if path.exists():
        need(d.regular(path)==data,'existing exact-inspection preview differs')
    else:
        with path.open('xb') as stream: stream.write(data)
    age=time.monotonic()-receipt['observed_host_monotonic']
    print(json.dumps(dict(passed=True,capture=captured,capture_invocations=int(a.capture),
        automatic_retry=False,session=str(session),display_id=state['display_id'],
        inspection=record,original_frame=receipt['frame'],receipt_age_seconds=age,
        preview=dict(path=str(path),bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                     width=width,height=height,quality=quality),
        preview_is_for_review=True,original_png_unchanged=True,
        input_still_uses_original_inspection_and_png=True),ensure_ascii=False))
    return 0

if __name__=='__main__':
    try: raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(json.dumps(dict(passed=False,error=str(exc)),ensure_ascii=False),file=sys.stderr)
        raise SystemExit(2)
