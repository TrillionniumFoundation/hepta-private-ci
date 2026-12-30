"""Read published metadata only. No image decode or acquisition request."""
from pathlib import Path
import ast,json,sys,hashlib,collections
ROOT='research/ndu_portfolio_continuation_20261229/natural_inputs/b07_testdev2017_acquisition_v2'
PIN='0c995aecff2f0ea726a9382c76230135c5ccf664'
def need(q):
    if not q:raise ValueError('B07 publication mismatch')
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()
def run(d):
    raw=(d/'PUBLICATION_MANIFEST_V1.json').read_bytes()
    need(git(raw)==PIN)
    data=json.loads(raw)
    types=collections.Counter()
    total=len(raw)
    keys=set()
    for obj in data['files']:
        path=Path(obj['relative_path']).relative_to(ROOT)
        need('..' not in path.parts and path not in keys)
        keys.add(path)
        b=(d/path).read_bytes()
        need((len(b),sha(b),git(b))==(obj['bytes'],obj['sha256'],obj['git_blob_sha1']))
        if path.suffix=='.json':json.loads(b)
        if path.suffix=='.py':ast.parse(b)
        types[path.suffix]+=1
        total+=len(b)
    need(len(keys)==data['file_count_excluding_manifest']==40 and total-len(raw)==data['total_bytes_excluding_manifest'])
    def read(name):return json.loads((d/name).read_bytes())
    r=read('actual/ACTUAL_DIRECTORY_READBACK_V1.json')
    plan=read('source_v2/RANGE_PLAN_V1.json')
    actual=read('actual/SAFE_SUMMARY_V2.json')
    gate=read('reviews/root_actual/ROOT_ACTUAL_ACQUISITION_GATE_V2.json')
    catalog={x['relative_path']:x for x in r['files']}
    need(len(catalog)==len(r['files'])==411 and r['passed'] and actual['passed'])
    need(sum(v['bytes']for v in catalog.values())==r['file_bytes']==actual['original_directory_bytes'])
    src,recorded={},set()
    sizes=collections.Counter()
    dirs=set()
    wire=0
    last=-1
    for seq in sorted(plan['ranges'],key=lambda v:v['start']):
        name=seq['capture_id']
        need(name not in dirs and last<seq['start'])
        dirs.add(name)
        last=seq['end']
        pos=seq['start']
        n=0
        for j,row in enumerate(seq['members']):
            role='past' if j<4 else 'future'
            rel=f'{role}/{name}/{j:05}.jpg'
            need(row['frame_index']==j and row['role']==role and
                  row['name']==f'DAVIS/JPEGImages/480p/{name}/{j:05}.jpg')
            need(row['local_header_offset']==pos and row['span_bytes']==30+len(row['name'].encode())+
                 row['local_extra_bytes']+row['compressed_bytes'])
            pos+=row['span_bytes']
            item=catalog[rel]
            need(row['uncompressed_bytes']==item['bytes'])
            need(rel not in src and item['sha256'] not in recorded)
            src[rel]=item
            recorded.add(item['sha256'])
            sizes[role]+=item['bytes']
            n+=item['bytes']
        need(len(seq['members'])==8 and n==seq['jpeg_file_bytes'] and pos==last+1 and
            pos-seq['start']==seq['body_bytes'])
        wire+=seq['body_bytes']
    need(len(dirs)==30 and len(src)==240 and set(src)=={n for n in catalog if n.endswith('.jpg')})
    for k,v in sizes.items():
        need(actual['roles'][k]['jpeg_bytes']==v)
    need(wire==plan['totals']['range_body_bytes']==actual['http']['application_body_bytes_read'])
    need(actual['model_calls']==r['model_calls']==r['jpeg_pixel_decodes']==actual['jpeg_pixel_decodes']==0)
    return dict(source=sha(Path(__file__).read_bytes()),manifest=PIN,manifest_members=types,
            published=total,count=41,retained_metadata_rows=len(catalog),model_calls=0,pixel_decodes=0,
            unique_jpeg_digests=len(recorded),sequences=len(dirs),roles=sizes,body=wire,gate=gate['status'])
if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
