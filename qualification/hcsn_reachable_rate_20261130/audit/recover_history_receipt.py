"""Rebuild the complete ancestor-inclusive blob ledger from two immutable prior results."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import zipfile
from recover_tip_receipt import checked, input_bytes


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prior-history-zip',type=Path,required=True)
    p.add_argument('--tip-ledger',type=Path,required=True)
    p.add_argument('--receipt',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    with zipfile.ZipFile(a.prior_history_zip) as z:
        old=checked(z.read('audit_frontier/whole-history/blobs.tsv.gz'),'521dcfa86d2f027ba6d86fdc834398a71e42d675b8463e1ecba79de14772a7fd')
    rows={r[:40]:r.rsplit(b'\t',1)[0]+b'\n' for r in gzip.decompress(old).splitlines()}
    for oid in (a.receipt/'removed-history-blob-oids.txt').read_bytes().splitlines():
        del rows[oid]
    tips=checked(input_bytes(a.tip_ledger),'b1d60eabc037a5b9616b752e89cfa8fde7ff1b52f6896ea21885a3a16de243d4')
    for r in tips.splitlines(keepends=True):
        if r[:40] in rows and rows[r[:40]]!=r:
            raise ValueError(r[:40])
        rows[r[:40]]=r
    for r in (a.receipt/'extra-historical-blob-rows.tsv').read_bytes().splitlines(keepends=True):
        if r[:40] in rows:
            raise ValueError('unexpected duplicate')
        rows[r[:40]]=r
    summary=json.loads((a.receipt/'history_counts.json').read_text())
    payload=b''.join(rows[k] for k in sorted(rows))
    checked(payload,summary['history_blob_ledger_sha256'])
    a.out.write_bytes(gzip.compress(payload,compresslevel=1,mtime=0))
    print('Reconstructed',len(rows),'historical content identities.')


if __name__=='__main__':
    main()
