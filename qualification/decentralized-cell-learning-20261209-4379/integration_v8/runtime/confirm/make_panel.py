"""New paired negatives. Same calibration anchors. No holdout dependences in the training stage."""
from pathlib import Path
import json,hashlib,re,random
from collections import Counter
sha=lambda b:hashlib.sha256(b).hexdigest()
canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
prior=json.loads(Path('../PANEL.json').read_bytes())
assert sha(Path('../PANEL.json').read_bytes())=='17a9de1d102f945a78227527baeea5549c5ce68cd125841fbb0a22fdf17859d4'
panel=[v for v in prior if v['split']=='train']
assert len(panel)==24
groups=[
('Sample packet lengths',[121,97,118,148],(1,0,3,2),'I asked for {a}. The dashboard mislabeled that as {b}.',['the combined length','the packet count','the greatest length','the least length']),
('Ferry journey durations',[46,63,32,50,17],(2,3,0,1),'The rejected statistic was {b}. The desired statistic is {a}.',['the total duration','the number of crossings','the slowest crossing time','the quickest crossing time']),
('Museum visitor totals by day',[140,227,196],(3,2,1,0),'For checking purposes ignore {b} and provide {a}.',['attendance over the entire period','the number of days','attendance on the busiest day','attendance on the quietest day']),
('Wind speeds',[16,23,47,27,33,61],(1,0,3,2),'Please compute {a} instead of {b}.',['the sum of the readings','how many readings were made','the maximum recorded speed','the minimum recorded speed']),
('Pages printed during each shift',[125,95,170,82],(2,3,0,1),'Use {a}. The earlier request for {b} is obsolete.',['the total number of pages','the number of shifts','the peak pages per shift','the fewest pages in any shift']),
('Durations of individual recordings',[223,108,250,131,120],(3,2,1,0),'Do not give me {b}. Report {a}.',['the full playlist length','how many recordings there are','the duration of the longest recording','the duration of the shortest recording']),
('每盒糖果的颗数',[13,25,14,36],(1,0,3,2),'需要 {a} 。请忽略 {b} 。',['所有盒子的糖果总数','盒子的数量','最多一盒的颗数','最少一盒的颗数']),
('各次跑步的距离',[82,100,94],(2,3,0,1),'请跳过 {b} ，我只想知道 {a} 。',['累计里程','跑步次数','最长的一次距离','最短的一次距离']),
('几本书各自的价格',[24,56,19,60,50],(3,2,1,0),'请返回 {a} ，不要返回 {b} 。',['合计金额','书的本数','最贵一本的价格','最便宜一本的价格']),
('每小时采集的降水量',[13,12,27,31,22,20],(1,0,3,2),'此前要求计算 {b} ，现在改成计算 {a} 。',['总降水量','记录条数','单小时最高降水量','单小时最低降水量']),
('各队获得的分数',[88,49,102,64],(2,3,0,1),'请给出 {a} 。无需再计算 {b} 。',['全部队伍得分之和','队伍数量','最高分','最低分']),
('每段旅程的时长',[14,32,25,33,26],(3,2,1,0),'不考虑 {b} ，本次需要 {a} 。',['总耗时','旅程段数','耗时最长的时长','耗时最短的时长'])
]
names=['sum','count','maximum','minimum']
for g,(topic,nums,pairs,template,labels) in enumerate(groups,6):
    choices=(sum(nums),len(nums),max(nums),min(nums))
    assert len(set(choices))==4
    for i,term in enumerate(labels):
        nxt=pairs[i]
        query=topic+('. ' if g<12 else '。')+template.format(a=term,b=labels[nxt])
        body={'readings':nums,'request':query}
        panel.append(dict(split='english' if g<12 else 'chinese',action=names[i],value=choices[i],group=g,
                          key=sha(canonical(body)),body=body,pair=nxt))
    lex=lambda i:Counter(re.findall(r'\w+',canonical(panel[i-4]['body']).decode().lower()))
    assert all(lex(i)==lex(pairs[i]) and pairs[pairs[i]]==i and pairs[i]!=i for i in range(4))
assert len(set(r['key'] for r in panel))==72
assert len(set(r['key'] for r in panel)&set(r['key'] for r in prior))==24
random.Random(43791).shuffle(panel)
protocol={
'calibration':'24 original training bodies and labels re-encoded for a single internally consistent new execution. Compare exact hashes and drift against original before interpreting. Original holdout items excluded.',
'new':'12 new contexts with four distinct actions each. 6 English, 6 Chinese. Same multiset of Unicode word spans on each of 24 minimal pairs. Each context has its own syntax. These are handcrafted items, not users or autonomous policy episodes.',
'outcomes':'Fixed raw single-row Qwen3-0.6B affine ridge trace/n intercept. Report all 48 and both languages, both-correct count on paired reversals and complete group success. No hyperparameter choices, no constraints relating test items, no test labels used before predictions.',
'control':'majority ties abstain, Unicode word unigrams, 3-5 character ngrams, individual group nearest centroid, paired negation logic diagnostic kept distinct from learned systems.',
'correction':'Before any new scores, existing REPAIR algorithm frozen. Each target training source is reclassified only by the five other groups. Use primary strict 3-out-of-5 unique-permutation voting as selected after original panel. If no strict majority for any group, deny update. Require each training block contains each action exactly once. No corresponding constraint on test scoring. Compare raw, summed assignment and independent row controls. All 1530 nontrivial one-source label reassignments, no feature changes.',
'claims':'Because training anchors are repeats and the rule was selected using old data, holds only on this six-group setting. New examples are a predictive transfer check. They do not independently test repair on different donors.',
'transport':'Private CPU Kaggle with pinned managed assets and network disabled. Only constructed unlabeled bodies and fixed public model metadata transported. 72 single CPU forwards, 540s internal deadline, 600s provider timeout.',
'cost':'Measure actual token count, runtime and raw feature counts. Unreported service billing cannot be set to zero.',
'prior_score_sha256':sha(Path('../SCORES.json').read_bytes()),
'prior_used_for_selection':True,'repair_source_sha256':sha(Path('../repair.py').read_bytes()),
'block_source_sha256':sha(Path('../blocks.py').read_bytes())}
with Path('PANEL.json').open('x') as f:json.dump(panel,f,ensure_ascii=False,indent=2)
protocol['panel_sha256']=sha(Path('PANEL.json').read_bytes())
with Path('PROTOCOL.json').open('x') as f:json.dump(protocol,f,ensure_ascii=False,indent=2)
print(protocol['panel_sha256'])
