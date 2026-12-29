"""Read only sanitized sizes from the existing pair A diagnostic journal."""
from pathlib import Path
from hashlib import sha256
import base64,sys,json
def sha(raw):return sha256(raw).hexdigest()
def must(o,m):
    if not o:raise ValueError(m)
if __name__=='__main__':
    source,journal=[Path(k).absolute() for k in sys.argv[1:]]
    import zlib
    a,b=(source).read_bytes().split()
    v=zlib.decompress(base64.b64decode(b,validate=True))
    must(a.decode()==sha(v)=='2d6824d57876b488dbe7430def78cb272ff28592854dbe376cfa868a55758f43','capture')
    records=[]
    for r in json.loads(v)['rows']:
        if r['arm']!='T':continue
        i=r['slot']
        folder=journal
        name=f'LocalTrial{i:02d}'
        checked=folder/(name+'.checked')
        charge=folder/'actor'/name/'charge.json'
        must(checked.resolve()==checked and charge.resolve()==charge and sha(checked.read_bytes())==r['replay_sha'],'signed batch')
        t=json.loads(charge.read_bytes())['template']
        images=t['lengths']
        must(len(images)==2 and all(type(x)is int and x>0 for x in images),'images')
        n=r['costs']['lanes']
        must(t['seals']==15 and t['wall_ns']==r['costs']['template_builder_ns'],'template')
        records.append(dict(slot=i,lanes=n,images=images,seals=t['seals'],replay=r['replay_sha'],
            charge_sha256=sha(charge.read_bytes()),removed_user_copy_bytes=n*sum(images),
            retained_private_install_bytes=n*(8*images[0]+4*images[1])))
    must(len(records)==5,'five arms')
    d=dict(source=a.decode(),rows=records,qualification=False,reported_unmeasured=True)
    print(json.dumps(d,sort_keys=True,indent=2))
