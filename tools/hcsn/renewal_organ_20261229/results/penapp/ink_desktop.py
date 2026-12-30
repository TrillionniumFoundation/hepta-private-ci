"""Build and independently run the Java consumer before the Android test."""
from pathlib import Path
import hashlib,sys,subprocess,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ink_build import build,sha
HERE=Path(__file__).resolve().parent
def run(binary,expected,out):
    if sha(binary)!=expected['input']:raise ValueError('packet')
    out.mkdir(mode=0o700)
    classes=out/'classes'
    classes.mkdir()
    row=out/'page.bin'
    subprocess.run(['javac','-d',classes,HERE/'Ink.java'],check=True,capture_output=True)
    v=subprocess.run(['java','-Xmx256m','-cp',classes,'org.hepta.ink.Ink',binary,row],capture_output=True,check=True,timeout=180)
    heads,trace,muted,seconds=v.stdout.decode().splitlines()
    data=row.read_bytes()
    if len(data)!=expected['rows']*8 or max(data)>9:raise ValueError('table')
    h=[hashlib.sha256(data[i::8]).hexdigest()for i in range(8)]
    if h!=expected['heads'] or h!=heads.split('-') or sum(data[7::8])!=expected['total']:raise ValueError('predictions')
    if trace!=expected['trace'] or muted!=expected['muted']:raise ValueError('states')
    apk=build(binary,out/'ink.apk')
    with (out/'build.json').open('x') as f:f.write(json.dumps(apk,sort_keys=True,indent=1)+'\n')
    return dict(suite=sha(Path(__file__)),input=sha(binary),seconds=float(seconds),heads=h,
           trace=trace,muted=muted,rows=len(data)//8,total=sum(data[7::8]),table=sha(row),build=apk)
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes()),Path(sys.argv[3])),sort_keys=True,indent=1))
