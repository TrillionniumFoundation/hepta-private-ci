"""Offline heuristic edits, separate from the original current-only actor."""
from fractions import Fraction as F
import at_contract as C
from wa_io import need
from wa_graph import rat,wire,features,feature_bytes
from wa_actor import infer_current

def initial():return {a:[int(a=='stop')]+[0]*8 for a in C.ACTIONS}

def predictions(view,weights):
    rows=[]
    for row in view['rows']:
        records={}
        for n in row['nodes']:
            p=infer_current(n,weights);x=features(n)
            records[n['key']]={'identity':n['identity'],'legal_actions':n['legal_actions'],
                'visible_feature_hex':None if len(n['legal_actions'])==1 else feature_bytes(x).hex(),
                'choice':p['choice'],'scores':p['scores']}
        rows.append({'index':row['index'],'nodes':records})
    return rows

def proposal_site(view,current,labels,step):
    entries=[]
    for row in view['rows']:
        i=row['index']
        for n in row['nodes']:
            aa=n['legal_actions']
            if len(aa)==1:continue
            p=current[i]['nodes'][n['key']];s={a:rat(p['scores'][a]) for a in aa};label=labels[(i,n['key'])]
            competitor=max([a for a in aa if a!=label],key=lambda a:s[a])
            margin=s[label]-s[competitor];violation=F(1)-margin
            if violation>0:
                entries.append({'row':i,'key':n['key'],'label':label,'competitor':competitor,
                    'margin':wire(margin),'violation':wire(violation),
                    'z':[int(v>=F(1,2)) for v in features(n)],'visible_feature_hex':p['visible_feature_hex']})
    entries.sort(key=lambda e:(-rat(e['violation']),e['row'],e['key']))
    return {'ordered_positive_margin_violations':entries,
        'selected_index':None if not entries else (step-1)%len(entries),
        'selected':None if not entries else entries[(step-1)%len(entries)],
        'teacher_label_is_true_argmax_claimed':False}

def edit(weights,site,size):
    need(size in C.STEP_SIZES and site['label']!=site['competitor'] and site['z'][0]==1,
         'Two nonzero integer proposals from the same origin')
    out={a:list(v) for a,v in weights.items()}
    for j,z in enumerate(site['z']):out[site['label']][j]+=size*z;out[site['competitor']][j]-=size*z
    need(out!=weights and all(type(x) is int and -64<=x<=64 for v in out.values() for x in v),
         'Actual shared parameter edit, without clipping or node-specific parameters')
    return out

