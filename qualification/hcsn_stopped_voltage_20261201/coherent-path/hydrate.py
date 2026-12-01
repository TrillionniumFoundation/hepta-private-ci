"""Hydrate recorded inputs from the immutable research and base commits."""
import concurrent.futures,gzip,hashlib,io,json,os,pathlib,sys,urllib.request,zipfile
root=pathlib.Path(__file__).resolve().parent.parent
for directory in ('data','cache','new-allen-panel','theory','fractional-telemetry'):(root/directory).mkdir(parents=True,exist_ok=True)
pin='9f51eb7e4173a03d454010d86f6858f716a58a60';base='978549db24bf0a352466b4b0bd95b0e50ec051f8'
url='https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/'
files={};top='qualification/hcsn_stopped_voltage_20261201/'
for name in ['firing_clocks.py','midpoints.py','stopped_voltage.py','path_law.py','rolling_scores.py','quantile_transport.py','weighted_endpoints.py','results.json','clock_results.json','rolling_results.json','semigroup_derivation.md','quantile_derivation.md']:
 files['fractional-telemetry/'+name]=url+pin+'/'+top+'fractional-telemetry/'+name
for name in ['upstream-inputs.zip','acquire.py','extract_panel.py','census.json','landmarks.json.gz','results.json']:
 files['new-allen-panel/'+name]=url+pin+'/'+top+'new-allen-panel/'+name
files['theory/he_xiong_reference.py']=url+pin+'/'+top+'theory/he_xiong_reference.py'
for name in ['history_train.json.gz','history_external.json.gz','hazard_external.json.gz','history_epfl.json.gz','waveform_manifest.json','history_external_manifest.json.gz','hazard_external_manifest.json.gz']:
 files['data/'+name]=url+base+'/qualification/hcsn_indexed_ports_20261130/lamperti/ephys/'+name
def fetch(pair):
 key,u=pair;p=root/key
 for attempt in range(3):
  try:
   if not p.exists():
    with urllib.request.urlopen(u,timeout=45) as f: b=f.read()
    p.write_bytes(b)
   return key,dict(sha256=hashlib.sha256(p.read_bytes()).hexdigest(),url=u)
  except OSError:
   if attempt==2: raise
with concurrent.futures.ThreadPoolExecutor(7) as pool:sources=dict(pool.map(fetch,files.items()))
(root/'coherent-path/hydration.json').write_text(json.dumps(sources,indent=2)+'\n')
with zipfile.ZipFile(root/'new-allen-panel/upstream-inputs.zip') as z:
 for n in z.namelist():
  if n.startswith(('upstream/','prior_ids/')) and '..' not in n.split('/'):z.extract(n,root/'new-allen-panel')
assert (root/'new-allen-panel/upstream/force_acquire.py').is_file()
print('hydrated',len(sources),flush=True)
