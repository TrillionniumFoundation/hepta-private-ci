"""Reconstruct the updated reference advertisement and tip content ledger from two pinned baselines."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path


def checked(raw,digest):
    if hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError('invalid SHA-256')
    return raw


def input_bytes(p):
    data=p.read_bytes()
    return gzip.decompress(data) if data[:2]==b'\x1f\x8b' else data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prior-ref-tsv',required=True,type=Path)
    p.add_argument('--prior-blob-ledger',required=True,type=Path)
    p.add_argument('--receipt',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    summary=json.loads((a.receipt/'counts.json').read_text())
    refs={name:oid for oid,name in (line.split('\t') for line in input_bytes(a.prior_ref_tsv).decode().splitlines())}
    for line in csv.DictReader((a.receipt/'ref_changes.tsv').open(),delimiter='\t'):
        ref,old,new=line['ref'],line['old'],line['new']
        if refs.get(ref,'-')!=old:
            raise ValueError(ref)
        if new=='-':
            del refs[ref]
        else:
            refs[ref]=new
    ad=''.join(f'{refs[k]}\t{k}\n' for k in sorted(refs)).encode()
    checked(ad,summary['advertisement_sha256'])
    (a.out/'live_advertisement.tsv').write_bytes(ad)
    data=checked(input_bytes(a.prior_blob_ledger),'7f6b548b044f778dc46091a239a90b5675c9c13955770d5be3b4ef389e0b7ffe')
    rows={line[:40]:line for line in data.splitlines(keepends=True)}
    for oid in (a.receipt/'removed-blob-oids.txt').read_bytes().splitlines():
        del rows[oid]
    for row in (a.receipt/'new-blob-rows.tsv').read_bytes().splitlines(keepends=True):
        if row[:40] in rows:
            raise ValueError('duplicate content')
        rows[row[:40]]=row
    current=checked(b''.join(rows[key] for key in sorted(rows)),summary['ledger_sha256'])
    (a.out/'current-blobs-identity.tsv.gz').write_bytes(gzip.compress(current,mtime=0))
    print('Verified',len(refs),'reference records and',len(rows),'tip content identities.')


if __name__=='__main__':
    main()
