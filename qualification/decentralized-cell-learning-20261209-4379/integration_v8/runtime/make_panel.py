"""Synthetic routing tasks. One complete four-way block per group. Labels stay local."""
from pathlib import Path
import hashlib,json,random,re
from collections import Counter
sha=lambda b:hashlib.sha256(b).hexdigest()
canonical=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
# Each position is a different local operator. Candidate names and order never enter the model prompt.
tools=['sum','count','maximum','minimum']
groups=[
('train','parcel weights',[9,17,22,34],None,['sum of the weights','count of the parcels','maximum parcel weight','minimum parcel weight']),
('train','lap times',[45,33,51,39,55],None,['combined time across laps','number of completed laps','highest lap time','lowest lap time']),
('train','workshop fees',[81,23,76],None,['total cost of all workshops','number of workshops listed','largest fee among workshops','smallest fee among workshops']),
('train','harvest sizes',[23,12,17,33,15,16],None,['total yield across fields','number of fields harvested','greatest yield per field','least yield per field']),
('train','book prices',[12,41,20,45],(1,0,3,2),['the total price','the number of books','the largest price','the smallest price']),
('train','journey distances',[23,75,42,11,81],(2,3,0,1),['the sum of distances','the number of journeys','the maximum distance','the minimum distance']),
('familiar','package weights',[55,82,47,22],None,['total weight across packages','number of packages listed','largest package weight','smallest package weight']),
('familiar','rental fees',[34,42,37],None,['sum of the fees','count of the rentals','highest rental fee','lowest rental fee']),
('familiar','chapter lengths',[20,17,36,51,15,24],(3,2,1,0),['the sum of lengths','the number of chapters','the maximum length','the minimum length']),
('shift','barometer readings',[98,102,94,92,105],(1,0,3,2),['the arithmetic sum','the observation count','the maximum reading','the minimum reading']),
('shift','turbine outputs',[321,227,117,154],(2,3,0,1),['the combined output','the number of turbines','the largest output','the smallest output']),
('shift','reservoir levels',[83,60,79],(3,2,1,0),['the total across all gauges','the number of gauges','the highest level','the lowest level']),
]
rows=[]
for g,(split,topic,values,pair,phrases) in enumerate(groups):
    ys=(sum(values),len(values),max(values),min(values))
    assert len(set(ys))==4
    for y,term in enumerate(phrases):
        if pair is None: tail='Give me the '+term+'.'
        elif split!='shift':tail='Return '+term+', not '+phrases[pair[y]]+'.'
        else:tail='Disregard '+phrases[pair[y]]+'. What I need is '+term+'.'
        payload={'readings':values,'request':'Here are '+topic+'. '+tail}
        rows.append({'group':g,'split':split,'pair':None if pair is None else pair[y], 'body':payload,'action':tools[y],
                     'value':ys[y],'key':sha(canonical(payload))})
    if pair:
        lex=lambda i:Counter(re.findall('[a-z0-9]+',canonical(rows[-4+i]['body']).decode().lower()))
        assert all(lex(i)==lex(pair[i]) and pair[pair[i]]==i for i in range(4))
assert len(rows)==48==len({x['key'] for x in rows})
random.Random(4379).shuffle(rows)
with Path('PANEL.json').open('x') as f:json.dump(rows,f,indent=2)
protocol={
'population':'48 handcrafted English microtasks. No live user, provider output, or hidden grade. Answers are deterministic and distinct over the stated 4 operators.',
'unit':'12 complete blocks of 4 tasks. 6 train, 3 familiar-domain held out, 3 shifted with a new discourse cue order. All blocks have new numerals.',
'primary':'Qwen3-0.6B, CPU fp32 single-thread, final token normalized Q24 frozen representation, affine centered SUM ridge (lambda=trace(centered train Gram)/24) trained once on all train labels; no tuning. Highest score unique, ties abstain.',
'baselines':['majority-tie all abstain; random theoretical balanced 25%','action-name match regardless of negation (unique only)','word counts L2 and 3-5 character grams L2, same ridge regularizer; train-only vocabulary','Q24 cosine centroid'],
'diagnostics':['task and complete-block accuracy including abstentions as misses','12 pairs with identical word histograms including 6 shifted pairs, evaluate double-correct and swapped choices','turn off two training groups containing negation','one frozen teacher route per row; grouped prefix order 0..5; each evaluation is predeclared, never picked by performance'],
'cloud':'new private CPU Kaggle job, declared model only. No labels, IDs, tools, prior grant, repository fixture, user data or signatures transported. No network. Exactly 48 independent single-row forwards; one model load, deadline 540s internal / 600 provider.',
'raw':'raw final token fp32 little-endian and digest per row, local L2/Q24 recheck, q24 digest stored cloud-side. Strict pins inherited from V5 and V6.',
'submit_once':'V6 request excluded. No reuse of its body, id or outcome.',
'panel_sha256':sha(Path('PANEL.json').read_bytes())}
with Path('PROTOCOL.json').open('x') as f:json.dump(protocol,f,indent=2)
print(protocol['panel_sha256'])

