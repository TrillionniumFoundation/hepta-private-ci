"""Aggregate-only evidence checks. This file never opens documents or renders media."""
from copy import deepcopy
import json
from pathlib import Path
import sys


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def check_page(page,n):
    records=page['counts']
    need([q['dpi'] for q in records]==[144,216,432],'resolution')
    for q in records:
        need(q['other_differences']==0 and q['header']==[0]*8,'template')
        need(len(q['body'])==n and all(len(r)==8 and all(type(y) is int and y>=0 for y in r)
                                      for r in q['body']),'sample grid')
        need(q['page_differences']==sum(sum(r) for r in q['body']),'page mismatch count')
    need(page['pixel_equal'] is all(not q['page_differences'] for q in records),'equality flag')


def check(probes,formal):
    need([p['group'] for p in probes]==['ordinary','lookalike','other'],'probe groups')
    names=set()
    aliases=[]
    valid_changes=invalid_changes=unchanged=invalid_equal=0
    for p in probes:
        check_page(p['page'],10)
        need(len(p['items'])==10,'probes')
        for i,v in enumerate(p['items']):
            need(v['test'] not in names,'repeated')
            names.add(v['test'])
            vals=[q['body'][i] for q in p['page']['counts']]
            need(vals==v['diff'] and v['identical_pixels'] is (not any(map(sum,vals))),'row decision')
            if not v['changes']:
                need(v['identical_pixels'],'same record')
                unchanged+=1
            elif v['admissible']:
                valid_changes+=1
                if v['identical_pixels']:
                    aliases.append(v['test'])
            else:
                invalid_changes+=1
                invalid_equal+=int(v['identical_pixels'])
            if v['test']=='two_services':
                need(all(q[1]>0 for q in vals),'service separation')
    need((valid_changes,invalid_changes,unchanged)==(24,4,2),'denominators')
    need(formal['release'] is False and formal['modal_input']=='gray pixels','scope')
    for k,n in [('synthetic',4),('next',10)]:
        check_page(formal[k],n)
        need(formal[k]['pixel_equal'],'exact replay')
    c=formal['collision']
    need(c['posthoc'] is True and len(aliases)==8 and c['selected']==aliases,'collision support')
    check_page(c['comparison'],8)
    need(c['comparison']['pixel_equal'],'isolated page')
    catalog=formal['catalog']
    variants=catalog['trials']
    need(len(variants)==5 and len({tuple(v['codepoints']) for v in variants})==5,'unique candidates')
    hits=[]
    for i,v in enumerate(variants):
        check_page(v['result'],1)
        if v['result']['pixel_equal']:
            hits.append(i)
    need(hits==[0,1,2,3],'shortlist')
    pools=[[0,4],[4],[0,1,2,3,4],[1,4]]
    need([s['pool'] for s in catalog['shortlists']]==pools,'pool membership')
    for s in catalog['shortlists']:
        matched=[i for i in s['pool'] if i in hits]
        status='none' if not matched else 'ambiguous' if len(matched)>1 else 'unique_in_list'
        need(s==dict(pool=s['pool'],matched=matched,status=status),'pool decision')
    return dict(replay_rows=14,replay_slots=98,trial_rows=30,same=unchanged,
                valid_distinct=valid_changes,visually_distinct=valid_changes-len(aliases),
                pixel_equal_but_distinct=aliases,invalid_input_pairs=invalid_changes,
                invalid_equal=invalid_equal,page_zero_difference_changes=len(aliases),
                matching_encodings=len(hits),unique_wrong_if_truth_absent=catalog['shortlists'][-1]['matched']==[1])


def main(a,b):
    probes=json.loads(a.read_bytes())
    formal=json.loads(b.read_bytes())
    result=check(probes,formal)
    rejected=0
    for i in range(9):
        x=deepcopy(probes)
        y=deepcopy(formal)
        if i==0:x.pop()
        if i==1:x[0]['items'][0]['identical_pixels']=False
        if i==2:x[1]['page']['counts'][1]['header'][0]=1
        if i==3:x[2]['items'][-1]['diff'][0][7]+=1
        if i==4:y['synthetic']['counts'].pop()
        if i==5:y['next']['counts'][1]['body'].pop()
        if i==6:y['collision']['comparison']['pixel_equal']=False
        if i==7:y['catalog']['shortlists'][2]['matched']=[0]
        if i==8:y['release']=True
        try:
            check(x,y)
        except ValueError:
            rejected+=1
    need(rejected==9,'false acceptance')
    print(json.dumps(dict(result,trace_mutations_rejected=rejected),sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
