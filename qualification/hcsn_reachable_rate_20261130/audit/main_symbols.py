"""Rehash and search every file of pinned main, including ordinary-runtime symbol references."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from history_ledger import batch_read


def main(repo,ledger,output):
    sha='ba8f68bf75d2cefd8238a6af7fac6f626796b0e7'
    records=subprocess.check_output(['git','-C',str(repo),'ls-tree','-rzl',sha]).split(b'\0')
    paths=collections.defaultdict(list)
    for record in filter(None,records):
        header,name=record.split(b'\t',1);mode,kind,oid,size=header.split()
        if kind!=b'blob':raise ValueError(kind)
        paths[oid].append(name.decode())
    expected={line[:40]:line.split(b'\t')[2].decode() for line in gzip.decompress(ledger.read_bytes()).splitlines()}
    marker=rb'hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk'
    patterns=[marker,b'hepta_spiking',b'HcsnTaskFlowDriver',b'prepare_hcsn_publication_v1',b'plan_hcsn_interval_v1',b'commit_hcsn_batch_v1']
    hits={p.decode():[] for p in patterns};totals=[0,0]
    def add(oid,kind,raw):
        if kind!=b'blob' or expected[oid]!=hashlib.sha256(raw).hexdigest():raise ValueError(oid)
        totals[0]+=len(raw);totals[1]+=(b'\0' not in raw)
        if b'\0' in raw:return
        for p in patterns:
            if re.search(p,raw,re.I):
                hits[p.decode()].extend(paths[oid])
    with tempfile.TemporaryDirectory() as temp:batch_read(repo,sorted(paths),Path(temp)/'oids',add)
    output.write_text(json.dumps({'commit':sha,'path_count':sum(map(len,paths.values())),'raw_content_rehashed':len(paths),'raw_bytes':totals[0],'nul_free':totals[1],'case_insensitive_text_matches':{k:sorted(v) for k,v in hits.items()}},indent=2)+'\n')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path);p.add_argument('tip_ledger',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();main(a.repo,a.tip_ledger,a.output)
