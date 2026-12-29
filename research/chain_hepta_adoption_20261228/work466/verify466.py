"""Replay scope and reset effects. Do not infer a training effect from different upstream runs."""
from pathlib import Path
import base64,hashlib,json,math,zlib
P=Path(__file__).resolve().parent
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(name):return (P/name).read_bytes()
def read(name):return json.loads(raw(name))
def get(name):return json.loads(zlib.decompress(base64.b64decode(raw(name),validate=True)))
def main():
    x=get('whole466.b64')
    need(x.get('stage')=='complete' and x['schema']=='P466-v1' and x['removed'],'completed')
    a=get('../work458/transfer458.b64')
    need(sha(raw('PLAN466.md'))=='1993a51a4d0df2be2e2f4eb724d34b5f16263a426652e33932fc3548f2fb45f0','study design')
    need(sha(raw('whole466.py'))==x['script']=='f2695f23002a4990e439760b520fd8407ee50d9c9cbb701379bf86791d6ed5e2','program')
    for k in ('runs','book','driver','pins','plan','editions','python','torch','numpy','threads'):
        need(a[k]==x[k],k)
    need(len(x['runs'])==4 and [r['milli']for r in x['runs']]==[3,3,10,10],'four fixed arms')
    t=read('../work464/results464.json')
    f=read('../work464/projection464.json')['freeze']
    ed=read('../work458/editions458.json')[0]
    need(f['confirmation_source_sha256']==ed[2] and f['training_source_sha256']==x['book'],'books')
    w=x['whole']
    cuts=w['chapter_bounds']
    need(len(cuts)==13 and cuts==sorted(set(cuts)) and cuts[-1]==ed[4],'bounds')
    targets=[r-l-1 for l,r in zip(cuts,cuts[1:])]
    need(sum(targets)==173278 and a['books'][0]['segment']==w['center_sha'],'segments')
    same=[sum(z)/32768 for z in a['books'][0]['groups']]
    body_big=math.fsum(w['bigram_sums'])/sum(targets)
    need(abs(t['bigram']-body_big)<1e-10 and abs(w['center_bigram']/32768-same[4])<1e-10,'bigram')
    grid={}
    for q in w['detail']:
        scope=q['scope']
        width=q['width']
        ns=q['targets']
        need(scope in ['center','whole'] and width in [64,256] and ns==(targets if scope=='whole' else [32768]),'axis')
        need(q['chunks']==sum((n+width-1)//width for n in ns),'chunks')
        need(q['after']==[v['final']for v in x['runs']],'parameters')
        need(len(q['sums'])==4 and all(len(v)==len(ns) and all(math.isfinite(z) and z>=0 for z in v) for v in q['sums']),'chapter totals')
        name=scope+'_'+str(width)
        need(name not in grid,'one row')
        vals=[math.fsum(v)/sum(ns)for v in q['sums']]
        bg=same[4] if scope=='center' else body_big
        grid[name]=dict(targets=sum(ns),chunks=q['chunks'],nll=vals,bigram=bg,beats_bigram=[v<bg for v in vals],
            gru_minus_hcsn=[vals[1]-vals[0],vals[3]-vals[2]],
            hcsn_lower_chapters=[sum(h<g for h,g in zip(q['sums'][i],q['sums'][i+1]))for i in (0,2)])
    need(len(grid)==4 and grid['center_64']['nll']==same[:4],'center exact')
    need(grid['whole_256']['chunks']==682,'P464 count')
    def minus(k,l):return [v-u for v,u in zip(grid[k]['nll'],grid[l]['nll'])]
    return dict(seed=2931,order=['HCSN .003','GRU .003','HCSN .010','GRU .010'],scope_grid=grid,
        full_minus_center_64=minus('whole_64','center_64'),full_minus_center_256=minus('whole_256','center_256'),
        reset_256_minus_64_full=minus('whole_256','whole_64'),reset_256_minus_64_center=minus('center_256','center_64'),
        reproduced_four_training_records=True,older_upstream_better_than_count=t['neural_better_than_bigram'],
        repeated_historical_training_design=False,receipt=sha(raw('whole466.b64')))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
