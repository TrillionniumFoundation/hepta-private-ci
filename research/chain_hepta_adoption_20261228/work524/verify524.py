"""Offline checks for the two training runs and their independent P488 reference."""
from pathlib import Path
import base64,hashlib,json,sys,zlib

def need(value):
    if not value:raise ValueError('evidence')
def sha(x):return hashlib.sha256(x).hexdigest()
def parse(v):return json.loads(zlib.decompress(base64.b64decode(v.strip(),validate=True)))
def compact(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def checked(v,old):
    need(v['schema']=='P524-v1'and v['complete']and v['removed'])
    need(old['complete']and old['removed']and old['same_trajectory'])
    need(v['same_trajectory']and v['same_selected'])
    for k in ('pre','observed','configuration','shape','prompt','controls','reference'):
        need(v[k]==old[k])
    a=v['owner']
    need(a['schema']=='P524-pins-v1'and a['program']==v['program'] and v['reference']==sha(compact(v['observed'])))
    need(v['shape']==a['layout']and v['controls']==a['refs']and v['configuration']==a['cfg'])
    need(a['versions']==v['versions']and len(a['versions'])==2 and a['sources']==v['pre']['pins'])
    for i,g in enumerate(a['versions']):
        need(g['generation']==i+1 and g['step']==300+100*i)
        need([len(bytes.fromhex(x))for x in g['ids']]==[64,32,32])
        need(g['payload']==old['versions'][i]['manifest']['tensor_sha']and g['sizes']['base.bin']==100352)
        need(len(g['sizes'])==6 and g['sizes']['config.json']==old['configuration_B'] and g['sizes']['layout.json']==old['layout_B'])
    x,y=a['versions']
    need(x['ids'][0]!=y['ids'][0] and x['ids'][1]!=y['ids'][1] and x['ids'][2]==y['ids'][2])
    need(x['payload']!=y['payload']and x['sizes']==y['sizes']and a['refs'][0]!=a['refs'][1])
    return a

def prepare(raw,history):
    v=parse(raw)
    need(v['phase']==4 and v['mode']=='prepare'and not v['reads']and not v['retained'])
    return checked(v,parse(history))

def report(raw,history,prep,frozen,script,build):
    v=parse(raw);h=parse(history)
    need(v['mode']=='readback'and v['phase']==8 and v['bridge_sha']==build['sha256']['bridge520'])
    need(sha(script)==v['program'] and checked(v,h)==frozen==prepare(prep,history))
    need(v['retained']==[frozen['refs'][0]]*2 and len(v['reads'])==3)
    size=frozen['versions'][0]['sizes']
    total=sum(size.values());pieces=sum((n+16383)//16384 for n in size.values())
    need(pieces==12)
    rows=[]
    for i,r in enumerate(v['reads']):
        n=i%2;g=frozen['versions'][n]
        need(r['tag']=='ABC'[i]and r['version']==n+1 and r['mode']==('read'if i==2 else 'fill'))
        need(r['wire_sha']==g['wire'] and r['prediction']==v['controls'][n] and r['output_bytes']==2097152)
        need(r['validation']==v['observed']['validation'][3+n][1])
        need(r['restored']['base.bin']==g['payload'] and r['restored']['layout.json']==frozen['layout'])
        need(r['restored']['config.json']==frozen['cfg'] and set(r['restored'])==set(size))
        need(all(r['restored'][k]==v['reads'][0]['restored'][k]for k in size if k!='base.bin'))
        c=r['counts']
        need(c[:3]==[6,pieces,total])
        need(c[3:5]==([6,12]if i==0 else [10,19]))
        need(c[6:]==[[6,12,total],[4,7,100352],[0,0,0]][i])
        # family length, context, sizes, digests and each 36-byte reference
        def metadata(k):return 4+1+len('hepta-hcsn-offline')+160+8+32+4+4+36*((size[k]+16383)//16384)
        model=[k for k in size if k not in ('runtime.json','sources.json')]
        logical=total+sum(map(metadata,size))+32*(6+pieces)
        if i:logical+=100352+sum(map(metadata,model))+32*(4+7)
        need(c[5]==logical)
        rows.append([r['tag'],g['step'],r['wire'],*c,r['output_bytes']])
    need(v['reads'][0]['restored']==v['reads'][2]['restored'])
    return dict(rows=rows,sizes=size,restored_comparisons=18,predictions=3,retained_predictions=2,
                output_values=5*8*256*256,source_runs=2,reference='work488/hot488.b64',
                selected_validation_step=v['observed']['selected'],wire_commitments=[a['ids'][0]for a in v['versions']],
                raw_sha256=[sha(prep.strip()),sha(raw.strip())])

def main():
    p=Path(__file__).resolve().parent
    def body(k):return (p/k).read_bytes()
    h=body('../work488/hot488.b64')
    a=body('prepare524.b64')
    if len(sys.argv)==2 and sys.argv[1]=='prepare':return prepare(a,h)
    return report(body('native524.b64'),h,a,json.loads(body('owner524.json')),
                  body('native524.py'),json.loads(body('../work520/build520.json')))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
