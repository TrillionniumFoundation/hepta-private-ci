"""Independent synthetic source groups, three English and three Chinese in each split."""
from pathlib import Path
import json,random,hashlib,re
from collections import Counter

sha=lambda b:hashlib.sha256(b).hexdigest()
canonical=lambda x:json.dumps(x,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()
actions=['sum','count','maximum','minimum']
groups=[
('Kilograms of flour in each bin',[27,13,52,41,15],None,'What is {a}?',['the total weight of flour','the number of bins','the weight of the fullest bin','the weight of the lightest bin']),
('各展厅的灯具数',[18,42,29,14],None,'请告诉我{a}。',['全部灯具的总数','展厅的数量','灯具最多的展厅有几盏灯','灯具最少的展厅有几盏灯']),
('Daily ticket sales',[140,105,175],(1,0,3,2),'Please ignore {b}. Find {a}.',['tickets sold over all days','the number of days in this series','the largest daily sale','the smallest daily sale']),
('不同作坊的每周产量',[89,75,121,103,72,24],(2,3,0,1),'请计算 {a} ，不需要 {b} 。',['所有作坊的产量之和','作坊总数','最高的周产量','最低的周产量']),
('Money raised by each class',[350,115,287,96],(3,2,1,0),'The requested value is {a}. The unused value is {b}.',['the combined amount of money','the count of classes','the maximum amount raised','the minimum amount raised']),
('每张照片占用的空间',[71,50,19,42,86],(1,0,3,2),'我不需要 {b} ，请查一下 {a} 。',['照片总共占用多少空间','照片一共有几张','占用空间最多的照片有多大','占用空间最少的照片有多大']),
('The amounts of rain over several weeks',[26,51,9,19],(2,3,0,1),'What matters here is {a}. Discard {b}.',['total rainfall across the weeks','the number of weeks','the amount in the wettest week','the amount in the driest week']),
('工人各自搬运的箱数',[30,22,49,16,35],(3,2,1,0),'原来的表格里写的是 {b} ，我想改成 {a} 。',['整个小组合计搬了几箱','有几位工人','一个人搬得最多的箱数','一个人搬得最少的箱数']),
('Batteries sold by individual stores',[104,238,192],(1,0,3,2),'Do not calculate {b}. The answer field expects {a}.',['the total quantity sold','the store count','the highest sales figure','the lowest sales figure']),
('每趟车实际运送的人数',[56,72,63,84,27,40],(2,3,0,1),'我要核实的是 {a} ，而非 {b} 。',['累计运送的人次','发车的趟数','单趟最多的人数','单趟最少的人数']),
('Distances flown by each bird',[315,282,370,258,240],(3,2,1,0),'Fill in {a}. Someone else will handle {b}.',['the distance covered by the flock in total','the number of birds','the longest distance','the shortest distance']),
('几次测量所得的电流读数',[38,49,31,46],(1,0,3,2),'不要回答 {b} ，只需列出 {a} 。',['这些测量值的总和','总共做了多少次测量','读数中的最大值','读数中的最小值'])
]
rows=[]
for g,(subject,readings,pairs,form,names) in enumerate(groups):
    lang='english' if g%2==0 else 'chinese'
    values=sum(readings),len(readings),max(readings),min(readings)
    assert len(set(values))==4
    for i,phrase in enumerate(names):
        b=None if pairs is None else pairs[i]
        req=subject+('. ' if lang=='english' else '。')+form.format(a=phrase,b='' if b is None else names[b])
        payload=dict(readings=readings,request=req)
        rows.append(dict(body=payload,group=g,language=lang,split='train' if g<6 else lang,pair=b,
                         action=actions[i],value=values[i],key=sha(canonical(payload))))
    if pairs is not None:
        bag=lambda i:Counter(re.findall(r'\w+',canonical(rows[i-4]['body']).decode().lower()))
        for i in range(4):
            assert pairs[pairs[i]]==i and pairs[i]!=i and bag(i)==bag(pairs[i])
assert len(set(r['key'] for r in rows))==len(rows)==48
random.Random(43792).shuffle(rows)
with Path('PANEL.json').open('x') as f:json.dump(rows,f,indent=2,ensure_ascii=False)

