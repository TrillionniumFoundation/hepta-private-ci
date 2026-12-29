"""One bounded retry of only failed or absent frozen JPEG members; retain attempt 1."""
import hashlib
import importlib.util
import json
import multiprocessing
from pathlib import Path
import time

BASE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
FIRST=BASE/'private-inputs/davis-video-v2-20261229-jpegs-v1'
OUT=BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt2'
SOURCE=BASE/'continuation-20261229/video_v2_root/source/fetch_jpegs_v2.py'
PLAN=BASE/'private-inputs/davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA='7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
FIRST_SHA='cf55d6326bc321eaf9f5a8b206635bdf79e267c3f707fb6a8c3ce61988967f31'
WORKER_SHA='d47de73847610aa1bc960a8fcfa3a4e9bc3ae44a42a312c146962ed0e8f37ef3'
SECONDS=600
BYTE_CAP=64*1024*1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    started=time.monotonic()
    first_raw=(FIRST/'FETCH_RECEIPT.json').read_bytes()
    plan_raw=PLAN.read_bytes()
    if sha(first_raw)!=FIRST_SHA or sha(plan_raw)!=PLAN_SHA or sha(SOURCE.read_bytes())!=WORKER_SHA:
        raise ValueError('frozen original source or failed receipt changed')
    first,plan=json.loads(first_raw),json.loads(plan_raw)
    all_rows=[row for c in plan['captures'].values() for row in c['frames']]
    rows=[row for row in all_rows if not first['results'].get(row['name'],{}).get('completed',False)]
    if len(all_rows)!=816 or len(rows)!=311 or first['completed'] is not False:
        raise ValueError('fixed missing-member set changed')
    requested=sum(30+len(row['name'].encode('ascii'))+64+row['compressed_bytes'] for row in rows)
    if requested>BYTE_CAP:
        raise ValueError('retry transfer cap')
    spec=importlib.util.spec_from_file_location('frozen_video_v2_jpeg_worker',SOURCE)
    worker=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    worker.OUT=OUT
    OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
    deadline=started+SECONDS
    context=multiprocessing.get_context('fork')
    processes=[context.Process(target=worker.worker,args=(rows[i::8],deadline)) for i in range(8)]
    for process in processes:
        process.start()
    while any(p.is_alive() for p in processes) and time.monotonic()<deadline:
        for process in processes:
            process.join(timeout=min(.25,max(0,deadline-time.monotonic())))
    for process in processes:
        if process.is_alive():
            process.terminate()
    for process in processes:
        process.join(timeout=2)
    results,missing={},[]
    for row in rows:
        path=OUT/Path(row['name']).parent.name/(Path(row['name']).name+'.receipt.json')
        if path.exists():
            results[row['name']]=json.loads(path.read_bytes())
        else:
            missing.append(row['name'])
    success=sum(x['completed'] for x in results.values())
    report=dict(schema='hepta.video-v2-missing-jpeg-retry.v1',attempt=2,
        original_failed_receipt_sha256=FIRST_SHA,plan_sha256=PLAN_SHA,
        original_worker_source_sha256=WORKER_SHA,retry_driver_sha256=sha(Path(__file__).read_bytes()),
        selected_member_names=[x['name'] for x in rows],selected_member_count=311,
        successful_complete_jpegs=success,completed=success==311,missing_receipts=missing,
        results=results,worker_exit_codes=[p.exitcode for p in processes],
        requested_bytes_if_all_complete=requested,byte_cap=BYTE_CAP,seconds_cap=SECONDS,
        combined_attempt_byte_caps=128*1024*1024+BYTE_CAP,
        elapsed_seconds=time.monotonic()-started,pixels_decoded=False,model_execution=False,
        previous_attempt_untouched=sha((FIRST/'FETCH_RECEIPT.json').read_bytes())==FIRST_SHA)
    raw=worker.canonical(report)
    with (OUT/'FETCH_RETRY_RECEIPT.json').open('xb') as handle:
        handle.write(raw)
    print(json.dumps(dict(path=str(OUT/'FETCH_RETRY_RECEIPT.json'),bytes=len(raw),sha256=sha(raw),
        completed=report['completed'],successful_complete_jpegs=success,missing=len(missing),
        requested_bytes=requested,elapsed_seconds=report['elapsed_seconds'],
        errors={name:x.get('error') for name,x in results.items() if not x['completed']})),flush=True)
    return 0 if report['completed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
