"""Protocol checks on synthetic inputs and author TRAIN only."""
from openpi_score import *
from openpi_grid import pages,allow
def trial(root):
    seen=['Put the silver key in a drawer.','Place a letter in the drawer.','The key is on the desk.']
    v=spans(seen)
    need('put the silver'in v and 'silver key in'in v and 'drawer place'not in v and v['letter']==2,'candidate spans')
    need('silver key'in spans(seen[:1])and 'letter'not in spans(seen[:1]),'prefix')
    name=list(v);q=dict(sentence_texts=seen,participants=name)
    slots=len(v);keys=tuple(v.values());a=name.index('key');b=name.index('letter')
    rec=[('synthetic',[1,2,3],q,keys)]
    refs=[[{'key':{('in a pouch','in a drawer'),('in a pouch','inside the drawer')}},
           {'letter':{('on the pad','in the drawer')},'implied token':{('in the drawer','on the desk')}},
           {'key':{('in the drawer','on the desk')}}]]
    def zeros():
        return dict(state=[['-']*4 for _ in name],rank=[[[]for _ in seen]for _ in name],events=[[]for _ in seen])
    x=zeros()
    x['state'][a][1]='drawer';x['state'][a][2]='in a drawer';x['state'][a][3]='on the desk'
    x['rank'][a][0]=['in the drawer'];x['rank'][b][1]=['in the office','drawer']
    x['events'][1]=[[b,'in the drawer'],[a,'on the table']]
    z=zeros()
    shape(q,keys,x,True);shape(q,keys,z,True)
    r=measure(rec,refs,{'base':[z],'new':[x]},['new/base'])
    d=r['denominators'];c=r['per_arm']['new']['all']
    need((d['all'],d['no_page_slot'],d['visible'],d['multiple_after'],d['other_and_changed'])==(4,1,3,1,2),'strata')
    need((c['state_core'],c['state_text'],c['rank1_core'],c['rank5_core'],c['event_core'],c['linked_before_after'])==(2,1,1,2,1,1),'values')
    need(r['events']['new']['event_core_f1']==1/3 and r['comparisons']['new/base']['state_core']['gain']==2,'event pairing')
    fails=0
    for bad in range(5):
        g=zeros()
        if bad==0:g['state'][b][1]='office'
        if bad==1:g['rank'][a][1]=['house']*2
        if bad==2:g['events'][0]=[[b,'house']]
        if bad==3:g['events'][1]=[[a,'office'],[a,'home']]
        if bad==4:g['rank'][a][0]=['?']
        try:shape(q,keys,g,True)
        except ValueError:fails+=1
    need(fails==5,'rejections')
    need(not allow('Health','sunlight',seen) and allow('Home and Garden','desk',seen),'topic checks')
    allowed,_,counts=pages(root,'train')
    items=[]
    for url,(ids,ss)in allowed.items():
        vv=spans(ss)
        items.append(('train',ids,dict(sentence_texts=ss,participants=list(vv)),tuple(vv.values())))
    gold,audit,h=reference(root,'train',items)
    summary=Counter()
    for page in dimensions(items,gold):
        for cells in page:
            for *_,keys in cells:summary.update(keys)
    need(summary['all']==audit['unique_steps_entities'],'training consistency')
    return dict(scope='training and synthetic only',pages=len(items),steps=sum(len(u)for _,u,_,_ in items),
       checks=counts,selected_metadata=audit,source_answers=h,reference_groups=summary,synthetic_arms=2,
       rejected=fails,simultaneous_changes=True)
if __name__=='__main__':print(json.dumps(trial(Path(sys.argv[1])),sort_keys=True))