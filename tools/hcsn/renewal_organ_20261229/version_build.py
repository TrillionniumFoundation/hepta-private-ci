"""Rebuild both original and stabilized HCSN source profiles. Compare every chunk."""
import json,sys,os,subprocess,tempfile
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import version_stage as stage
from version_stage import check

def catalog(d):
    f=d/'manifest.json'
    v=json.loads(f.read_bytes())
    tensors=v['tensors']
    out=sha256()
    for row in tensors:
        out.update(row['name'].encode()+bytes.fromhex(row['payload_sha256']))
    return dict(manifest=sha256(f.read_bytes()).hexdigest(),source=v['metadata']['source'],
        compiler=v['metadata']['compiler_source_sha256'],schema=v['metadata']['schema'],
        counts=v['counts'],tensor_count=len(tensors),ordered_payload=out.hexdigest(),
        chunks=[s['sha256'] for t in tensors for s in t['chunks']])

def mismatch(path):
    sys.path.insert(0,str(path))
    from tools.hcsn.direct_stem_20261227 import consumer,program
    from tools.hcsn.direct_stem_20261227.hia_renewal import native_renewal as n
    out=[]
    for call in [lambda:program.DirectProgram('smoke'),lambda:consumer.load_direct_stem('unopened'),
                 lambda:n.compare_upstream(None,path)]:
        try:
            call()
        except (ValueError,n.QualificationError) as e:
            out.append([type(e).__name__,str(e)])
    check(out==[['ValueError','frozen upstream source changed: model.py']]*2+
          [['QualificationError','pinned upstream model source identity changed']],'mismatch')
    return out

def build(path,preset):
    sys.path.insert(0,str(path))
    from tools.hcsn.direct_stem_20261227 import program
    from tools.hcsn.foundation_20261227.artifacts import verify_checkpoint
    program.build(preset,path/preset)
    verify_checkpoint(path/preset)

def run(source,legacy,work,sizes):
    profiles={v:stage.stage(source,work/v,v,legacy) for v in ('v1','v2','mismatch')}
    obs=mismatch(work/'mismatch')
    results={}
    for size in sizes:
        pair={}
        for v in ('v1','v2'):
            subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),
                '--worker',str(work/v),size],check=True)
            pair[v]=catalog(work/v/size)
            check(pair[v]['compiler']==profiles[v][stage.STEM+'program.py'],'compiler')
            check(pair[v]['source']['normalized_sha256']['model.py']==
                  profiles[v][stage.STEM+'upstream/model.py'],'model identity')
        left,right=pair.values()
        check(left['schema']==stage.OLD_SCHEMA and right['schema']==stage.NEW_SCHEMA and
              left['manifest']!=right['manifest'],'versions')
        for k in ('counts','chunks','ordered_payload','tensor_count'):
            check(left[k]==right[k],k)
        results[size]=dict(counts=left['counts'],ordered_payload=left['ordered_payload'],
            tensors=left['tensor_count'],equal_chunks=len(left['chunks']),
            manifests={k:v['manifest'] for k,v in pair.items()})
    return dict(mismatch=obs,profiles=profiles,rebuilt=results,
                gradient_steps=0,training_samples=0,device='cpu')

if __name__=='__main__':
    if sys.argv[1]=='--worker':
        build(Path(sys.argv[2]).resolve(),sys.argv[3])
    else:
        import argparse
        p=argparse.ArgumentParser()
        p.add_argument('source',type=Path)
        p.add_argument('work',type=Path)
        p.add_argument('--legacy',type=Path)
        p.add_argument('--sizes',nargs='+',default=['smoke','0.1B','0.5B','1B'])
        a=p.parse_args()
        print(json.dumps(run(a.source,a.legacy,a.work.resolve(),a.sizes),sort_keys=True,indent=2))
