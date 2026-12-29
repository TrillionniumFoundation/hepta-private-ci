"""Create only metadata for the frozen reader; never start or admit a job.

Root supplies a genuinely completed producer, its descriptors, and all six
review decisions. Template false flags cannot be promoted by this program.
"""
from pathlib import Path,PurePosixPath
import argparse,hashlib,json,os,signal,stat,time

ROOT='/home/qian-qi/HeptaRuntimeTasks/ndu-iterative-J-saved-reader-29c21622-v1r1'
KEY='ndu-iterative-J-saved-reader-29c21622-v1r1'
PRODUCER='20e1432b7cacb63d38556d765a499e060029b5055ff590e0df0f79a86cf69775'
FLAGS=('producer_source_and_peer_reviewed','actual_complete_normal_admitted',
    'actual_archive_and_receipt_pins_reviewed','same_key_attempts_reconciled',
    'resources_currently_observed','saved_only_scope_and_limits_approved')

def need(x,message):
    if not x:raise ValueError(message)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
def encoded(v):return json.dumps(v,sort_keys=True,indent=2,allow_nan=False).encode('ascii')+b'\n'
def read(path,cap=16<<20):
    p=Path(path);need(p.is_absolute() and p.resolve(strict=True)==p,'Canonical existing metadata path')
    with p.open('rb') as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap,'Bounded single-link original')
        raw=f.read(cap+1);t=os.fstat(f.fileno())
    need(len(raw)==s.st_size and (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)==
         (t.st_dev,t.st_ino,t.st_size,t.st_mtime_ns,t.st_ctime_ns),'Stable complete metadata EOF')
    return raw
def parse(raw):return json.loads(raw,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def sync(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def write(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,'wb',closefd=False) as f:f.write(raw);f.flush();os.fsync(f.fileno())
    finally:os.close(fd)
    need(read(path)==raw,'Complete new metadata byte readback')
    return {'path':str(path),**pin(raw)}
def descriptor(x):
    need(type(x) is dict and set(x)=={'path','bytes','sha256'} and type(x['bytes']) is int
        and 0<=x['bytes']<=25<<30 and type(x['sha256']) is str and len(x['sha256'])==64
        and all(c in '0123456789abcdef' for c in x['sha256']),'Complete actual descriptor; null is not an actual')
    p=PurePosixPath(x['path']);need(p.is_absolute() and str(p)==x['path'] and '..' not in p.parts,'Canonical remote descriptor')

def main():
    signal.signal(signal.SIGALRM,lambda a,b:os._exit(124));signal.setitimer(signal.ITIMER_REAL,60)
    p=argparse.ArgumentParser()
    for n in ('source','source-sha','input','review','output'):p.add_argument('--'+n,required=True)
    a=p.parse_args();source=Path(a.source);mfraw=read(source/'SOURCE_MANIFEST.json',2<<20)
    need(pin(mfraw)['sha256']==a.source_sha,'Exact frozen reader manifest')
    mf=parse(mfraw)
    for name,wanted in mf['files'].items():need(pin(read(source/name,4<<20))==wanted,'Every frozen reader source byte')
    data=parse(read(a.input));review=parse(read(a.review))
    template=parse(read(source/'templates/INPUT.template.json'))
    need(set(data)==set(template) and data['schema']==template['schema'] and data['producer_source']==PRODUCER
        and data['resources']==template['resources'],'Exact independent reader input/resource schema')
    for key in ('producer_archive','archive_report','receipt','producer_source_archive'):
        descriptor(data[key]);need(data[key]['path']==template[key]['path'],'Fixed exact input namespace: '+key)
    need({k:data['producer_source_archive'][k] for k in ('bytes','sha256')}==
         {k:template['producer_source_archive'][k] for k in ('bytes','sha256')},'Frozen complete data-producer source ZIP')
    need(set(data['normal_originals'])=={'request','start','status','logs'},'All actual normal originals')
    for d in data['normal_originals'].values():descriptor(d)
    identity=hashlib.sha256(canonical({k:v for k,v in data.items() if k!='root_review'})).hexdigest()
    need(review.get('schema')=='ndu.iterative-J.saved-root-review.v1'
        and all(review.get(k) is True for k in FLAGS) and review.get('global_first_run_assertion') is None
        and review.get('new_scientific_execution_authorized') is False
        and type(review.get('actual_origin_records')) is list and 1<=len(review['actual_origin_records'])<=64,
        'All independent review decisions must be explicitly supplied by root')
    for d in review['actual_origin_records']:descriptor(d)
    need(review.get('source_manifest_sha256') in (None,a.source_sha)
        and review.get('input_identity') in (None,identity),'No conflicting source or input review identity')
    review.update(source_manifest_sha256=a.source_sha,input_identity=identity)
    output=Path(a.output);need(output==Path(ROOT)/'finalized_metadata_v1' and output.parent.resolve(strict=True)==output.parent,
                             'One fixed create-only metadata namespace')
    output.mkdir(mode=0o700,exist_ok=False);sync(output.parent)
    data['root_review']=write(output/'ROOT_REVIEW.json',encoded(review))
    inp=write(output/'INPUT.json',encoded(data))
    request=parse(read(source/'templates/NORMAL_REQUEST.template.json'))
    need(request['idempotency_key']==KEY and request['cwd']==ROOT and request['args']==[],
         'Unchanged formal normal template')
    request['args']=['-I','-B','-u',ROOT+'/source_package/source/run_saved.py','--root',ROOT+'/source_package',
        '--source-sha',a.source_sha,'--input',inp['path'],'--input-sha',inp['sha256'],
        '--output',ROOT+'/first_saved_v1']
    out=write(output/'NORMAL_REQUEST.json',encoded(request));sync(output)
    print(json.dumps({'passed':True,'input':inp,'request':out,'reader_started':False,
                      'review_flags_manufactured':False},sort_keys=True),flush=True)
    os._exit(0)

if __name__=='__main__':main()
