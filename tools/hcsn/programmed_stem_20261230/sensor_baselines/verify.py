"""Independent aggregate and pairing checks, including the frozen F64 reference."""
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
UP = HERE.parent/'sensor_tiers'


def require(ok,label):
    if not ok:
        raise AssertionError(label)


def totals(table):
    groups = table['panels']
    return dict(sensors=[sum(row[0][i] for row in groups) for i in range(3)],
                aligned=sum(row[1] for row in groups),harm=sum(row[2] for row in groups),
                controls=[[sum(row[3][c][i] for row in groups) for i in range(2)]
                          for c in range(6)])


def paired(current,reference,change):
    gain = [0]*6
    by = [[0]*3 for _ in range(3)]
    for new,old,delta in zip(current['panels'],reference['panels'],change,strict=True):
        sensors,moves,controls = delta
        for j,(a,b,c) in enumerate(sensors):
            require(a-b==new[0][j]-old[0][j] and a+b<=c,'sensor')
            for i,y in enumerate((a,b,c)):
                by[j][i] += y
        require(moves[0]-moves[1]==moves[4]==new[1]-old[1],'aligned gains')
        require(moves[2]-moves[3]==new[3][0][1]-old[3][0][1],'aligned harm')
        require(moves[5]==new[2]-old[2],'harm')
        for idx,amount in enumerate(moves):
            gain[idx] += amount
        require(controls==[u[1]-w[1] for u,w in zip(new[3],old[3],strict=True)],'controls')
    return dict(sensors=by,aligned=gain[:4],net=gain[4:])


def run():
    record = json.loads((HERE/'RESULTS.json').read_bytes())
    require(record['authority']=='DENY_ALL' and record['external_actions']==0,'scope')
    for name,pin in record['source'].items():
        require(sha256((UP/name).read_bytes()).hexdigest()==pin,'source')
    audit = json.loads((UP/'AUDIT.json').read_bytes())['versions']
    tiers = record['versions']
    groups = record['sizes']
    require(groups==[500,480,480,240] and sum(groups)==1700,'groups')
    summary = {}
    previous = None
    for tier,programs in [('identity',1),('0.1B',152),('0.5B',760),('1B',1520)]:
        fields = tiers[tier]['fields']
        require(tiers[tier]['programs']==programs,'prefix')
        full = fields['full']
        if previous:
            require(all(full['prior_f64_match'].values()),'main reproduction')
            ref = audit[tier]['decisions']
            for row,old in zip(full['panels'],ref['f64'],strict=True):
                require(row[:3]==[[old['sensors'][s] for s in record['sensors']],
                                  old['matched'],old['harm']],'F64 decision')
            require(full['score_sha256']==audit[tier]['score64'],'F64 scores')
            require(full['ids_sha256']==audit[tier]['addresses64'],'F64 addresses')
            require(full['rank_sha256']==sha256(''.join(r['rank'] for r in ref['f64'])
                                                 .encode()).hexdigest(),'ranks')
            tags = ''.join(r['outcomes'][c] for r in ref['f64'] for c in record['controls'])
            require(full['outcome_sha256']==sha256(tags.encode()).hexdigest(),'outcomes')
        info = {}
        for mode,width in [('full',384),('attention',144),('raw',128)]:
            table = fields[mode]
            require(table['rows']==1710*programs and table['width']==width,'equal rows')
            count = 1710*programs*width
            require(table['key_scalars']==count and table['f32_bytes']==4*count,'size')
            require(table['dots']==1710*programs*1700 and table['mac']==count*1700,'work')
            if previous:
                require(0<table['nonzero']<=count,'nonzero')
            for row,n in zip(table['panels'],groups,strict=True):
                singles,ok,bad,controls = row
                require(len(singles)==3 and len(controls)==6,'shape')
                require(ok==controls[0][0] and bad==sum(a[1] for a in controls),'totals')
                require(all(0<=good<=good+harm<=n and harm>=0 for good,harm in controls),'counts')
                require(all(ok<=a<=n for a in singles),'unanimity')
            g = table['minimum_gaps']
            require(min(g['minimum_pair'])>2**-32 and min(g['minimum_top'])>2**-32,'gap')
            info[mode] = totals(table)
            if mode!='full':
                info[mode]['vs_full'] = paired(table,full,table['vs_full'])
            if previous:
                info[mode]['vs_previous'] = paired(table,previous[mode],table['vs_previous'])
                info[mode]['vs_identity'] = paired(table,tiers['identity']['fields'][mode],
                                                   table['vs_identity'])
        summary[tier] = info
        previous = fields
    return dict(summary=summary,min_rank_gap=min(min(t['minimum_gaps']['minimum_pair'])
            for v in tiers.values() for t in v['fields'].values()),
            decisions_compared=3*4*6,main_f64_matches=True,
            arm_panel_controls=4*3*4*6,external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
