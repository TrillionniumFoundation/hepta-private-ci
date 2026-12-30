"""Offline JVM, Android DEX build and exact rejection controls. Does not connect to a device."""
from pathlib import Path
from hashlib import sha256
import base64,sys,tempfile,zlib,subprocess,json,os,struct,zipfile
HERE=Path(__file__).resolve().parent
BANK=HERE.parent/'knowledge_distill'


def need(condition):
    if not condition:
        raise ValueError('cue edit invariant')


def tag(b):
    return sha256(b).hexdigest()


def data():
    parts=[]
    for p in (BANK/'KEYS.i32.z.base64',HERE/'DELTA.z.base64',BANK/'TEST.i32.z.base64'):
        parts.append(zlib.decompress(base64.b64decode(p.read_bytes().strip(),validate=True)))
    return b''.join(parts)


def verify(result):
    need(result['ok'] and result['authority']=='DENY_ALL')
    need(result['parent']==result['restored']==([0,1,2,3,4,5,6,7,-1,9]*2))
    need(result['child']==list(range(10))*2)
    # Compute the expected finite relation, including both authored and variant probes.
    oracle=bytearray()
    for a in range(20):
        for b in range(20):
            for c in range(20):
                new=a%10 if a%10==b%10==c%10 else 255
                old=(5 if a%10==8 else a%10)
                old=old if old==b%10==c%10 else 255
                oracle.extend((old,old if old!=255 else new))
    need(result['pair_digest']==tag(oracle))
    need(sum(v!=255 for v in oracle[::2])==result['all_old'])
    need(sum(v!=255 for v in oracle[1::2])==result['all_new'])


def run():
    raw=data()
    need(len(raw)==321097)
    out=HERE/'.build'
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as d:
        tmp=Path(d)
        def call(*argv,input_bytes=b''):
            env=dict(os.environ,TMPDIR=d,JAVA_TOOL_OPTIONS='-XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 -XX:-UsePerfData -Duser.home='+d+' -Djava.io.tmpdir='+d)
            return subprocess.run(argv,input=input_bytes,cwd=d,capture_output=True,check=True,timeout=155,env=env).stdout
        name='HeptaCue'
        src=HERE/(name+'.java')
        cl=tmp/(name+'.class')
        call('javac','--release','8','-g:none','-encoding','US-ASCII','-d',d,str(src))
        call('d8','--min-api','26','--release','--output',d,str(cl))
        dex=(tmp/'classes.dex').read_bytes()
        need(dex.startswith(b'dex\n') and struct.unpack_from('<I',dex,96)[0]==1)
        jar=tmp/(name+'.jar')
        with zipfile.ZipFile(jar,'x') as z:
            z.writestr(zipfile.ZipInfo('classes.dex',(1980,1,1,0,0,0)),dex)

        def read(r,*args):
            return call('java','-XX:-UsePerfData','-cp',d,name,*args,input_bytes=r)
        reply=read(raw)
        result=json.loads(reply)
        verify(result)
        invalid=[b'',raw[:-1],raw+b'X']
        for i in (0,184320,184328,184341,228936,228937,len(raw)-1):
            invalid.append(raw[:i]+bytes([raw[i]^1])+raw[i+1:])
        denied=dict(authority='DENY_ALL',ok=False)
        for sample in invalid:
            need(json.loads(read(sample))==denied)
        need(json.loads(read(raw,'unexpected'))==denied)
        need(read(raw)==reply)
        saved=out/jar.name
        if saved.exists(): need(saved.read_bytes()==jar.read_bytes())
        else: saved.write_bytes(jar.read_bytes())
        return dict(java=call('javac','--version').decode().strip(),d8=call('d8','--version').decode().split(' (')[0].strip(),
                    source=tag(src.read_bytes()),frame=tag(raw),dex=tag(dex),jar=tag(jar.read_bytes()),
                    stdout=tag(reply),invalid=len(invalid)+1,valid=2,result=result)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
