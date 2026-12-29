d=base/'r4/step201/cloud'
a=str(Path.home()/'.local/bin/hepta-compute')
req='tc-public-route201-ce49-20261229-colab'
for op in ['inspect','collect']:
 p=subprocess.run([a,op,'--request-id',req],cwd=d,timeout=480,capture_output=True)
 f=d/('public-'+op+'-'+str(time.time_ns())+'.json')
 r=json.loads(p.stdout)
 with f.open('xb')as fd:fd.write(p.stdout)
 v=r.get('result',{})
 print('state',op,p.returncode,r.get('ok'),r.get('error',{}).get('code'),v.get('state'),v.get('outcome',{}).get('provider_terminal_state'),flush=True)
 if not r.get('ok'):continue
 assert v['request_id']==req and v['intent']['source_sha256']==pin((d/'route201.py').read_bytes()) and not v['intent']['kaggle_internet']
 print('source',pin((d/'route201.py').read_bytes()),'manifest',v.get('artifact_manifest',{}).get('route201.json'),flush=True)
 if v.get('state')=='COLLECTED':
  entries=v['outputs']['files']
  [path]=[Path(x['path']) for x in entries if Path(x['path']).name=='route201.json']
  assert path.is_file()and not path.is_symlink()
  b=path.read_bytes()
  assert v['artifact_manifest']['route201.json']=={'sha256':pin(b),'size':len(b)}
  q=d/'collected201.json'
  if not q.exists():
   with q.open('xb')as fd:fd.write(b)
  assert b==q.read_bytes()
  print('frozen',q.name,len(b),pin(b),flush=True)
  break
