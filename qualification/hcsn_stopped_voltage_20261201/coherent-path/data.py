"""Recover original raw train landmarks and select future donors on metadata alone."""
from pathlib import Path
import concurrent.futures,gzip,hashlib,json,os,sys,urllib.request
ROOT=Path(__file__).resolve().parent.parent;HERE=ROOT/'coherent-path'
sys.path[:0]=[str(ROOT/'fractional-telemetry'),str(ROOT/'new-allen-panel')]
from midpoints import mouse_measurements
def save(p,data):
    b=json.dumps(data,separators=(',',':'),allow_nan=False).encode()
    p.write_bytes(gzip.compress(b,mtime=0))
def acquire_train():
    records=json.loads((ROOT/'data/waveform_manifest.json').read_bytes())['records']
    truth=json.load(gzip.open(ROOT/'data/history_train.json.gz'));which=[r for r in records if str(r['donor']) in truth]
    assert len(which)==len(truth)==12
    out={};sources={}
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        for d,o in pool.map(lambda rec:mouse_measurements(rec,ROOT/'cache',truth),which):
            out[d]={'rows':truth[d]['rows'],'mid':o['mid']};sources[d]={'sha256':o['raw_sha256'],'rows_equal_max_abs':o['error']}
            print('train',d,len(o['mid']),flush=True)
    save(HERE/'train-paths.json.gz',out)
    (HERE/'train-waveforms.json').write_text(json.dumps(sources,indent=2)+'\n')
def select():
    previous=json.loads((ROOT/'new-allen-panel/census.json').read_bytes());raw=urllib.request.urlopen(previous['official_url'],timeout=60).read()
    assert hashlib.sha256(raw).hexdigest()==previous['metadata_raw_sha256']
    data=json.loads(raw);donors={}
    for v in sorted(data['msg'],key=lambda rec:rec['specimen__id']):
        if v['donor__species']=='Mus musculus' and v['erwkf__id']:
            d=v['donor__id'];donors.setdefault(d,dict(donor=d,specimen=v['specimen__id'],nwb_file_id=v['erwkf__id']))
    excluded=set(previous['excluded_ids'])|{a['donor'] for a in previous['ordered']}
    key=lambda d:hashlib.sha256(('hcsn-coherent-path-20261201-v1:'+str(d)).encode()).digest()
    chosen=sorted(set(donors)-excluded,key=key)[:16]
    crop=[dict(donors[d],rank=i+1,role='primary',order_sha256=key(d).hex()) for i,d in enumerate(chosen)]
    (HERE/'prospective-census.json').write_text(json.dumps(dict(metadata_sha256=hashlib.sha256(raw).hexdigest(),excluded_count=len(excluded),ordered=crop),indent=2)+'\n')
    old=[dict(a,role='primary',prior_role=a['role']) for a in previous['ordered'] if a['role']=='reserve']
    (HERE/'previous-reserve-census.json').write_text(json.dumps(dict(ordered=old),indent=2)+'\n')
    print('16 selected',chosen,flush=True)
def external(name):
    from extract_panel import process
    from acquire import run
    path=HERE/('prospective-census.json' if name=='prospective16' else 'previous-reserve-census.json')
    if name=='prospective16':assert (HERE/'frozen-fit.json').is_file()
    run(path,ROOT/'cache')
    out={};manifest={}
    for person in json.loads(path.read_bytes())['ordered']:
        d=str(person['donor']);raw=ROOT/'cache'/(d+'.nwb');hm=ROOT/'cache'/(d+'.download.json')
        if not raw.is_file() or not hm.is_file():
            manifest[d]={'status':'technical_download_failed','source':person};continue
        m=json.loads(hm.read_bytes())
        with raw.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==m['sha256']
        z=process(raw,m);ok=bool(z['qc']['eligible'] and z['rows'])
        manifest[d]=dict(source=m,eligible=ok,independent_extractor_max_abs=z['independent_extractor_max_abs'],rows=len(z['rows']),reason=z['qc']['reason'])
        if ok:out[d]=z
        print(name,d,ok,len(z['rows']),flush=True)
    assert out
    save(HERE/(name+'-paths.json.gz'),out);(HERE/(name+'-manifest.json')).write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='train':acquire_train()
    elif sys.argv[1]=='select':select()
    else:external(sys.argv[1])
