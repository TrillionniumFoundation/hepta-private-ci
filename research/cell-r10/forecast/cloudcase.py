from pathlib import Path
import csv,base64,zlib,json
from intervals import summary
p=Path(__file__).resolve().parent
# The clock source is fixed text in the single-file job, with no filesystem imports on providers.
blob=(p/'intervals.py').read_text()
body=(p/'model.py').read_text()+'\n\n'+blob[blob.index('import json,'):blob.index('import model')]+blob[blob.index('class State:'):blob.index("if __name__==")]
from intervals import source
body=body.replace('class State:',source.replace('def simulate','def sim')+'\nclass State:')
rows=list(csv.reader((p/'panels.csv').open()))[1:]
for group,tags in [('nab',['colab','kaggle']),('m4',['m4'])]:
    src={k:json.loads((p/(k+'.json')).read_text()) for k in tags}
    encoded=base64.b64encode(zlib.compress(json.dumps(src,separators=(',',':')).encode(),9))
    tail="\nsrc=json.loads(zlib.decompress(base64.b64decode("+repr(encoded)+")))\nPath('result.json').write_text(json.dumps(summary(run(src)),sort_keys=True))\n"
    result=summary([[x if i in [0,4]else int(x) for i,x in enumerate(r)]for r in rows if r[0] in tags])
    (p/(group+'_target.json')).write_text(json.dumps(result,sort_keys=True))
    print(group,len(body+tail),flush=True)
    (p/(group+'_job.py')).write_text(body+tail)
