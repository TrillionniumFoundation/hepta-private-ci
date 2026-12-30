"""Fast offline checks of archived summaries. Raw forward replay is separate."""
from circuit import completion, load, pack, apply, score
from common import *
from transfer import enumerate_all

def verify():
    a=read(DIR/'audit.json')
    v=read(DIR/'v2.json')
    c=read(DIR/'circuit.json')
    t=read(DIR/'transfer.json')
    s=read(DIR/'synthesis.json')
    require(s['canonical_delta']==s['canonical_original_delta'] and sum(s['calls'])==15195,'program')
    edit=v['locked']['published_edit']
    require(a['v1']['edited']==edit['model']==s['canonical_model'],'edit')
    require(a['v1']['edited_predictions']==edit['predictions'],'published outputs')
    require(len(a['v1']['selections'])==6 and len(v['grid'])==48 and len(v['locked'])==10,'size')
    for arm,r in a['v2']['selections'].items():
        chosen=r['name']
        identity=a['v1']['parent'] if chosen=='unchanged' else v['grid'][arm+'/'+chosen]['model']
        require(identity==r['model']==v['locked'][arm]['model'],arm)
    require(sum(x['train']['n'] for x in v['locked'].values() if 'train' in x)==1192,'fit rows')
    require(a['v2']['nbytes']==385680414 and sum(a['v2']['modes'].values())==334,'restored')
    for k in PART:
        require(t['direct']['test_'+k]['correct']==edit['correct'][k],'compact fit')
    require(t['changes']==257 and t['queries']==20910,'transfer')
    x,y,_=enumerate_all()
    out=y[y>=0].reshape(-1,48).astype('i1')
    for name in ['centroid','alias']:
        u=c['cache'][name]
        require(u['output']==canonical({'out48':out}) and u['scores']['all']['em']==len(out),'full grammar')
    require(c['cache']['centroid']['packed_hash']==c['cache']['alias']['packed_hash'],'cache')
    require(c['cache']['parent']['scores']['all']['em']==13203 and c['order_ablation']['all']['em']==11064,'ablation')
    for v in c['atom_growth'].values():
        n=v['atoms']
        require(n+2*n*n==v['scores']['all']['em'],'coverage law')
    edges={15:0,16:1}
    memo={(9,):(1,),(10,):(2,)}
    b=pack(edges,memo)
    h=sha256(b).hexdigest()
    require(load(b,h)==(memo,edges),'round trip')
    for bad in [b[:-1],b+b'0',bytes(v^1 for v in b)]:
        try:load(bad,h)
        except ValueError:pass
        else:raise ValueError('damaged pack')
    p=apply([(9,15,10),(9,16,10),(9,15,7)],memo,edges)
    require(p[0,:2].tolist()==[1,2] and p[1,:2].tolist()==[2,1] and (p[2]==-1).all(),'composition')
    print('PASS offline consistency and exhaustive grammar output hash')
if __name__=='__main__':verify()
