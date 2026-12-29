from pathlib import Path
import json,runpy
P=Path(__file__).resolve().parent
u=runpy.run_path(str(P.parent/'work501/verify501.py'))
load=u['load'];need=u['need'];seeds=u['seeds']
def here(p):return (P/p).read_bytes()
def stable(x):return {k:v for k,v in x.items()if k not in ('wall_ns','cpu_ns')}
r=json.loads(here('dispatch502.json'))
need(r['colab']['reason']=='NO_READY_ACCOUNT' and r['colab']['exit']==2,'plan status')
need([a['ready']for a in r['first']+r['second']]==[False,True,False,False],'resource observations')
need(r['private_cpu']['payload_bytes']==len(here('control502.b64')),'byte count')
need(u['sha'](here('control502.py'))=='69ec1acc39fad72620820ccd77b83a253d11a0e1215a97fb476222f9de1efe4e','program')
data=load(P/'control502.b64')
ref=load(P.parent/'work467/control467.b64')
need(data['phase']=='complete' and data['schema']=='P502-cloud-v1' and data['retrieval']=='provided','offline copy')
for k in ['source_bytes','source','chapters','bigram']:need(data[k]==ref[k],k)
prior={x['seed']:x for x in ref['runs'] if x['mode']=='C' and x['name']=='gru32'}
for seed,row in zip(seeds,data['runs'],strict=True):
    need(stable(prior[seed])==stable(row) and len(stable(row))==18,'Colab matched control')
    states=data['states'][str(seed)]
    need(len(states)==len(set(states))==5 and states[0]==row['initial'] and states[-1]==row['final'],'trace')
    need(row['updates']==400 and row['parameters']==29312 and row['selected']==100,'budget')
result=u['summarize'](data['cases'],117248)
result.update(program=r['private_cpu']['script'],provider=r['private_cpu']['environment'],prior_colab_fields_matched=18,
   python=data['python'],torch=data['torch'],numpy=data['numpy'],zlib=data['zlib'])
print(json.dumps(result,sort_keys=True,indent=2))
