"""Observe documents and object identities only. No execution of upstream files."""
from pathlib import Path
import hashlib,json,re,sys
D=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def get(p):return json.loads((D/p).read_bytes())
def need(ok,s):
    if not ok:raise ValueError(s)
def obj(folder,name,row):
    b=(D.parent/folder/name).read_bytes()
    need(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==row['sha'] and len(b)==row['size'],name)
    return b
def project():
    inv=get('paths443.json')
    parts=get('../work441/projection441.json')
    files={}
    for item in inv['hepta']:
        obj('local443',item['path'],item)
    for item in inv['chain']:
        name=item['path']
        b=obj('src443',name,item)
        files[name]=dict(bytes=len(b),digest=sha(b),lines=len(b.splitlines()))
    a=parts['plan_prior_metadata']
    raw=obj('src443',a['path'],inv['chain'][0])
    text=raw.decode()
    lines=raw.splitlines(keepends=True)
    links={}
    nms=['CELL_LOCAL_DECISION_COMPLETED_USE_V1','CELL_PROPOSAL_RETENTION_V1',
      'MODEL_EVOLUTION_V5','MODEL_TASK_WINDOWS_V1','CELL_P2P_V1',
      'CELL_COMPLETE_VERSION_V1','CELL_PROVIDER_DISCOVERY_DEV_V1','CELL_CUSTODY_CONTINUATION_V1',
      'FOUR_PROPOSITIONS_EVIDENCE_VIEW_V1']
    for entry in nms:
        target=next(p for p in files.keys()|parts['files'].keys() if p.endswith('/'+entry+'.md'))
        path=target.replace('docs/development/','') if target.startswith('docs/development/') else '../'+target[5:]
        marker=('('+path+')').encode()
        loc=[i for i,s in enumerate(lines,1) if marker in s]
        need(loc,entry)
        links[entry]=dict(target=target,rows=loc,digest=sha(b''.join(lines[i-1] for i in loc)))
    def span(a,b):
        return dict(rows=[a,b],sha256=sha(b''.join(lines[a-1:b])))
    return dict(documents=files,utf16_units=len(text.encode('utf-16-le'))//2,
        h2=sum(s.startswith('## ') for s in text.splitlines()),crosslinks=links,
        claims=[span(*x) for x in ((7,16),(4946,4954),(12242,12248),(12258,12265),(13445,13453))])
if __name__=='__main__':print(json.dumps(project(),sort_keys=True,indent=2))
