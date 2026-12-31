"""Compare actual unique emissions with the blind Android fixture. Host only."""
from pathlib import Path
import json,hashlib,struct,sys,io
def sha(b):return hashlib.sha256(b).hexdigest()
def trace(fixture,blind,receipt,emission):
    raw=fixture.read_bytes()
    key=json.loads(blind.read_bytes());installed=json.loads(receipt.read_bytes())
    out=json.loads(emission.read_bytes())
    assert key['packet']==sha(raw)==installed['build']['packet']==installed['score']['packet_sha256']
    assert installed['device']['uninstalled'] and installed['device']['success'] and installed['score']['primary_matched']
    f=io.BytesIO(raw)
    assert f.read(8)==b'GRD3101\n'
    f.read(4*97*4)
    count=lambda:struct.unpack('>I',f.read(4))[0]
    blobs=[]
    for _ in range(count()):
        j=f.read(1)[0];n=count();b=f.read(n)
        assert len(b)==n
        blobs.append((j,dict(bytes=n,sha256=sha(b))))
    assert count()==len(key['rows'])
    direct=[]
    for row in key['rows']:
        idx=struct.unpack('>4I',f.read(16))
        if row['group']=='direct':
            i=row['event'];direct.append(i)
            assert row['values']==[i]*4 and out['emitted'][i]==[i]*6
            for j,name in enumerate(('text','png','mp4','wav')):
                assert blobs[idx[j]]==(j,out['products'][i][name])
    assert not f.read()and sorted(direct)==[0,1,2,3]
    return dict(packet=sha(raw),emission=sha(emission.read_bytes()),assets_verified=4*len(direct),
          decoder='MediaCodec',receipt=sha(receipt.read_bytes()),source_classes=len(direct))
if __name__=='__main__':print(json.dumps(trace(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
