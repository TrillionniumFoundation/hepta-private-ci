"""Bind two unchanged fetch attempts into one complete identity manifest; no JPEG copy."""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

BASE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
FIRST=BASE/'private-inputs/davis-video-v2-20261229-jpegs-v1'
SECOND=BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt2'
OUT=BASE/'private-inputs/davis-video-v2-20261229-complete-collection-v2'
PLAN=BASE/'private-inputs/davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA='7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
FIRST_SHA='cf55d6326bc321eaf9f5a8b206635bdf79e267c3f707fb6a8c3ce61988967f31'
WORKER_SHA='d47de73847610aa1bc960a8fcfa3a4e9bc3ae44a42a312c146962ed0e8f37ef3'
RETRY_SHA='d035a84dcdca8dd5803a7f1ffbab594b58c22f2c8a80af592aaa527262392e49'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--retry-receipt-sha256',required=True)
    args=parser.parse_args()
    first_raw=(FIRST/'FETCH_RECEIPT.json').read_bytes()
    retry_raw=(SECOND/'FETCH_RETRY_RECEIPT.json').read_bytes()
    plan_raw=PLAN.read_bytes()
    if sha(first_raw)!=FIRST_SHA or sha(plan_raw)!=PLAN_SHA or sha(retry_raw)!=args.retry_receipt_sha256:
        raise ValueError('immutable attempts or plan')
    first,retry,plan=json.loads(first_raw),json.loads(retry_raw),json.loads(plan_raw)
    if (first['completed'] is not False or first['successful_complete_jpegs']!=505
            or retry['completed'] is not True or retry['successful_complete_jpegs']!=311
            or retry['retry_driver_sha256']!=RETRY_SHA or retry['original_worker_source_sha256']!=WORKER_SHA
            or retry['original_failed_receipt_sha256']!=FIRST_SHA):
        raise ValueError('preserved first failure plus complete exact missing-member retry required')
    results={}
    counts={1:0,2:0}
    total=0
    for capture,description in plan['captures'].items():
        for row in description['frames']:
            name=row['name']
            attempt=1 if first['results'].get(name,{}).get('completed') is True else 2
            source=first if attempt==1 else retry
            record=source['results'][name]
            root=FIRST if attempt==1 else SECOND
            path=root/capture/Path(name).name
            if (record['completed'] is not True or record['crc32_verified'] is not True
                    or Path(record['path'])!=path or path.is_symlink()):
                raise ValueError('selected source receipt identity')
            raw=path.read_bytes()
            if (len(raw)!=record['jpeg_bytes'] or sha(raw)!=record['jpeg_sha256']
                    or len(raw)!=row['uncompressed_bytes'] or zlib.crc32(raw)&0xffffffff!=row['crc32']):
                raise ValueError('actual selected JPEG bytes/CRC changed')
            results[name]=dict(record,source_attempt=attempt)
            total+=len(raw)
            counts[attempt]+=1
    if counts!={1:505,2:311} or len(results)!=816:
        raise ValueError('complete frozen member extent')
    OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
    report=dict(schema='hepta.video-v2-complete-jpeg-collection.v1',plan_sha256=PLAN_SHA,
        member_worker_source_sha256=WORKER_SHA,collection_source_sha256=sha(Path(__file__).read_bytes()),
        completed=True,successful_complete_jpegs=816,missing_receipts=[],results=results,
        attempt_receipts=[dict(path=str(FIRST/'FETCH_RECEIPT.json'),sha256=FIRST_SHA,completed=False),
            dict(path=str(SECOND/'FETCH_RETRY_RECEIPT.json'),sha256=args.retry_receipt_sha256,completed=True)],
        original_attempt_remains_failed=True,capture_selection_changed=False,pixels_decoded=False,
        model_execution=False,original_jpeg_files_copied=False,complete_jpeg_bytes=total,
        conservative_sum_of_attempt_byte_caps=192*1024*1024,
        network_received_bytes_exactly_known=False,
        network_scope='Original partial requests without receipts are retained; do not infer physical bytes from complete JPEG sum.')
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (OUT/'COLLECTION_RECEIPT.json').open('xb') as handle:
        handle.write(raw)
    if sha((FIRST/'FETCH_RECEIPT.json').read_bytes())!=FIRST_SHA or sha((SECOND/'FETCH_RETRY_RECEIPT.json').read_bytes())!=args.retry_receipt_sha256:
        raise ValueError('original fetch receipts changed during collection')
    print(json.dumps(dict(path=str(OUT/'COLLECTION_RECEIPT.json'),bytes=len(raw),sha256=sha(raw),
        complete_jpegs=len(results),source_counts=counts,jpeg_bytes=total,pixels_decoded=False)),flush=True)


if __name__=='__main__':
    main()
