"""Only frozen whole-world scope validation; no sampling or model call."""
from shared import need,pin,canonical

def fixed_shard(cfg,prior):
    p,sid=cfg['world_partition'],cfg['shard_id']
    need(pin(canonical(p))['sha256']==cfg['world_partition_canonical_sha256'],
         'complete predeclared world partition')
    need(p['schema']=='fresh64-six-whole-world-partition-v1'
         and p['G_result']==cfg['upstream']['G']['result']
         and p['global_worlds']==64 and p['global_law_states']==55398
         and len(p['world_rows'])==64 and len(p['shards'])==6
         and type(sid) is int and 0<=sid<6,'same original G and six shards')
    need([r['world'] for r in p['world_rows']]==list(range(64)),
         'same complete global world axis')
    need(all(type(r['states']) is int and 0<r['states']<=5461
             and r['law_states']==2*r['states'] for r in p['world_rows']),
         'bounded frozen state metadata')
    covered=[]
    for j,piece in enumerate(p['shards']):
        indices=piece['world_indices']
        need(piece['shard_id']==j and indices and indices==sorted(set(indices))
             and all(type(i) is int and 0<=i<64 for i in indices),
             'fixed nonempty ordered whole-world piece')
        amount=sum(2*p['world_rows'][i]['states'] for i in indices)
        need(amount==piece['law_states']<=12288,'exact frozen resource extent')
        covered+=indices
    need(sorted(covered)==list(range(64))
         and sum(s['law_states'] for s in p['shards'])==55398
         and prior['scientific_result']['law_states']==55398,
         'disjoint exact original cohort, no new sampling')
    bins=[[] for _ in range(6)];loads=[0]*6
    for r in sorted(p['world_rows'],key=lambda r:(-r['law_states'],r['world'])):
        j=min(range(6),key=lambda b:(loads[b],b))
        bins[j].append(r['world']);loads[j]+=r['law_states']
    need(all(sorted(bins[j])==p['shards'][j]['world_indices']
             and loads[j]==p['shards'][j]['law_states'] for j in range(6)),
         'exact quality-blind predeclared deterministic LPT assignment')
    return p,p['shards'][sid]
