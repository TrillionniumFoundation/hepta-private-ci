"""One fresh synthetic Android directory. Reopen each state in a separate shell. No app or settings."""
import json,hashlib,sys,subprocess,re

def demand(v):
    if not v:
        raise ValueError('state mismatch')

def digest(v):
    return hashlib.sha256(json.dumps(v,separators=(',',':')).encode('ascii')).hexdigest()

def execute(pc):
    req=pc['request']
    demand(pc['plan']==digest(req)=='e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c')
    demand(pc['removed'] and pc['formulas']==18 and pc['reopened']==3)
    demand(pc['wire']=='9efa092f28de734001ea64b501ae40b8325823df1e848b1eaa997a4cbb32bad2' and pc['source']=='5949ffd829632fbf9014615048f80d8cfd63e2cd4dc18290dd1af4c5d8f1d1ea')
    states=[[[k,x,y if on else x,y-x if on else 0] for k,x,y in req] for on in (False,True,False)]
    receipts=[digest(v) for v in states]
    demand(receipts==[pc['before'],pc['saved'],pc['inverse']])
    demand(pc['sums']==[sum(r[2] for r in v) for v in states]==[600,860,600])
    def render(v):
        return ''.join('%s,%d,%d,%d\n'%tuple(r) for r in v).encode('ascii')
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
        def reopen():
            raw=run('cat regional.csv')
            return [[key,int(x),int(y),int(z)] for key,x,y,z in
                    (line.split(',') for line in raw.decode('ascii').splitlines())]
        run('cat > regional.csv',render(states[0]))
        actual=[reopen()]
        demand(actual==[states[0]])
        # Each update checks the previous entire document inside the same shell that replaces it.
        # Private one-writer fixture only. No claim of atomic compare-and-swap across writers.
        def change(expected,next_rows,stale=False):
            run('cat > expected.csv',render(expected))
            run('cat > staging.csv',render(next_rows))
            result=run('if cmp -s regional.csv expected.csv; then mv staging.csv regional.csv && echo "ok"; else echo "blocked"; fi')
            demand(result==(b'blocked\n' if stale else b'ok\n'))
            return reopen()
        actual.append(change(actual[0],states[1]))
        demand(actual[1]==states[1])
        demand(change(actual[0],states[1],True)==states[1])
        wrong=[r[:] for r in actual[1]]
        wrong[2][2],wrong[3][2]=wrong[3][2],wrong[2][2]
        for r in wrong:
            r[3]=r[2]-r[1]
        demand(sum(v[2] for v in wrong)==860 and wrong!=states[1])
        demand(change(wrong,states[0],True)==states[1])
        actual.append(change(actual[1],actual[0]))
        demand(actual==states and run('cat regional.csv')==render(states[0]))
        proof=dict(sdk=int(sdk),abi=abi,app_launches=0,plan=pc['plan'],digests=[digest(v) for v in actual],
                   sums=[sum(r[2] for r in v) for v in actual],stale_refused=2,inverse_bytes=True)
    finally:
        shell("cd "+base+" && rm -f regional.csv expected.csv staging.csv && cd /data/local/tmp && rmdir "+base)
        shell("test ! -e "+base)
    return dict(proof,removed=True)

if __name__=='__main__':
    print(json.dumps(execute(json.load(sys.stdin)),sort_keys=True))
