"""Build a byte-preserving archive; never import or execute a scientific producer."""
from pathlib import Path, PurePosixPath
import gzip, hashlib, json, shutil, zipfile
HERE=Path(__file__).resolve().parent
BUNDLE=HERE/'bundle'
sha=lambda b:hashlib.sha256(b).hexdigest()
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def put(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with path.open('xb') as stream:stream.write(raw)
def main():
 archive=HERE/'producer_exact.zip'
 raw=archive.read_bytes()
 assert len(raw)==8587121 and sha(raw)=='93b033745673ecd8e2b0c33932015de48e921b0c7906dbf27f8b30daced40f85'
 BUNDLE.mkdir(exist_ok=False)
 originals={}
 with zipfile.ZipFile(archive) as z:
  assert len(z.infolist())==266
  names=[i.filename for i in z.infolist()]
  assert len(set(names))==266
  for info in z.infolist():
   p=PurePosixPath(info.filename)
   assert not p.is_absolute() and '..' not in p.parts and not info.is_dir()
   b=z.read(info);assert len(b)==info.file_size<512000
   put(BUNDLE/'producer'/info.filename,b)
   originals['producer/'+info.filename]={'bytes':len(b),'sha256':sha(b)}
 independent=Path('/tmp/wsp_ndu_bellman_independent_20261205_v1')
 for p in sorted(independent.rglob('*')):
  if not p.is_file() or '__pycache__' in p.parts:continue
  name='independent/'+p.relative_to(independent).as_posix()
  b=p.read_bytes();assert len(b)<512000
  put(BUNDLE/name,b);originals[name]={'bytes':len(b),'sha256':sha(b)}
 assert originals['producer/output/RESULT.json']['sha256']=='91867e50ee82168deb42055fe9f142cec2c26a5e1e5962136bdd5a8c7ec40d78'
 assert originals['independent/output/RESULT.json']['sha256']=='a16b1c1531d39c02b76d9f149b49ffa9a16374b9634eaa9733f32bf3de7a701e'
 prior_path=Path('/tmp/neuron_audit_joint_native_20261205_v1/RESULT.json')
 prior=prior_path.read_bytes()
 assert len(prior)==780935 and sha(prior)=='71fa3d4f2cf6638cdf159a0f0c9ade65f633e760d1ce024b593e9ea0d285f9c9'
 prior_gz=gzip.compress(prior,mtime=0)
 put(BUNDLE/'inputs/prior_joint91_RESULT.json.gz',prior_gz)
 protocol=json.loads((BUNDLE/'producer/SCIENCE_PROTOCOL.json').read_bytes())
 retained_path=Path('/tmp/neuron_audit_joint_publication_20261205/bundle/retained/RAW_EVIDENCE_MANIFEST.json')
 retained_raw=retained_path.read_bytes();retained=json.loads(retained_raw)
 bypath={v['path']:v for v in retained['files'].values()}
 graphs=protocol['old_graph_calls']
 assert len(graphs)==32
 for i,call in enumerate(graphs):
  assert call['ordinals']==[2*i,2*i+1]
  for kind in ('request','response'):
   pin=call[kind];old=bypath[pin['path']]
   assert all(old[k]==pin[k] for k in ('bytes','sha256'))
 manifest={'schema':'hepta.bellman.retained-input-graph-manifest.v1',
   'prior_repository':'TrillionniumFoundation/hepta-private-ci',
   'prior_commit':'d6cc22589a7ab173265e80e5e90fe771b482c021',
   'prior_pull_request':8034,'prior_scope':'qualification/wsp_joint_safe_q_20261205',
   'prior_raw_manifest_sha256':sha(retained_raw),
   'raw_graph_streams_in_this_git_archive':False,
   'raw_graph_streams_in_prior_git_archive':False,
   'raw_graph_streams_retained_on_host':'rog',
   'graph_calls':graphs,'graph_file_count':64,
   'graph_file_bytes':sum(c[k]['bytes'] for c in graphs for k in ('request','response')),
   'prior_result':{'bytes':len(prior),'sha256':sha(prior),
      'stored_path':'inputs/prior_joint91_RESULT.json.gz','compressed_bytes':len(prior_gz),'compressed_sha256':sha(prior_gz)},
   'full_Bellman_replay_requires_original_graph_streams':True,
   'storage_verifier_reexecutes_full_graph_proof':False}
 put(BUNDLE/'INPUT_GRAPH_MANIFEST.json',encoded(manifest))
 put(BUNDLE/'inputs/PR8034_RAW_EVIDENCE_MANIFEST.json',retained_raw)
 for name in ('README.md','PROVENANCE_AND_FAILURES.md','verify_archive.py'):
  put(BUNDLE/name,(HERE/name).read_bytes())
 put(BUNDLE/'receipts/EXECUTION_CAPTURE.json',(HERE/'EXECUTION_CAPTURE.json').read_bytes())
 put(BUNDLE/'receipts/ARCHIVE_TRANSPORT.json',(HERE/'ARCHIVE_TRANSPORT.json').read_bytes())
 put(BUNDLE/'receipts/ORIGINAL_FILES.json',encoded({'files':originals,'originals_count':len(originals),'frozen_scientific_bytes_modified':False}))
 put(BUNDLE/'publication/build_bundle.py',Path(__file__).read_bytes())
 print(json.dumps({'status':'BUILT','frozen_files':len(originals),'graph_bytes_retained_external':manifest['graph_file_bytes'],
  'bundle_files':len([p for p in BUNDLE.rglob('*') if p.is_file()])}))
if __name__=='__main__':main()

