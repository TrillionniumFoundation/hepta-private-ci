import pathlib,subprocess,json,hashlib
p=pathlib.Path('/home/alex/work/cell-fcf2-v8-default-sandbox-v1-20261223')
rows=[]
for a in [['rev-parse','HEAD'],['rev-parse','--git-common-dir'],['cat-file','-e','d4ea41d2a699c53ae3bae08c78a309ea083b944b^{commit}'],['diff','--name-only']]:
 r=subprocess.run(['/usr/bin/git']+a,cwd=p,capture_output=True,text=True);rows.append({'args':a,'returncode':r.returncode,'stdout':r.stdout,'stderr':r.stderr})
f=p/'.github/workflows/v8-canary.yml'
print(json.dumps({'git':rows,'workflow':{'exists':f.is_file(),'bytes':f.stat().st_size if f.is_file() else None,'sha256':hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else None}}))
