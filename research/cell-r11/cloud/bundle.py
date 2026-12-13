from pathlib import Path
import base64,sys,hashlib
d=Path(__file__).resolve().parent.parent/'circuit'
for n in sys.argv[1:]:
    raw=(d/(n+'.json.gz')).read_bytes()
    body=(d/'online.py').read_text()+'\nimport base64\n'
    body+="blob=base64.b64decode("+repr(base64.b64encode(raw))+")\n"
    body+="assert hashlib.sha256(blob).hexdigest()=="+repr(hashlib.sha256(raw).hexdigest())+"\n"
    body+="Path('result.json').write_text(run(blob))\n"
    (Path.cwd()/(n+'.job.py')).write_text(body)
