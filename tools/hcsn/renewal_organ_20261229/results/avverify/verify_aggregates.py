"""Aggregate replay check. Reads no labels, model files or individual data."""
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE=Path(__file__).resolve().parent
def check(x):
    if not x:raise ValueError('inconsistent aggregate')
def read(name):return json.loads((HERE/name).read_text())
def main():
    t=read('av_verify_observations.json')
    for k,v in read('verify_original_bytes.json').items():
        check(sha256((json.dumps(read(k),sort_keys=True,indent=2)+'\n').encode()).hexdigest()==v)
    for k in ('rules','lock'):
        check(t[k]==sha256((HERE/('av_verify_'+k+'.json')).read_bytes()).hexdigest())
    check(len(t['cohorts'])==len(t['audit'])==2 and t['external_actions']==0)
    total={name:[0,0] for name in ('media','image','speech','both','manual_review','blocked','both_agreement')}
    for s,log in zip(t['cohorts'],t['audit']):
        f=s['comparisons']
        check(log['readback']['verified_fields']==240 and log['visible_after']==0 and log['replay_no_new_record'])
        st=log['store']
        check(st['commits']==1 and st['killed']==3 and st['replays_unchanged']==2)
        check(st['visible_after_precommit_kill']==st['visible_after_retire']==0)
        check(st['prepared']==st['visible_after_postcommit_kill']==st['visible_after_retry']==sum(s['decisions']['automatic']))
        for y,intersection in enumerate(s['intersection_wrong_then_right']):
            all_n=s['pair_correct']if y else 120-s['pair_correct']
            check(all(sum(val[y])==all_n for val in f.values()))
            for k in total:total[k][y]+=f[k][y][1]
            m,v,a,b=(f[k][y][1]for k in ('media','image','speech','both'))
            check(f['both_agreement'][y][1]<=b<=m and b<=f['both_raw'][y][1])
            check(intersection['actual']==b and max(0,v+a-m)==intersection['tight_low']<=b<=intersection['tight_high']==min(v,a))
            check(sum(s['decisions'][j][y]for j in ('automatic','review','reject'))==all_n)
            check(f['nonconflict'][y][1]==f['manual_review'][y][1]+b)
            for key,arm in [('automatic','both'),('review','manual_review'),('reject','blocked')]:
                check(s['decisions'][key][y]==f[arm][y][1])
        check(f['both'][0][1]>0) # confirmed failure in the pinned trial
        for z in s['indistinguishability'].values():
            check(z['pure_right_sum']+z['right_in_mixed']==f['media'][1][1])
            check(z['balanced_decision_error_floor']<=min(f['media'][0][1],f['media'][1][1]))
    old=read('av_verify_recovery.json')
    check(old['residual_after_reverse_order']==1 and old['live_reopen_refused'])
    new=read('av_verify_reconcile.json')
    for trial in new['trials']:
        check(trial['owner_unchanged'] and trial['final'][-2:]==[0,0] and trial['kills']==2)
    check(new['corrupt_receipt_denied']and new['malformed_trial_residual_until_fixture_close']==1)
    ans=dict(wrong_then_correct=total,nonproduction=True,
             bounded_per_generation_no_error_strong_support_upper=[0,0])
    print(json.dumps(ans,sort_keys=True,indent=2))
if __name__=='__main__':
    check(len(sys.argv)==1)
    main()