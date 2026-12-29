"""Reconcile three preserved fetch attempts into one verified JPEG manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
ROOTS = tuple(BASE/'private-inputs'/name for name in (
    'davis-video-v2-20261229-jpegs-v1', 'davis-video-v2-20261229-jpegs-attempt2',
    'davis-video-v2-20261229-jpegs-attempt3'))
RECEIPTS = ('FETCH_RECEIPT.json', 'FETCH_RETRY_RECEIPT.json', 'FETCH_ATTEMPT3_RECEIPT.json')
OUT = BASE/'private-inputs/davis-video-v2-20261229-complete-collection-v3'
PLAN = BASE/'private-inputs/davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA = '7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
FIRST_SHA = 'cf55d6326bc321eaf9f5a8b206635bdf79e267c3f707fb6a8c3ce61988967f31'
SECOND_SHA = '172163a8467951518aa02577673ffdd3510468675cd0821e84ee09fe2c2e6fe7'
WORKER_SHA = 'd47de73847610aa1bc960a8fcfa3a4e9bc3ae44a42a312c146962ed0e8f37ef3'
SECOND_DRIVER_SHA = 'd035a84dcdca8dd5803a7f1ffbab594b58c22f2c8a80af592aaa527262392e49'
THIRD_DRIVER_SHA = '96deea6d2a1376d3d40f86232a18d599a01e0b6f5665b90381b5fdb6f4af4aff'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--third-receipt-sha256', required=True)
    args = parser.parse_args()
    hashes = (FIRST_SHA, SECOND_SHA, args.third_receipt_sha256)
    raw_receipts = [(root/name).read_bytes() for root, name in zip(ROOTS, RECEIPTS)]
    plan_raw = PLAN.read_bytes()
    if tuple(map(sha, raw_receipts)) != hashes or sha(plan_raw) != PLAN_SHA:
        raise ValueError('immutable attempts or plan')
    attempts = [json.loads(raw) for raw in raw_receipts]
    first, second, third = attempts
    plan = json.loads(plan_raw)
    if ([item['completed'] for item in attempts] != [False, False, True]
            or [item['successful_complete_jpegs'] for item in attempts] != [505, 309, 2]
            or first['source_sha256'] != WORKER_SHA
            or second['retry_driver_sha256'] != SECOND_DRIVER_SHA
            or third['retry_driver_sha256'] != THIRD_DRIVER_SHA
            or third['previous_attempts_untouched'] is not True
            or third['second_failed_receipt_sha256'] != SECOND_SHA
            or any(item['plan_sha256'] != PLAN_SHA for item in attempts)
            or any(item['original_failed_receipt_sha256'] != FIRST_SHA for item in attempts[1:])
            or any(item['original_worker_source_sha256'] != WORKER_SHA for item in attempts[1:])):
        raise ValueError('preserved failures plus completed exact remaining-member attempt required')
    results, counts, total = {}, [0, 0, 0], 0
    for capture, description in plan['captures'].items():
        for row in description['frames']:
            name = row['name']
            eligible = [i for i, attempt in enumerate(attempts)
                        if attempt['results'].get(name, {}).get('completed') is True]
            if len(eligible) != 1:
                raise ValueError('exactly one successful immutable source for each planned member')
            index = eligible[0]
            record = attempts[index]['results'][name]
            path = ROOTS[index]/capture/Path(name).name
            if (record['crc32_verified'] is not True or Path(record['path']) != path
                    or path.is_symlink() or path.parent.is_symlink()):
                raise ValueError('selected source receipt identity')
            raw = path.read_bytes()
            if (len(raw) != record['jpeg_bytes'] or sha(raw) != record['jpeg_sha256']
                    or len(raw) != row['uncompressed_bytes'] or zlib.crc32(raw)&0xffffffff != row['crc32']):
                raise ValueError('actual selected JPEG bytes or central CRC changed')
            results[name] = dict(record, source_attempt=index+1)
            counts[index] += 1
            total += len(raw)
    if counts != [505, 309, 2] or len(results) != 816:
        raise ValueError('complete frozen member extent')
    if tuple(sha((root/name).read_bytes()) for root, name in zip(ROOTS, RECEIPTS)) != hashes:
        raise ValueError('original fetch receipts changed during collection')
    OUT.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(schema='hepta.video-v2-complete-jpeg-collection.v2', plan_sha256=PLAN_SHA,
        member_worker_source_sha256=WORKER_SHA, collection_source_sha256=sha(Path(__file__).read_bytes()),
        completed=True, successful_complete_jpegs=816, missing_receipts=[], results=results,
        attempt_receipts=[dict(path=str(root/name), sha256=checksum, completed=item['completed'])
            for root, name, checksum, item in zip(ROOTS, RECEIPTS, hashes, attempts)],
        original_attempts_remain_failed=True, capture_selection_changed=False, pixels_decoded=False,
        model_execution=False, original_jpeg_files_copied=False, complete_jpeg_bytes=total,
        conservative_sum_of_attempt_byte_caps=194*1024*1024,
        network_received_bytes_exactly_known=False,
        network_scope='Original partial requests without receipts remain; JPEG byte sum is not physical network receipt accounting.')
    raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    path = OUT/'COLLECTION_RECEIPT.json'
    with path.open('xb') as handle:
        handle.write(raw)
    print(json.dumps(dict(path=str(path), bytes=len(raw), sha256=sha(raw), complete_jpegs=len(results),
        source_counts=counts, jpeg_bytes=total, pixels_decoded=False)), flush=True)


if __name__ == '__main__':
    main()
