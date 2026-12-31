"""Closed arithmetic, sorting and exact readback over one already-attached Droidloom target."""
import subprocess,hashlib,re
def check(t):
    if not t:raise ValueError('android task mismatch')
def run(cases):
    check(type(cases)==list and 1<=len(cases)<=32)
    xs=[];target=[]
    for row in cases:
        check(type(row)==list and len(row)==4)
        a,op,b,y=row
        check(op in ['+','-','*','/'] and all(re.fullmatch(r'0|[1-9][0-9]{0,3}',v) for v in (a,b,y)))
        check(op!='/' or int(b)>0 and int(a)%int(b)==0)
        xs.append(a+op+b);target.append(y)
    def adb(args,inputbytes=b''):
        p=subprocess.run(['adb']+args,input=inputbytes,capture_output=True,timeout=15)
        check(p.returncode==0 and not p.stderr and len(p.stdout)<4096)
        return p.stdout
    check(adb(['get-state']).strip()==b'device')
    def call(t,data=b''):return adb(['shell','-T']+t,data)
    check(call(['getprop','ro.hardware']).strip()==b'droidloom')
    results=call(['bc'],('\n'.join(xs)+'\nquit\n').encode())
    check(results==('\n'.join(target)+'\n').encode())
    ordered=call(['sort','-n'],results)
    check(ordered==('\n'.join(sorted(target,key=int))+'\n').encode())
    digest=call(['sha256sum'],ordered).split()[0].decode('ascii')
    check(digest==hashlib.sha256(ordered).hexdigest())
    return dict(target='Droidloom',ok=True,method='ADB stdin',count=len(xs),
           results=results.decode().splitlines(),sorted_digest=digest,external_app_ui=False,
           file_created=False)
