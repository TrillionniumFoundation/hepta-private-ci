"""Verify exact Git, publication, freeze and packed-source identities offline.
Never executes the archived compiler, solver, or candidate.
"""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
import ast,json,sys
BASE='research/ndu_portfolio_continuation_20261229/continuous_ndu_control_v1'
TIP='6b1c5f943748344b708a6752b5294dde3cdde307'
MANIFEST='d89f9c7fa911c9b3079b017269c767e05f3f57f42b62e0f5deae9e1ceedea126'
def sha(b):return sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError('identity')
def audit(root):
    def read(n):
        path=root/n
        need(not path.is_symlink() and path.resolve().is_relative_to(root.resolve()))
        return path.read_bytes()
    def doc(key):return json.loads(read(key+'_V1.json'))
    raw=read('PUBLICATION_MANIFEST_V1.json')
    need(sha(raw)==MANIFEST)
    data=json.loads(raw)
    need(data['namespace']==BASE and data['source_only'] and not data['scientific_execution'])
    types=Counter()
    size=0
    refs={}
    for r in data['files']:
        n=r['relative_path']
        need(n.startswith(BASE+'/'))
        k=n[len(BASE)+1:]
        b=read(k)
        need(k not in refs and len(b)==r['bytes'] and sha(b)==r['sha256'])
        need(sha1(b'blob %d\0'%len(b)+b).hexdigest()==r['git_blob_sha1'])
        b.decode('utf8')
        ext=Path(k).suffix
        if ext=='.py':ast.parse(b)
        if ext=='.json':json.loads(b)
        refs[k]=(len(b),sha(b))
        size+=len(b)
        types[ext]+=1
    need(size==data['total_bytes_excluding_manifest']and len(refs)==data['file_count_excluding_manifest']==25)
    def matches(x):
        need(refs[x['relative_path']]==(x['bytes'],x['sha256']))
    frozen=doc('SOURCE_FREEZE')
    need(frozen['status']=='SOURCE_ONLY' and frozen['files']==doc('SOURCE_READBACK')['files'])
    for x in frozen['files']:matches(x)
    pins=doc('SOURCE_PINS')['pins']
    for x in pins:matches(x['local_copy'])
    blobs=[]
    def walk(item):
        if type(item)is list:
            for a in item:walk(a)
        if type(item)is dict:
            if {'bytes','sha256','text'}<=set(item):
                z=item['text'].encode()
                need((len(z),sha(z))==(item['bytes'],item['sha256']))
                blobs.append(sha(z))
            for a in item.values():walk(a)
    walk(doc('AUTHOR_INPUT'))
    selfcheck=doc('SELF_CHECK')
    review=doc('reviews/INDEPENDENT_MATH_REVIEW')
    acceptance=doc('reviews/ROOT_SOURCE_ACCEPTANCE')
    need(len(selfcheck['checks'])==30 and len(review['checks'])==29)
    need(not review['blockers'] and acceptance['source_only'] and acceptance['accepted'])
    return dict(commit=TIP,namespace=BASE,manifest=sha(raw),files=26,
           bytes=size+len(raw),types_except_manifest=types,freeze=len(frozen['files']),
           pins=len(pins),embedded=len(blobs),packaged=sum(v in {x[1]for x in refs.values()} for v in blobs),
           checks=[len(selfcheck['checks']),len(review['checks'])],upstream_source_only=True,
           source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(audit(Path(sys.argv[1])),indent=1,sort_keys=True))
