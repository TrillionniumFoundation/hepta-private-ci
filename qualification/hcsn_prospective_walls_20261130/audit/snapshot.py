"""Read one immutable shallow Git snapshot and enumerate its live remote references."""
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import tempfile

REPO = "https://github.com/TrillionniumFoundation/hepta-private-ci.git"
MAIN = "67303c23bf170fc0d9193865455efd0d262e9e1b"
TERM = re.compile(rb"hcsn|hepta continuous spiking|he[-_ ]xiong|continuous[-_ ]free[-_ ]boundary|rollover risk and credit risk",re.I)
def snapshot():
    with tempfile.TemporaryDirectory(prefix="hcsn-snapshot-") as directory:
        def git(*args):
            return subprocess.check_output(["git","-C",directory,*args],timeout=550)
        git("init","--bare","--quiet")
        git("-c","protocol.version=2","fetch","--depth=1","--no-tags",REPO,MAIN)
        records=[entry.split(b"\t",1) for entry in git("ls-tree","-rlz",MAIN).rstrip(b"\0").split(b"\0")]
        mapping=collections.defaultdict(list)
        for meta,path in records:
            mode,kind,oid,size=meta.split()
            assert kind==b'blob'
            mapping[oid.decode()].append((os.fsdecode(path),int(size)))
        rows=[]
        matches=[]
        with tempfile.TemporaryFile() as names:
            for oid in sorted(mapping):
                names.write((oid+"\n").encode())
            names.seek(0)
            child=subprocess.Popen(['git','-C',directory,'cat-file','--batch'],stdin=names,stdout=subprocess.PIPE)
            for oid in sorted(mapping):
                header=child.stdout.readline().strip().split()
                assert header[:2]==[oid.encode(),b'blob']
                size=int(header[2])
                assert all(n==size for _,n in mapping[oid])
                raw=child.stdout.read(size)
                assert child.stdout.read(1)==b'\n'
                assert hashlib.sha1(b'blob '+str(size).encode()+b'\0'+raw).hexdigest()==oid
                rows.append((oid,size,hashlib.sha256(raw).hexdigest()))
                if b'\0' not in raw and TERM.search(raw): matches.extend(p for p,_ in mapping[oid])
            assert child.wait()==0
        refs=git('ls-remote',REPO)
    count=collections.Counter()
    advertised_main=None
    for line in refs.splitlines():
        oid,n=line.decode().split('\t')
        if n=='refs/heads/main': advertised_main=oid
        if n.endswith('^{}'): count['peeled']+=1
        elif n.startswith('refs/heads/'): count['branches']+=1
        elif n.startswith('refs/tags/'): count['tags']+=1
        elif n.startswith('refs/pull/'): count['pr_'+n.split('/')[-1]]+=1
        else: count['other']+=1
    digest=hashlib.sha256(''.join('%s\t%s\t%s\n'%row for row in rows).encode()).hexdigest()
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),main=MAIN,
                advertised_main=advertised_main,paths=len(records),distinct_blobs=len(rows),
                distinct_bytes=sum(size for _,size,_ in rows),sorted_oid_size_sha256_ledger_sha256=digest,
                marker_paths=sorted(matches),ref_counts=count,advertisement_lines=len(refs.splitlines()),
                advertisement_sha256=hashlib.sha256(refs).hexdigest())
if __name__=='__main__':
    print(json.dumps(snapshot(),sort_keys=True))
