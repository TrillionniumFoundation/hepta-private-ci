"""Bound model frames and real native consumer receipts. No raw text or answers in a receipt."""
import subprocess,struct,json
from pathlib import Path
from material import ROUTES,sha,blob
STEPS=('root',*ROUTES,'merged','split_again','root','merged','root')


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def run(binary,cwd,mode,frame):
    p=subprocess.run([binary,mode],cwd=cwd,input=frame,capture_output=True,timeout=120)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-600:])
    return json.loads(p.stdout)


def frame(tables,number,review,tag):
    role=STEPS[number-1]
    want=review['sources'][role]
    raw=(tables/(role+'.in')).read_bytes()
    require(sha(raw)==want['receipt']['input'],'input')
    boundary=bytes.fromhex(sha(blob([number,role,tag,want['raw']])))
    return b'LCO1'+struct.pack('<Q',number)+boundary+bytes.fromhex(want['image'])+raw


def directory(folder):
    return {f.name:sha(f.read_bytes()) for f in folder.iterdir() if f.is_file()}


def check(out,expected,cold):
    v=out['proof']
    require(out['authority'] is False,'permissions')
    require(out['replayed']==expected['count'],'reads')
    require(out['calls']==(0 if cold else expected['count']),'calls')
    require(v['actions']==expected['actions'] and v['drives']==expected['drives'],'output')
    spike=v['spike'].pop('actions')
    if cold:
        require(spike==sha(b''),'recovery')
    else:
        require(spike==v['actions'] and out['q44']==expected['q44'],'live independent')
    return v


def generate(stage,binary,review):
    tables=stage/'tables'
    archive=stage/'archive'
    archive.mkdir()
    results={}
    tag=sha(blob(review))
    for number,role in enumerate(STEPS,1):
        if role=='split_again':
            continue  # Reopen the six existing child archives. Do not relabel them.
        expected=review['sources'][role]
        folder=archive/str(number)
        folder.mkdir()
        payload=(tables/(role+'.col')).read_bytes()
        require(sha(payload)==expected['image'],'image')
        (folder/'table.col').write_bytes(payload)
        req=frame(tables,number,review,tag)
        proof=check(run(binary,folder,'write',req),expected['receipt'],False)
        files=directory(folder)
        check_again=check(run(binary,folder,'read',req),expected['receipt'],True)
        require(proof==check_again and files==directory(folder),'reopened')
        require(proof['table']==expected['image'] and proof['frontier']==sha(req[12:44]),'scope')
        results[str(number)]=dict(files=files,proof=proof,frame=sha(req),role=role)
    for old,new in [(1,10),(1,12),(8,11)]:
        first=results[str(old)]['proof']
        again=results[str(new)]['proof']
        require(all(first[x]==again[x] for x in ('table','actions','trace','drives')),'restoration')
        require(all(first[x]!=again[x] for x in ('states','definition','frontier')),'not fresh')
        require(first['spike']['eligibility']==again['spike']['eligibility'],'eligibility')
        require(first['spike']['binding']!=again['spike']['binding'],'binding')
    return dict(release=tag,binary=sha(binary.read_bytes()),records=results)


def open_cold(stage,binary,catalog,number,review):
    rec=catalog['records'][str(number)]
    folder=stage/'archive'/str(number)
    require(directory(folder)==rec['files'] and rec['role']==STEPS[number-1],'files')
    require(sha(blob(review))==catalog['release'] and sha(binary.read_bytes())==catalog['binary'],'changed')
    req=frame(stage/'tables',number,review,catalog['release'])
    require(sha(req)==rec['frame'],'frame')
    expected=review['sources'][rec['role']]['receipt']
    result=check(run(binary,folder,'read',req),expected,True)
    require(result==rec['proof'] and directory(folder)==rec['files'],'record')
    return result


def latest(stage,binary,catalog,number,review,scope):
    # On a complete private copy resume both real journals by one step, then cold-read again.
    # Publication state always refers to the immutable archive and never to this copy.
    import shutil,tempfile
    t=stage/'tables'
    role=STEPS[number-1]
    expected=review['probes'][role][scope]
    sample=(t/(role+'-'+scope+'.extra')).read_bytes()
    require(sha(sample)==expected['input'] and len(sample)==9,'extra')
    req=frame(t,number,review,catalog['release'])
    folder=stage/'archive'/str(number)
    rec=catalog['records'][str(number)]
    with tempfile.TemporaryDirectory(dir=stage) as trial:
        copy=Path(trial)/'branch'
        shutil.copytree(folder,copy)
        require(directory(copy)==rec['files'],'copy')
        result=run(binary,copy,'extend',req[:76]+sample)
        require(result['authority'] is False and result['before']==(len(req)-76)//9,'not resumed')
        require(all(result[k]==expected[k] for k in ['actions','drives','q44']),'different from HIA')
        reopened=run(binary,copy,'read',req+sample)
        require(reopened['authority'] is False and reopened['calls']==0 and
            reopened['replayed']==result['after']==result['before']+1,'recovery')
        before=rec['proof']
        after=reopened['proof']
        require(after['states']!=before['states'] and after['spike']['anchor']!=before['spike']['anchor'],
                'did not advance')
    require(directory(folder)==rec['files'],'changed active')
    return result['after']
