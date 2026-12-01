from pathlib import Path
import gzip,hashlib,json,sys
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'new-allen-panel'))
def select(catalog):
    data=gzip.decompress(Path(catalog).read_bytes());prior=json.loads((ROOT/'new-allen-panel/census.json').read_bytes())
    assert hashlib.sha256(data).hexdigest()==prior['metadata_raw_sha256']
    previous=json.loads((ROOT/'coherent-path/prospective-census.json').read_bytes())
    exclude=set(prior['excluded_ids'])|{a['donor'] for a in prior['ordered']}|{a['donor'] for a in previous['ordered']}
    mouse={}
    for v in sorted(json.loads(data)['msg'],key=lambda a:a['specimen__id']):
        if v['donor__species']=='Mus musculus' and v['erwkf__id']:
            d=v['donor__id'];mouse.setdefault(d,dict(donor=d,specimen=v['specimen__id'],nwb_file_id=v['erwkf__id']))
    key=lambda d:hashlib.sha256(('hcsn-coherent-timing-20261201-v1:'+str(d)).encode()).hexdigest()
    choices=sorted(set(mouse)-exclude,key=key)[:16];assert len(choices)==16
    out=dict(excluded=len(exclude),remaining=len(mouse)-len(exclude),catalog_sha256=prior['metadata_raw_sha256'],protocol_sha256=hashlib.sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest(),ordered=[dict(mouse[d],rank=i+1,order_sha256=key(d),role='primary') for i,d in enumerate(choices)])
    (HERE/'census.json').write_text(json.dumps(out,indent=2)+'\n');print(choices)
def extract():
    from acquire import run
    from extract_panel import process,dump
    assert (HERE/'frozen-fit.json').is_file();p=HERE/'census.json'
    rows={};manifest={}
    for e in json.loads(p.read_bytes())['ordered']:
        d=str(e['donor']);b=HERE/'raw'/(d+'.nwb');i=HERE/'raw'/(d+'.download.json')
        checked=HERE/'raw'/(d+'.observed.json.gz')
        if not checked.exists():
            one=HERE/'raw'/(d+'.metadata-selection.json');one.write_text(json.dumps({'ordered':[e]}))
            run(one,HERE/'raw')
        if checked.exists():
            r=json.load(gzip.open(checked));meta=r['source'];eligible=bool(r['qc']['eligible'] and r['rows'])
            manifest[d]=dict(source=meta,eligible=eligible,reason=r['qc']['reason'],rows=len(r['rows']),extraction_abs_error=r['independent_extractor_max_abs'])
            if eligible:rows[d]=r
            continue
        if not b.exists() or not i.exists():
            manifest[d]=dict(eligible=False,reason='technical_download_failed',source=e);continue
        meta=json.loads(i.read_bytes())
        with b.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==meta['sha256']
        r=process(b,meta);eligible=bool(r['qc']['eligible'] and r['rows'])
        dump(checked,r)
        assert len(json.load(gzip.open(checked))['rows'])==len(r['rows'])
        b.unlink()  # Remove this study's transient copy after verified checkpoint; the official NWB is addressable by ID and SHA.
        manifest[d]=dict(source=meta,eligible=eligible,reason=r['qc']['reason'],rows=len(r['rows']),extraction_abs_error=r['independent_extractor_max_abs'])
        if eligible:rows[d]=r
        print(d,eligible,len(r['rows']),flush=True)
    dump(HERE/'paths.json.gz',rows);(HERE/'waveform-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':
    if sys.argv[1]=='select':select(sys.argv[2])
    else:extract()
