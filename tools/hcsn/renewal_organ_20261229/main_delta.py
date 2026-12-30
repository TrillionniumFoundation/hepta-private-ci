#!/usr/bin/env python3
"""Compare immutable snapshots in a local read-only Git mirror; score public numeric records only.
No shell, hooks, network, raw model loading, archive execution or metric fitting.
"""
import argparse, collections, hashlib, json, math, os, re, subprocess
from pathlib import Path
from decimal import Decimal as D, localcontext

RANGES={"head":["b5b4cf1fe2305c1c620dc2a8c77754936e439fae","fb36589a2dd7718d23bc1ec648ef469daf5517db",291],"work":["b5b4cf1fe2305c1c620dc2a8c77754936e439fae","8a7af385456035fcdda0145123645624883124cb",67],"reviewed":["62b3f0118ef7fbd921f901fb93d4c6ac2f5b3aeb","fb36589a2dd7718d23bc1ec648ef469daf5517db",155]}
RECORDS=[[2,"research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2/RESULT.public.json","0ffeb5b3dbb81bf424d4f43e4605eccba951826b",127859],[9,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.original_mean.final.validation.json","03b4193e6eb989185afb3fdd932256e7d1fa55a0",6849],[10,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.original_mean.final.test.json","80b71770e66f266a92ea60803896cb0219815819",6825],[11,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.original_ndu.final.validation.json","12b04e836b95595aa37c8c68cb5b3720547cdae8",6847],[12,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.original_ndu.final.test.json","66517d6fa65514ae6e84a8ee8d446a841eda2af6",6794],[13,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.context_mean.final.validation.json","568673c5f509c49aa4acfce1aec0b9c75e9e6c42",6833],[14,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.context_mean.final.test.json","2a1fe06fd7cfd5288faf4401eb99a5bdbaf96588",6810],[15,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.context_ndu.final.validation.json","f9c8fe02544670c7da44dec2262c688c730c1570",6838],[16,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/EVALUATION.context_ndu.final.test.json","91277e8f69471facec54667292b5499eb575a7c8",6802],[18,"research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/RESULT.public.json","504909d20b012188188623158f0fc5507ea1bddb",70912],[24,"research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/BASELINES.json","e09d4a18cc587c7fe32f11172693d5da0b10e722",36854],[26,"research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/RESULT.public.json","697e21527e9c2d6a6f6c313d17b9d488f5f9706c",18024],[27,"research/wsp_checkpoint_bridge_20261229_c072/price_argmax_native/qualification/qualification.json","8cdad5f4d550786b2742318f2a89a063b118dec0",11899]]
DOCS=[["research/ndu_portfolio_continuation_20261229/continuous_ndu_portfolio_v2/README_ZH.md","bd5d4d5bac80d48062c40782aa6ce031b1649d1e",1397],["research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/README_ZH.md","52ab9f0c56a00ab682935a4216e07a8873f0ca53",18385],["research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/README_ZH.md","a9cca5fc9e7794163103e12b6af425d579fe42ef",7321],["research/wsp_checkpoint_bridge_20261229_c072/price_argmax_native/README_ZH.md","2189f879cf310575fda3c65a2c211f88e43a1ca6",9467],["research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/README_ZH.md","84141aec786e2233266eeb82f4b089abc51f5325",4425],["research/wsp_checkpoint_bridge_20261229_c072/full_forward_cpu_v2/README.md","7cd546b96cac49e4ab75e91c53b06d35b37d2b11",14420],["research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_interval/README_ZH.md","8a517f8186ef1add17d731804277f1640c903264",7255],["tools/hcsn/renewal_organ_20261229/DELTA_ZH.md","78be990464d1a470b86476766a8594771996bba3",16533],["tools/hcsn/integrated_operator_20261229_r2/probability_revision/REPORT_ZH.md","498ba43c3ed94f73175f4c4c76a8eab4d64de9ec",13141]]
UPSTREAM='tools/hcsn/direct_stem_20261227/upstream/'
COPY={'config.py':'2d8cece354840fc1aa952d3d54ea67e97fe9d892','model.py':'36f6c71d0b01cfab16bb28f2d6e22041587444cd'}
FOLDER='TrillionniumFoundation/hepta-private-ci'
def check(ok,key):
    if not ok:raise ValueError(key)
def pack(obj):
    return json.dumps(obj,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def git(repo,*args):
    return subprocess.check_output(['git','--no-replace-objects','-c','protocol.allow=never','-C',str(repo),*args],
        env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','GIT_TERMINAL_PROMPT':'0','GIT_NO_LAZY_FETCH':'1'})
def tree(repo,ref):
    rows={}
    for rec in git(repo,'ls-tree','-lrz',ref).split(b'\0'):
        if not rec:continue
        header,p=rec.split(b'\t',1)
        mode,kind,b,size=header.decode().split()
        rows[p.decode()]=[b,mode,0 if size=='-' else int(size)]
    return rows
def capture(repo):
    trees={ref:tree(repo,ref)for ref in sorted({z for b,h,n in RANGES.values()for z in (b,h)})}
    pairs={}
    for k,(b,h,n)in RANGES.items():
        check(git(repo,'merge-base',b,h).decode().strip()==b,'merge base')
        check(int(git(repo,'rev-list','--count',b+'..'+h))==n,'commit count')
        left,right=trees[b],trees[h]
        pairs[k]=[[p,left.get(p),right.get(p)]for p in sorted(left.keys()|right.keys())if left.get(p)!=right.get(p)]
    old=trees[RANGES['head'][0]]
    check(all(old[UPSTREAM+n][0]==b for n,b in COPY.items()),'frozen reference copies')
    return pairs
def obtain(repo,cache):
    rows={}
    for i,path,b,n in RECORDS:
        if repo:
            buf=git(repo,'cat-file','blob',RANGES['head'][1]+':'+path)
        else:
            f=cache/b
            check(not f.is_symlink() and f.is_file() and f.stat().st_size==n,'cache file')
            buf=f.read_bytes()
        check(len(buf)==n and hashlib.sha1(b'blob %d\0'%n+buf).hexdigest()==b,'Git blob')
        rows[str(i)]=json.loads(buf)
    return rows
def inventory(input_rows):
    def bucket(rs):
        added=sum(x[1]is None for x in rs); deleted=sum(x[2]is None for x in rs)
        return dict(paths=len(rs),added=added,modified=len(rs)-added-deleted,deleted=deleted,
                    unique_after=len({x[2][0]for x in rs if x[2]}),bytes_after=sum(x[2][2]for x in rs if x[2]))
    report={}; inventory={}
    for k,rows in input_rows.items():
        rows=sorted(rows)
        check(len(rows)==len({r[0]for r in rows}),'unique paths')
        direct=[r for r in rows if re.match(r'^(tools/hcsn/|research/hcsn_)',r[0],re.I)]
        related=[r for r in rows if 'hcsn' in r[0].lower()]
        copies=[r for r in related if '/sources/science_repo/'+UPSTREAM in r[0]]
        check(all(COPY.get(Path(p).name)==v[0] for p,o,v in copies),'copied source')
        groups=collections.defaultdict(list)
        for r in rows:groups['/'.join(r[0].split('/')[:2])].append(r)
        report[k]=dict(all=bucket(rows),direct=bucket(direct),case_insensitive=bucket(related),
            upstream_copies=bucket(copies),groups={n:bucket(v)for n,v in groups.items()},
            full_unredacted_rows_sha256=sha(pack(rows)))
        retained=[]
        for p,u,v in rows:
            if re.search(r'private|receipt|\.log|logs?/|(?:user|device|host|operator|process)[_-]identity|@',p,re.I):
                p='@sha256/'+sha(p.encode())
            retained.append([p,u,v])
        inventory[k]=retained
    # Stable sorted path keys allow a direct second pass excluding reproduced material.
    lookups={name:{p:v[0]for p,u,v in input_rows[name]if v}for name in ('head','work')}
    overlapping=set(lookups['head'])&set(lookups['work'])
    report['same_changed_path_count']=len(overlapping)
    report['same_after_blob_count']=len(set(lookups['head'].values())&set(lookups['work'].values()))
    return report,inventory

def metrics(obj):
    def avg(x):return sum(x,D(0))/len(x)
    def ndu(z):
        check(z['used_for_step_selection'] is False,'selection')
        image,speech=([D(str(x))for x in z['content'][k]['per_example_mse']]for k in ('image','speech'))
        check(len(image)==len(speech)==64,'NDU sample count')
        y=[-D('.25')-x for x in image]+[-D('.25')-x/2 for x in speech]
        mean=avg(y)
        variance=avg([(x-mean)**2 for x in y])
        f=mean-((D(1)+variance).sqrt()-1)/10
        # Monotone scalar equation, derivative bounded below by 1.015.
        u=f
        for _ in range(7):
            e=u.exp();m=(-u).exp()
            u-=(D('1.02')*u+D('.005')*((e+m)/2).ln()-f)/(D('1.02')+D('.005')*(e-m)/(e+m))
        check(abs(u-D(str(z['common_ndu_objective']['value'])))<D('1e-12'),'NDU root')
        return u,avg(image),avg(speech)
    base={(r['split'],r['name']):r['content']['speech']['mean_mse']for r in obj['24']['rows']}
    quality={}
    with localcontext()as ctx:
        ctx.prec=42
        for family,ref in [('original',9),('context',13)]:
            for offset,split in enumerate(('validation','test')):
                left,right=ndu(obj[str(ref+offset)]),ndu(obj[str(ref+2+offset)])
                silence=base[split,'mean_image_silence'];speech=base[split,'mean_image_mean_speech']
                quality[family+'_'+split]=dict(mean=list(map(float,left)),ndu=list(map(float,right)),
                    delta_ndu_minus_mean=[float(x-y)for x,y in zip(right,left)],
                    silence=silence,speech_mean=speech,
                    both_worse_speech_than_both_baselines=min(map(float,(left[2],right[2])))>max(silence,speech))
    v=obj['18'];margins=[]
    for r in v['per_wrong_row']:
        def low(key):
            a=r[key];check(a['denominator_power_of_two']==128 and int(a['lower_numerator'])<=int(a['upper_numerator']),'interval')
            return int(a['lower_numerator'])
        def high(key):
            low(key);return int(r[key]['upper_numerator'])
        bound=sum(high(k)for k in ('W1_term','head_term','cross_term'))
        check(bound==high('change_upper_enclosure'),'upper bound')
        slack=low('reference_margin')-bound
        check(slack==low('remaining_margin') and (slack>0)==r['strict_exclusion'],'margin')
        margins.append(slack)
    check(min(margins)==int(v['minimum_remaining_margin_lower']['lower_numerator']),'minimum')
    rows=obj['2']['aggregate']; w=obj['27'];t=obj['26']; d=t['quality_decision']
    gt=w['strict_group_comparisons']
    summary=dict(configurations=len({x['configuration']for x in rows}),groups=len(rows),
        evaluations=sum(x['rows'] for x in rows),correct=sum(x['correct'] for x in rows),
        action_choice_values=sorted({c for x in rows for c in x['ACT_choices']}),forward_counts=obj['2']['forward_counts'],
        intervals=len(margins),distinct_rows=len(set(x['row_index']for x in v['per_wrong_row'])),
        positive_margins=sum(z>0 for z in margins),min_lower_numerator=str(min(margins)),lower=float(min(margins)/2**128))
    native=dict(native_abi_calls=w['native_abi_calls'],row_cases=w['row_cases'],group_checks=len(gt),
        group_disagreements=sum(int(r['after']>r['before'])!=r['status']for r in gt),
        formal=w['independent_machine_refinement_proof'],trusted_binding=w['trusted_external_evaluation_binding'],
        replay=dict(abi_calls=t['native_HIA_ABI_calls'],rows=d['rows'],status=d['status'],new_calls=t['new_model_calls'],
                    new_observations=t['new_observations'],candidate_correct=d['candidate_correct'],parent_correct=d['child_correct'],
                    selected=t['restore_branch_selected'],patch=t['native_patch_completed'],restore=t['native_restore_completed'],
                    same_recorded_sha256=t['native_restore_receipt']['sha256']==t['native_patch_receipt']['source_sha256'],
                    bytes=t['native_restore_receipt']['byte_length'],activation=t['production_activation']))
    return dict(value_columns=['common_U','image_mse','speech_mse'],ndu=quality,wsp=summary,native=native)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repo',type=Path)
    p.add_argument('--cache',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    check(bool(args.repo)!=bool(args.cache),'choose a read-only local mirror or JSON blob directory')
    info={}
    if args.repo:
        info,index=inventory(capture(args.repo))
        with args.out.with_suffix('.jsonl').open('xb')as f:
            for k in sorted(index):
                for item in index[k]:f.write(pack([k,*item])+b'\n')
    s=dict(repository=FOLDER,refs=RANGES,records=RECORDS,docs=DOCS,tree=info,metrics=metrics(obtain(args.repo,args.cache)))
    with args.out.open('xb')as f:f.write(pack(s))
    print(sha(pack(s)))
if __name__=='__main__':main()
