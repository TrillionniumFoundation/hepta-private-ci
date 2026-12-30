"""Verify the delivered package without reading any corpus."""
from pathlib import Path
from hashlib import sha256
import sys,json
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from mq_orbit import check
from mq_orbit_test import run

def main():
    bench=run()
    check(bench==json.loads((root/'mq_orbit_test.json').read_text()),'exhaustive replay')
    raw=(root/'mq_orbit_cf.json').read_bytes()
    check(sha256(raw).hexdigest()=='8725d3cab9cfc08ef45acefdd39a98f1b418f7d74095bd80d40f8f8cd0b7bd88','receipt')
    z=json.loads(raw)
    check(sha256((root/'mq_orbit_single.py').read_bytes()).hexdigest()==z['before']['portable_sha256'],'inference')
    check(z['before']['portable_checked']==57600,'portable checks')
    counts=0
    for tag,arms in z['grades'].items():
        control=tag.endswith('_ctrl')
        n=2400 if control else 7200
        base=arms['free' if control else 'locked']
        for name,row in arms.items():
            counts+=1
            cross=row['id_main_alias']
            check(n==row['total']==sum(cross.values())==sum(row['partition'].values()),'n')
            check(row['answered']==row['partition']['single']==row['id_correct']+row['wrong_id'],'cover')
            check(row['id_correct']==sum(w for k,w in cross.items() if k[0]=='1'),'ID')
            check(row['string_correct']==sum(w for k,w in cross.items() if '1' in k[1:]),'text')
            check(row['id_correct']==base['id_correct']+row['gained_id']-row['lost_id'],'paired')
        if not control:
            q=z['control_alignment'][tag]
            check(q['rank_cover_certified']+q['rank_cover_outside_good']==arms['rank_cover']['id_correct'],'rank')
            check(q['all_cover_certified']==arms['all_cover']['id_correct'],'full')
            check(q['rank_cover_rank_cut_wrong']==arms['rank_cover']['wrong_id'],'excluded')
            check(arms['rank_cover']==arms['rank_order'],'order')
    return dict(arm_tables=counts,images=bench['counts']['images'],receipt=sha256(raw).hexdigest(),
                single=z['before']['portable_sha256'])
if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,separators=(',',':')))
