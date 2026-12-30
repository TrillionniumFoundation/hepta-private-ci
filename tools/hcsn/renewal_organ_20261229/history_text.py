"""Prefix audit for fixed historical HCSN Markdown and auxiliary sources.

Parse documents and count local textual cues only. No execution, fetching,
imports from the audited repository, raw text fragments, or document URLs.
"""
import argparse
from itertools import combinations,product
from collections import Counter,defaultdict
from decimal import Decimal as D,localcontext
from fractions import Fraction
from hashlib import sha1,sha256
import json
from pathlib import Path
import posixpath
import re

QUEUE='5fa68770b794cbf223c8f1334ff0784feb6947d839bacd14c4256540997d129b'
INDEX='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed'
N=4167
TOPICS={
    'renewal':r'(?<![a-z])(?:renewal|erlang|refractory)(?![a-z])|更新过程|不应期|恢复变量',
    'boundary':r'(?<![a-z])(?:qvi|first[ -]passage|moving[ -]boundary|absorbing[ -]boundary)(?![a-z])|移动边界|自由边界|吸收边界|反射上壁|首达',
    'stem_roles':r'(?<![a-z])(?:stem(?:cell)?|hepta[ -]?(?:cell|neuron)|role[ -]?(?:heads?|readouts?))(?![a-z])|干细胞|角色头|角色读出|细胞分化|细胞分裂',
    'pft':r'(?<![a-z])(?:pft[0-9]*|parameter[ -]?field(?:[ -]?theory)?)(?![a-z])|参数场',
    'theta_memory':r'(?<![a-z])theta(?![a-z]).{0,24}(?:spectrum|memory|readout|decay|kernel|正谱|模态|低通|记忆|读出|衰减)|θ.{0,18}(?:正谱|模态|低通|记忆|读出|衰减)|(?:正谱|低通记忆|多指数核|指数混合|正模式记忆|positive spectral|positive mixture)',
    'hia':r'(?<![a-z])(?:hia(?:asm)?[0-9]*|hia-asm|hepta assembly)(?![a-z])',
    'direct_or_protected_edit':r'(?:直接|保护|手工|手写|保留|累积|累计|约束|解析|定点|无梯度|代数).{0,12}(?:赋权|编辑|权重|写入)|权重编辑|(?:protected|constrained|direct|analytic|weight|sequential)[ -]+(?:write|edit|assignment|weights?)',
    'feedback':r'自我(?:编辑|改写|改进|升级)|反馈编辑|自主(?:编辑|改写|升级)|(?<![a-z])(?:rsi|self[ -](?:editing|modification|improvement)|feedback[ -]edit)(?![a-z])',
    'hardware_ui':r'(?<![a-z])(?:adb|xdotool|android|desktop|screen capture|mobile phone|uiautomator|gui)(?![a-z])|手机|桌面窗口|外部操作|真机|跨应用|屏幕操作',
    'modality':r'(?<![a-z])(?:multimodal|cross[ -]modal|audio|vision|speech|image|video|ocr)(?![a-z])|多模态|跨模态|图像|音频|语音|视频',
}
TOPICS={k:re.compile(v,re.I)for k,v in TOPICS.items()}
LABELS=list(TOPICS)
MARKERS={
    'number':r'(?<![a-zA-Z0-9])[-+−]?[0-9]{1,6}(?:,[0-9]{3})*(?:\.[0-9]+)?(?:[eE][-+−]?[0-9]+|%|/[0-9]+)?(?![a-zA-Z0-9])',
    'comparison':r'对照|消融|基线|相比|相对|比较|胜|劣|改进|降低|下降|提升|不如|退化|超出|更好|versus|(?<![a-z])(?:control|baseline|ablation|vs|compared|better|worse|gain|wins?|beats?)(?![a-z])',
    'positive_word':r'优于|改善|提高|提升|获益|改进|胜出|完全一致|逐位一致|全部通过|均通过|成功恢复|保持不变|(?<![a-z])(?:outperform\w*|gains?|wins?|improv\w*|better|passed|matches)(?![a-z])',
    'limitation_word':r'不支持|反例|失效|失败|退化|恶化|劣于|未通过|未达|不通过|未建立|没有证明|不能证明|不能推出|不可达|拒绝|尚未|更差|未完成|未验证|不保证|无增益|不等价|不优于|未改善|无法|(?<![a-z])(?:fail\w*|worse|reject\w*|counterexample|infeasible|does not|cannot|no gain|regress\w*)(?![a-z])',
    'holdout_word':r'留出|盲测|异源|迁移|外推|跨仓|跨域|(?:held[ -]?out|holdout|out[ -]of[ -]sample|transfer|unseen)',
    'learning_word':r'反向传播|反传|拟合|监督|优化器|训练集|自动微分|backward|backprop|optimizer|ridge|training',
}
MARKERS={k:re.compile(v,re.I)for k,v in MARKERS.items()}
LINK=re.compile(r'\[([^\[\]\n]{0,512})\]\(([^()\s]{1,1024})\)')
URL=re.compile(r'https?://[^\s<>]+')
RECORD=re.compile(r'\.(?:json|jsonl|tsv|csv)$',re.I)
FENCE=re.compile(r'^\s{0,3}(\x60{3,}|~{3,})')
HEADING=re.compile(r'^(#{1,6})\s+')
NUMBEREMP=re.compile(r'(?<![a-zA-Z_0-9])(?:[0-9a-fA-F]{40}|[0-9a-fA-F]{64}|20\d{6})(?![a-zA-Z_0-9])')
OID=re.compile('[0-9a-f]{40}')


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def compact(obj):
    return json.dumps(obj,separators=(',',':'),sort_keys=True).encode()


def git(cache,oid):
    need(OID.fullmatch(oid),'Git ID')
    p=cache/oid
    need(p.is_file() and not p.is_symlink(),'missing object '+oid)
    raw=p.read_bytes()
    need(sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==oid,'bad object '+oid)
    return raw


def markdown(lines,path):
    """Collapse prose into a block up to 6 lines. Each table row stands alone."""
    active=None
    links=set()
    headings={}
    buf=[]
    units=[]
    def finish():
        if buf:
            label=' '.join(x[1]for x in buf)
            # The nearest heading can give a table row or paragraph local context.
            header=headings[max(headings)] if headings else ''
            units.append((buf[0][0],buf[-1][0],header,label))
            buf.clear()
    for ln,line in enumerate(lines,1):
        fence=FENCE.match(line)
        if active is not None:
            if fence and fence[1].startswith(active):
                active=None
            continue
        if fence:
            finish()
            active=fence[1]
            continue
        line=line.strip()
        if not line:
            finish()
            continue
        def link(m):
            target=m[2].split('#')[0].split('?')[0]
            if RECORD.search(target) and not target.startswith('/') and ':' not in target and '\\' not in target:
                dest=posixpath.normpath(posixpath.join(posixpath.dirname(path),target))
                if not dest.startswith('../'):
                    links.add(dest)
            return m[1]
        txt=NUMBEREMP.sub(' ',URL.sub(' ',LINK.sub(link,line)))
        hd=HEADING.match(txt)
        if hd:
            finish()
            n=len(hd[1])
            headings={k:v for k,v in headings.items() if k<n}
            headings[n]=txt
            units.append((ln,ln,'',txt))
        elif txt.startswith('|'):
            finish()
            if txt.strip(' :-|')!='':
                units.append((ln,ln,headings[max(headings)] if headings else '',txt))
        else:
            if len(buf)>=6 or re.match(r'^(?:[*+-]|\d+\.)\s+',txt):
                finish()
            buf.append((ln,txt))
    finish()
    return units,links


def classify(units):
    # All entries are navigation cues. No inference about the experiment's outcome.
    words=set()
    witness={}
    hcache={}
    for lo,hi,hd,body in units:
        if hd not in hcache:
            hcache[hd]={k for k,rx in TOPICS.items() if rx.search(hd)}
        own={k for k,rx in TOPICS.items() if rx.search(body)}
        topics=own|hcache[hd]
        signs={k for k,rx in MARKERS.items() if rx.search(body)}
        words.update(signs)
        if not topics:
            continue
        for theme in topics:
            row=witness.setdefault(theme,{})
            if theme in own:
                row.setdefault('mention',[lo,hi])
            if 'number' not in signs:
                continue
            for name in ('comparison','positive_word','limitation_word','holdout_word'):
                if name in signs:
                    row.setdefault(name,[lo,hi])
    return words,witness


def num(s):
    return D(s.strip().replace('*','').replace(',','').replace('−','-'))


def ratio(a,b):
    return format(a/b,'.10g')


def finite_paths():
    # No candidate or task data. Two entities, two relations, one fixed source per key.
    # Codes: 0 unavailable, 1-2 parent, 3-4 newly available from a static oracle.
    programs=[(s,r) for s in range(2)for n in (2,3)for r in product(range(2),repeat=n)]
    examples=extra=0
    last_nonempty=Counter()
    for source in product(range(5),repeat=4):
        def proposal(path,added):
            state,relations=path
            for rel in relations:
                key=2*state+rel
                code=source[key]
                if code==0:
                    break
                if code>2 and key not in added:
                    return key
                state=(code-1)%2
            return None
        def reachable(path):
            state,relations=path
            out=set()
            for rel in relations:
                key=2*state+rel
                code=source[key]
                if code==0:
                    break
                if code>2:
                    out.add(key)
                state=(code-1)%2
            return out
        target=[reachable(path)for path in programs]
        for i,j in combinations(range(len(programs)),2):
            examples+=1
            active=set()
            rounds=0
            for k in range(4):
                gain={proposal(programs[i],active),proposal(programs[j],active)}-{None}
                if not gain:
                    break
                need(gain.isdisjoint(active),'repeated proposed key')
                active.update(gain)
                rounds+=1
            need(rounds<=3 and active==target[i]|target[j],'finite closure')
            extra+=int(rounds>1)
            last_nonempty[rounds]+=1
    return dict(synthetic_instances=examples,multiple_productive_rounds=extra,
                nonempty_round_histogram=last_nonempty,all_match_adaptive_table=True)


def exact_examples(cache,docs,known):
    """Recalculate from printed table entries with independent elementary checks."""
    out={}
    def line(j,n):
        return docs[j][n-1]
    def cells(j,n):
        return [s.strip() for s in line(j,n).strip('|').split('|')]
    if 139 in docs:
        oid=known['solver']
        source=git(cache,oid)
        reported=re.search(r'[0-9a-f]{64}',line(139,3))[0]
        need(sha(source)==reported,'PFT solver identity')
        need('1e-300'in line(138,14) and '1e-20'in line(138,14) and '1e-180'in line(138,14),
             'metric example')
        # Use the exact binary64 rationals, not the ideal input decimals.
        mass,delta,radius=map(Fraction.from_float,(1e-300,1e-20,1e-180))
        q=mass*delta*delta
        need(float(q)==0 and q>radius*radius,'underflow counterexample')
        out['pft']=dict(solver_git=oid,solver_sha256=reported,
                        exact_q_positive=True,exact_q_exceeds_radius_squared=True,
                        binary64_of_q_is_zero=True,source_rows=[138,139])
    if 211 in docs:
        need('1/16'in line(211,97) and '13'in line(211,97) and '1/256'in line(211,101)
             and '1/1024'in line(211,101),'PFT endpoint reading')
        h=Fraction(1,16)
        # Retaining e_j, j!=6 leaves only component 6. Both old and new take value 1 there.
        out['endpoint']=dict(old_loss=str(h*h),drift_after_16=str(16*h),
            constraints_before=13,rank_after_old_endpoint=14,new_shift_if_old_protected='0',
            source_row=211)
    if 254 in docs:
        rows=[[num(c)for c in cells(254,k)[1:]]for k in (19,21,22,23)]
        out['residual_head']=dict(source_row=254,order=['normalized_mse','raw_mse','normalized_mae'],
            percent_change_vs={k:[ratio(100*(x-y),y) for x,y in zip(rows[-1],r,strict=True)]
                for k,r in zip(('persistence','linear_input8','initialized_body'),rows[:3],strict=True)})
    if 308 in docs:
        ridge,theta=([num(x) for x in cells(308,n)[1:4]]for n in (49,50))
        dates=[cells(308,n)for n in (56,57,58)]
        fast=line(308,66)
        need(all(s in fast for s in ('5513.84','28451.94','54,474,800,307','3,597,381,494,131')),'two modes')
        a,b=D('5513.84'),D('28451.94')
        step=D(54474800307)/(1<<48)
        tau=(b/a).ln()/(b-a)
        def gap(t):
            return 2*step*((-a*t).exp()-(-b*t).exp())
        # An analytic experiment on rounded rates, not a run of the historical HIA implementation.
        need(gap(tau)>gap(D('.001'))>0,'ordered rates')
        out['theta']=dict(source_row=308,theta_over_signed_ridge_sse_smooth_rough_all=[
                ratio(x,y)for x,y in zip(theta,ridge,strict=True)],
            theta_over_ridge_sse_early_middle_late=[ratio(num(a[2]),num(a[3]))for a in dates],
            wins_by_time_window=[a[4]for a in dates],
            reported_q61_half_gap_at_point001=ratio(D(3597381494131),D(1<<62)),
            rounded_rate_probe=dict(a=str(a),b=str(b),peak_time=format(tau,'.13g'),
                peak_gap_q20=format(gap(tau)*(1<<20),'.12g'),
                reference_gap_q20=format(gap(D('.001'))*(1<<20),'.12g'),
                separation_gain=ratio(gap(tau),gap(D('.001'))),actual_clock_tested=False))
    if 310 in docs:
        old,new=([num(x)for x in cells(310,n)[1:4]]for n in (24,25))
        out['prefix']=dict(source_row=310,percent_reduction_offset_sse_peak=[
            ratio(100*(x-y),x)for x,y in zip(old,new,strict=True)])
    if 320 in docs:
        cand=[cells(320,k)for k in (11,12)]
        eq=[num(c)for c in cells(320,23)[1:3]]
        out['byte_transfer']=dict(source_row=320,
            candidate_minus_equal_mix_nats=[str(num(row[1])-v)for row,v in zip(cand,eq,strict=True)],
            shortfall_vs_preregistered_file_count=[
              [max(0,int(row[-1])-int(row[k].split('/')[0]))for k in (3,5)]for row in cand])
    if 330 in docs:
        rows=[[int(num(c))for c in cells(330,k)[1:]]for k in (7,8,9)]
        tot=[2*sum(v)for v in zip(*rows,strict=True)]
        need(all(format(n,',') in line(330,11)for n in tot[:3]),'budget rollup')
        out['transaction_cost']=dict(source_row=330,six_steps_mac_affine_hia=tot[:3],
            single_step_state_bytes_by_scale=[v[-1]for v in rows],
            largest_to_smallest_mac=ratio(D(rows[-1][0]),D(rows[0][0])))
    if 2815 in docs:
        parameters=[int(num(c))for c in cells(2815,27)[1:]]
        dense,detached=([c for c in cells(2815,j)[1:]]for j in (28,29))
        need(dense==detached==['0/96']*3,'dense control')
        out['prior_dense']=dict(source_row=2815,parameters=parameters,test_steps_per_scale=96,
            errors_vs_reference_dense=[int(x.split('/')[0])for x in dense],
            errors_vs_reference_semantic_only=[int(x.split('/')[0])for x in detached])
    if 2876 in docs:
        inserted=[int(cells(2876,j)[4])for j in (15,16,17,18)]
        structured=[int(num(v))for v in cells(2876,26)[1:6]]
        english=[int(num(v))for v in cells(2876,30)[1:6]]
        differences=[row[-1]-row[0]for row in (structured,english)]
        one,multi=([int(num(v))for v in cells(2876,j)[1:]]for j in (40,41))
        need(differences==multi==one and sum(inserted)==29 and
             '9,396'in line(2876,11) and sum(inserted)*(196+128)==9396,'lineage')
        out['fact_feedback']=dict(source_row=2876,inserted=inserted,f32_writes=sum(inserted)*(196+128),
            structured_and_english_net=multi,extra_gain_over_initial_union=[a-b for a,b in zip(multi,one)])
    if 3219 in docs:
        n=[int(num(cells(3219,k)[2].split('/')[0]))for k in range(15,19)]
        rows=[[int(num(c))for c in cells(3219,k)[1:]]for k in range(28,32)]
        sums=list(map(sum,zip(*rows,strict=True)))
        net=[v[4]-v[5]for v in rows]
        w=[D(x)/y for x,y in zip(net,n,strict=True)]
        need(sum(n)==4735 and sums[4]-sums[1]==439 and sum(net)==148,'four graphs')
        out['adaptive_paths']=dict(source_row=3219,rows=n,scores_by_stage=sums,
            fourth_minus_frozen=[v[4]-v[1]for v in rows],fourth_minus_equal_writes=net,
            difference_without_pq3=sum(net)-net[1],
            macro_difference_vs_equal_writes=format(sum(w)/4,'.10g'),
            macro_difference_without_pq3=format((sum(w)-w[1])/3,'.10g'),
            independent_synthetic=finite_paths())
    if 3271 in docs:
        rows=[[int(num(x))for x in cells(3271,k)[1:]] for k in range(23,29)]
        sums=list(map(sum,zip(*rows,strict=True)))
        totals=[[int(num(x))for x in cells(3271,k)[3:6]]for k in range(13,18)]
        need(sums[1:]==[v[0] for v in totals[:3]] and all(sum(v)==sums[0] for v in totals)
             and totals[2]==totals[3]==totals[4],'six graph totals')
        need(all(v in line(3271,33)for v in ('9,313','8,813','4,525','592','23,243')),'dispatches')
        slots=[[int(num(x))for x in cells(3271,k)[2].split('/')]for k in (13,15,16)]
        out['six_graphs']=dict(source_row=3271,raw_rows_and_correct_once=sums,
            totals_1B_loop_small_table=totals[2],
            capacity_and_used_small_large_loop=slots,
            one_hop_passes=sum((9313,8813,4525,592)),passes_per_distinct_program=ratio(D(23243),D(9313)))
    if 3281 in docs:
        rows=[[int(num(c))for c in cells(3281,j)[1:5]]for j in (8,10,14,15,16,17)]
        need(all(sum(r[:3])==r[-1]for r in rows) and rows[0][-1]+20-27==rows[3][-1],'speech')
        out['speech']=dict(source_row=3281,correct_cross_speaker_of_360_dtw_ema_raw_arms=[v[-1]for v in rows],
                           small_arm_minus_dtw=rows[3][-1]-rows[0][-1])
    if 3397 in docs:
        prior,e1,e2=(cells(3397,j)for j in (32,38,39))
        def percent(c):
            return num(c[3].rstrip('%'))
        net=percent(e2)-percent(prior)
        need(net==D('7.14') and int(e2[4])-int(prior[4])==-1 and '50 个百分点'in line(3397,43),'robustness')
        out['cross_repo']=dict(source_row=3397,macro_recall_pp_over_predecessor=str(percent(e2)-percent(e1)),
            macro_recall_pp_over_parent=str(net),correct_change_over_parent=int(e2[4])-int(prior[4]),
            remaining_six_mean_pp_if_outlier_exactly_50=format((7*net-50)/6,'.8g'),
            symmetric_uncertainty_pp_from_2dp_averages=format(D('.01')*7/6,'.8g'))
    if 3405 in docs:
        need(all(x in line(3405,68)for x in ('6.65','0.191414','−0.293190')),'affine midpoint data')
        difference=abs(D('.191414')-D('.293190')-2*D('6.65e-8'))/4
        out['affine']=dict(source_row=3405,printed_midpoint_witness_approx=str(difference),
                           one_step_affine_bounds=[cells(3405,n)[1]for n in (74,75,76)])
    if 3417 in docs:
        counts=[int(cells(3417,n)[4]) for n in range(54,60)]
        sizes=[int(cells(3417,n)[1].split()[1])for n in range(54,60)]
        excess=[c-n//10 for c,n in zip(counts,sizes)]
        need(min(excess)>0 and all(int(cells(3417,n)[5])==0 for n in range(54,60)),
             'transfer guard failures')
        out['guard']=dict(source_row=3417,changed_per_scale_all_and_unseen=counts,
                         sample_sizes=sizes,excess_above_ten_percent=excess)
    return out


def run(qfile,cache,index,limit):
    b=qfile.read_bytes()
    need(sha(b)==QUEUE,'text queue')
    queue=json.loads(b)
    need(len(queue)==N==len({item[1]for item in queue}),'unique queue')
    if limit is None:
        limit=N
    if limit==0:
        limit=next((i for i,(_,oid,_,_) in enumerate(queue) if not(cache/oid).is_file()),N)
    need(1<=limit<=N,'use a positive prefix or 0 for longest existing prefix')
    counts=Counter()
    sizes=Counter()
    unparsed=[]
    witnesses=[]
    markers=Counter()
    by_theme=defaultdict(Counter)
    by_doc={}
    all_targets=defaultdict(set)
    documents={}
    manual={34,138,139,144,211,218,254,255,308,310,312,320,330,593,2474,2663,2815,2876,3219,3271,3280,3281,3397,3405,3415,3417,3419,3420,3432,4095}
    ordered=sha256()
    for j,(path,oid,zero,tip) in enumerate(queue[:limit],1):
        need(zero==0 and OID.fullmatch(tip),'locator')
        ext=Path(path).suffix.lower()
        raw=git(cache,oid)
        ordered.update(bytes.fromhex(oid)+sha256(raw).digest())
        counts[ext]+=1
        sizes[ext]+=len(raw)
        try:
            text=raw.decode('utf-8-sig')
        except UnicodeError:
            unparsed.append(j)
            continue
        lines=text.splitlines()
        if j in manual:
            documents[j]=lines
        if ext=='.md':
            units,targets=markdown(lines,path)
            by_doc[j]=[(t,tip)for t in sorted(targets)]
            for t in targets:
                all_targets[t].add(tip)
        else:
            # Auxiliary files are inspected for content cues, never assigned scientific outcomes.
            units=[(n,n,'',row)for n,row in enumerate(lines,1) if row.strip()]
        marks,seen=classify(units)
        prefix='md' if ext=='.md' else 'aux'
        if prefix=='md':
            markers.update(marks)
        data=[]
        for theme,loc in sorted(seen.items()):
            counter=by_theme[theme]
            counter[prefix+'_objects']+=1
            if prefix=='md':
                counter.update(name for name in loc if name!='mention')
                if {'positive_word','limitation_word'}<=loc.keys():
                    counter['both_signs']+=1
            data.append([LABELS.index(theme),*[loc.get(k) for k in ('mention','comparison','positive_word',
                                                                    'limitation_word','holdout_word')]])
        witnesses.append([j,data])
    expected={oid:(p,tip)for p,oid,_,tip in queue[:limit]}
    matched=set()
    refs={}
    known={}
    h=sha256()
    for line in index.open('rb'):
        h.update(line)
        oid,group,origin,themes,aliases=json.loads(line)
        if oid in expected:
            p,t=expected[oid]
            need(any(path==p and t in tips for path,tips in aliases),'wrong source tip')
            matched.add(oid)
        for path,tips in aliases:
            if path in all_targets:
                for t in all_targets[path].intersection(tips):
                    key=(path,t)
                    need(key not in refs,'two blobs at one location')
                    refs[key]=oid
            if 139 in documents and path=='tools/hcsn/direct_programmed_stem_20261227/r2/parameter_field/graph_edit_v2.py':
                if queue[138][3] in tips:
                    known['solver']=oid
    need(h.hexdigest()==INDEX and matched==set(expected),'historical index')
    per_doc=[]
    distinct=set()
    for j,targets in sorted(by_doc.items()):
        if not targets:
            continue
        found=[refs[k]for k in targets if k in refs]
        distinct.update(found)
        per_doc.append([j,len(targets),len(found),sha(compact(sorted(found)))])
    with localcontext() as ctx:
        ctx.prec=50
        selected=exact_examples(cache,documents,known)
    return dict(schema=1,queue_sha256=QUEUE,index_sha256=INDEX,script_sha256=sha(Path(__file__).read_bytes()),
        queue_length=N,verified_prefix=limit,remaining=N-limit,raw_binding_sha256=ordered.hexdigest(),
        scope='lexical retrieval from verified documents; no runtime assertions from word counts',
        counts_by_suffix=counts,bytes_by_suffix=sizes,bytes=sum(sizes.values()),utf8_errors=unparsed,
        representative_tips=len({item[3]for item in queue[:limit]}),topics=by_theme,
        markdown_documents_by_cue=markers,topic_keys=LABELS,
        witness_columns=['topic_id','mention','number_comparison','number_positive','number_limitation','number_holdout'],
        witnesses=witnesses,
        relative_record_links=dict(documents=len(per_doc),documents_with_match=sum(bool(r[2])for r in per_doc),
            references=sum(r[1] for r in per_doc),same_tip=sum(r[2] for r in per_doc),
            distinct_same_tip_blobs=len(distinct),rank_count_matched_sorted_oids_digest=per_doc),
        checked_examples=selected,executed_original_code=False,device_access=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('queue','cache','index','output'):
        parser.add_argument(name,type=Path)
    parser.add_argument('--limit',type=int,default=None,help='prefix count; 0 chooses longest available prefix')
    a=parser.parse_args()
    result=run(a.queue,a.cache,a.index,a.limit)
    a.output.write_bytes(compact(result)+b'\n')
    print({k:result[k]for k in ('verified_prefix','remaining','bytes','utf8_errors','counts_by_suffix')})


if __name__=='__main__':
    main()
