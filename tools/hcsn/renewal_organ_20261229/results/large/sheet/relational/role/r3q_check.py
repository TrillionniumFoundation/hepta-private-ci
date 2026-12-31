"""Offline consistency and lineage checks on published aggregates. No private data."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
def need(ok,key):
    if not ok:raise ValueError(key)
def raw(n):return (D/n).read_bytes()
def sha(n):return hashlib.sha256(raw(n)).hexdigest()
def load(n):return json.loads(raw(n+'.json'))
def pin(n):return sha(n+'.json')
def code(rec):
    for k,h in rec.items():need(sha(k)==h,k)
def inspect():
    bundle=load('r3q_release')
    need(all(k==Path(k).name and k.startswith(('r3q_','R3Q_'))for k in bundle),'files')
    code(bundle)
    ledger=load('r3q_facets')
    joint=load('r3q_holdout')
    need(joint['script']==sha('r3q_holdout.py'),'holdout')
    need(ledger['record']['undo']==ledger['record']['probes']['transfer']['sha256'],'rollback')
    for k in ('train','dev'):
        prefix='r3q_'+k+'_'
        seal=load(prefix+'seal')
        protocol=seal['protocol']
        code(protocol['sources'])
        need(protocol['facets']==pin('r3q_facets')and protocol['patch']==pin('r3q_packet'),'lineage')
        need(protocol['parent']==pin('r2q_lock'),'parent release')
        audit=load(prefix+'audit')
        need(audit['source']==ledger['source'][k],'parent forecast')
        for r in audit['bounds'].values():
            costs=r['cost_curve']
            start=audit['counts']['edited_sum']
            need(costs==sorted(costs)and start+len(costs)-1==r['sum_max'],'frontier')
            need(start+costs.count(0)-1==r['preserve_sum'],'retention')
        score=load(prefix+'score');run=load(prefix+'office');fix=load(prefix+'enrolled')
        need(score['seal']==run['seal']==fix['seal']==joint['seals'][k]==pin(prefix+'seal'),'forecast')
        need(fix['script']==sha('r3q_anchor.py'),'enrollment')
        need(score['parent']==audit['source'],'source')
        stats=score['stats'];r=stats['pinned_retained'];p=stats['edited']
        for name,a in stats.items():
            need(a['n']==p['n']==seal['data']['clean_n'],'denominator')
            need(a['joint']==p['joint']+a['gain']-a['harm'],'paired')
        need(r['harm']==joint[k]['old_hit_loss']==r['gate_changed']==0,'retention')
        need(fix['counts']['held_gate']==r['gate']and fix['counts']['changed']==r['changed'],'enrollment')
        need(fix['counts']['changed_office_input']==0,'office inputs')
        s=run['stats'];d=s['all']
        need(d['run']==d['exact']==d['undone']==d['empty_after']==r['changed'],'recalc')
        need(s['compared_to_reference']['strict_joint']==r['gain'],'joint')
        need(r['sum_joint']==p['sum_joint']+r['gain'],'sum gains')
        need(joint[k]['orig_sum']-joint[k]['orig_missing']+joint[k]['replaced']==r['sum_joint'],'initial hits')
        rev=load(prefix+'return')
        need(rev['seal']==pin(prefix+'seal')and rev['scope']==sha('r3q_spider_scope.py'),'reverse')
        need(rev['script']==sha('r3q_return.py'),'reverse source')
        for z in rev['stats'].values():
            need(z['prior_joint']==r['joint']and z['joint']==r['joint']+z['gain']-z['harm'],'reverse pair')
        print(k,r['n'],p['joint'],r['joint'],r['sum_joint'],r['harm'])
    x=load('r3q_veto')
    need(x['script']==sha('r3q_veto.py')and x['scope']==pin('r3q_spider_scope'),'veto trace')
    for k in ('train','dev'):
        need(x[k]==pin('r3q_'+k+'_seal'),'veto origin')
        need(not any(t['harm']for t in x['stats'][k].values()),'feedback loss')
    bridged=load('r3q_bridge_office')
    need(bridged['script']==sha('r3q_bridge_calc.py')and bridged['source']==pin('r3q_veto'),'bridge')
    counts=bridged['stats']['all']
    need(counts['run']==counts['exact']==counts['undone']==sum(x['stats'][k]['structure']['accepted']for k in ('train','dev')),'bridge Calc')
    need(bridged['reference']['exact_joint']==sum(x['stats'][k]['structure']['gain']for k in ('train','dev')),'bridge SQL')
    e=load('r3q_spider_protocol');code(e['files'])
    need(e==load('r3q_spider_seal')['protocol']and e['parent']==protocol,'spider protocol')
    c=load('r3q_spider_score');z=load('r3q_spider_scope');o=load('r3q_spider_office')
    need(c['seal']==z['source']==pin('r3q_spider_seal')and o['source']==pin('r3q_spider_scope'),'spider chain')
    need(z['script']==sha('r3q_spider_scope.py')and o['script']==sha('r3q_spider_calc.py'),'scope')
    for v in c['splits'].values():need(v['total'].get('supported',0)+sum(v['unsupported'].values())==v['total']['n'],'source')
    for split,name in [('Spider-dev','dev'),('post','post')]:
        roles=z['counts'][split]
        first=c['splits'][split]['arms']if split=='Spider-dev'else c['nlq_post']
        need(roles['typed']['joint']==first['typed']['joint'],'first transfer')
        for arm in roles.values():
            need(arm['joint']==roles['typed']['joint']+arm['gain']-arm['harm'],'pair')
        core=roles['m34'];ok=o['verification'][name]
        need(core['harm']==0 and ok['exact_joint']==core['gain'],'scope gain')
        need(ok['supported']==core['changed_supported'],'scope coverage')
        print(split,core['n'],core['supported'],core['joint'],core['sum_joint'])
if __name__=='__main__':inspect()
