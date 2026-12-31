"""Android file task in one new scratch directory, no app or device settings touched."""
import subprocess,sys,hashlib,re,json
from collections import Counter

def demand(ok):
    if not ok:
        raise ValueError("check failed")

def execute(doc,receipt):
    rows=doc["rows"]
    demand(len(rows)==receipt["rows"] and receipt["source"]==doc["source"])
    demand(receipt["reopen"] and receipt["removed"] and receipt["pdf_ok"])
    for a in rows:
        demand(len(a)==4 and all(re.fullmatch(pattern,x) for pattern,x in zip(
            [r"[A-Za-z]+(?: [A-Za-z]+)*",r"[A-Z]{2}",r"(?:AS|EU|OC|NA|SA|AF)",r"[A-Z]{3}"],a,strict=True)))
    digest=lambda x:hashlib.sha256(x).hexdigest()
    csv="".join(",".join(r)+"\n" for r in rows).encode('ascii')
    demand(digest(csv)==receipt["body"])
    # No discovery or pairing. Use just one already connected, ready target.
    def adb(args,data=b''):
        result=subprocess.run(['adb',*args],input=data,capture_output=True,timeout=12)
        demand(result.returncode==0)
        return result.stdout
    targets=[s.split() for s in adb(['devices']).decode().splitlines()[1:] if s.strip()]
    demand(len(targets)==1 and len(targets[0])==2 and targets[0][1]=='device')
    target=targets[0][0]
    shell=lambda command,data=b'':adb(['-s',target,'shell','-T',command],data)
    sdk=shell("getprop ro.build.version.sdk").decode().strip()
    abi=shell("getprop ro.product.cpu.abi").decode().strip()
    demand(sdk.isdigit() and abi in ('x86_64','x86','arm64-v8a','armeabi-v7a'))
    base=shell("umask 077; mktemp -d /data/local/tmp/hepta-XXXXXXXX").decode().strip()
    demand(bool(re.fullmatch(r'/data/local/tmp/hepta-[A-Za-z0-9]{8}',base)))
    try:
        run=lambda s,data=b'':shell("cd "+base+" && umask 077 && "+s,data)
        run('cat > in.csv',csv)
        demand(run('cat in.csv')==csv)
        run("cut -d, -f3 in.csv > regions && LC_ALL=C sort regions > ordered && uniq -c ordered > totals")
        run("LC_ALL=C sort -t, -k3,3 -k1,1 in.csv > report.csv")
        raw=run("cat report.csv")
        demand(raw=="".join(",".join(r)+"\n" for r in sorted(rows,key=lambda v:(v[2],v[0]))).encode("ascii"))
        counts=run("cat totals").decode("ascii").strip().splitlines()
        pairs=[r.split() for r in counts]
        observed={key:int(n) for n,key in pairs}
        demand(len(observed)==len(pairs) and observed==Counter(a[2] for a in rows))
        proof=dict(sdk=int(sdk),abi=abi,source=doc['source'],input_sha256=digest(csv),rows=len(rows),
                   observed=observed,sorted_sha256=digest(raw),app_launches=0)
    finally:
        shell("cd "+base+" && rm -f in.csv regions ordered totals report.csv && cd /data/local/tmp && rmdir "+base)
        shell("test ! -e "+base)
    return dict(proof,removed=True)

if __name__=="__main__":
    packet=json.load(sys.stdin)
    print(json.dumps(execute(*packet),sort_keys=True))
