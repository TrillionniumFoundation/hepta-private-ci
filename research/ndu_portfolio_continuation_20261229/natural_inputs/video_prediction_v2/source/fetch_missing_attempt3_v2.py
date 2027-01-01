"""Retry the two transport failures, retaining both earlier failed attempts."""
import hashlib
import importlib.util
import json
import multiprocessing
from pathlib import Path
import time

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
FIRST = BASE/'private-inputs/davis-video-v2-20261229-jpegs-v1'
SECOND = BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt2'
OUT = BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt3'
SOURCE = BASE/'continuation-20261229/video_v2_root/source/fetch_jpegs_v2.py'
PLAN = BASE/'private-inputs/davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA = '7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
FIRST_SHA = 'cf55d6326bc321eaf9f5a8b206635bdf79e267c3f707fb6a8c3ce61988967f31'
SECOND_SHA = '172163a8467951518aa02577673ffdd3510468675cd0821e84ee09fe2c2e6fe7'
WORKER_SHA = 'd47de73847610aa1bc960a8fcfa3a4e9bc3ae44a42a312c146962ed0e8f37ef3'
SECOND_DRIVER_SHA = 'd035a84dcdca8dd5803a7f1ffbab594b58c22f2c8a80af592aaa527262392e49'
SECONDS, BYTE_CAP = 90, 2*1024*1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    started = time.monotonic()
    first_raw = (FIRST/'FETCH_RECEIPT.json').read_bytes()
    second_raw = (SECOND/'FETCH_RETRY_RECEIPT.json').read_bytes()
    plan_raw = PLAN.read_bytes()
    if (sha(first_raw) != FIRST_SHA or sha(second_raw) != SECOND_SHA
            or sha(plan_raw) != PLAN_SHA or sha(SOURCE.read_bytes()) != WORKER_SHA):
        raise ValueError('immutable receipts, source or plan changed')
    first, second, plan = json.loads(first_raw), json.loads(second_raw), json.loads(plan_raw)
    if (first['completed'] is not False or first['successful_complete_jpegs'] != 505
            or second['completed'] is not False or second['successful_complete_jpegs'] != 309
            or second['retry_driver_sha256'] != SECOND_DRIVER_SHA):
        raise ValueError('preserved failure identities')
    all_rows = [row for capture in plan['captures'].values() for row in capture['frames']]
    rows = [row for row in all_rows if not any(
        attempt['results'].get(row['name'], {}).get('completed', False) for attempt in (first, second))]
    expected = {'DAVIS/JPEGImages/480p/paragliding/00005.jpg',
                'DAVIS/JPEGImages/480p/scooter-gray/00003.jpg'}
    if len(all_rows) != 816 or len(rows) != 2 or {row['name'] for row in rows} != expected:
        raise ValueError('fixed remaining-member set')
    requested = sum(30+len(row['name'].encode('ascii'))+64+row['compressed_bytes'] for row in rows)
    if requested > BYTE_CAP:
        raise ValueError('third attempt body cap')
    spec = importlib.util.spec_from_file_location('frozen_video_v2_jpeg_worker', SOURCE)
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    worker.OUT = OUT
    OUT.mkdir(mode=0o700, parents=True, exist_ok=False)
    deadline = started + SECONDS
    context = multiprocessing.get_context('fork')
    processes = [context.Process(target=worker.worker, args=([row], deadline)) for row in rows]
    for process in processes:
        process.start()
    while any(p.is_alive() for p in processes) and time.monotonic() < deadline:
        for process in processes:
            process.join(timeout=min(.25, max(0, deadline-time.monotonic())))
    for process in processes:
        if process.is_alive():
            process.terminate()
    for process in processes:
        process.join(timeout=2)
    results, missing = {}, []
    for row in rows:
        path = OUT/Path(row['name']).parent.name/(Path(row['name']).name+'.receipt.json')
        if path.exists():
            results[row['name']] = json.loads(path.read_bytes())
        else:
            missing.append(row['name'])
    success = sum(item['completed'] for item in results.values())
    previous_unchanged = (sha((FIRST/'FETCH_RECEIPT.json').read_bytes()) == FIRST_SHA
                          and sha((SECOND/'FETCH_RETRY_RECEIPT.json').read_bytes()) == SECOND_SHA)
    report = dict(schema='hepta.video-v2-two-jpeg-retry.v1', attempt=3,
        original_failed_receipt_sha256=FIRST_SHA, second_failed_receipt_sha256=SECOND_SHA,
        plan_sha256=PLAN_SHA, original_worker_source_sha256=WORKER_SHA,
        retry_driver_sha256=sha(Path(__file__).read_bytes()), selected_member_count=2,
        selected_member_names=[row['name'] for row in rows], successful_complete_jpegs=success,
        completed=success == 2 and previous_unchanged, missing_receipts=missing, results=results,
        worker_exit_codes=[p.exitcode for p in processes], requested_bytes_if_all_complete=requested,
        byte_cap=BYTE_CAP, seconds_cap=SECONDS, combined_attempt_byte_caps=194*1024*1024,
        elapsed_seconds=time.monotonic()-started, pixels_decoded=False, model_execution=False,
        previous_attempts_untouched=previous_unchanged)
    raw = worker.canonical(report)
    path = OUT/'FETCH_ATTEMPT3_RECEIPT.json'
    with path.open('xb') as handle:
        handle.write(raw)
    print(json.dumps(dict(path=str(path), bytes=len(raw), sha256=sha(raw), completed=report['completed'],
        successful_complete_jpegs=success, missing=missing, requested_bytes=requested,
        elapsed_seconds=report['elapsed_seconds'],
        errors={name: item.get('error') for name, item in results.items() if not item['completed']})), flush=True)
    return 0 if report['completed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
