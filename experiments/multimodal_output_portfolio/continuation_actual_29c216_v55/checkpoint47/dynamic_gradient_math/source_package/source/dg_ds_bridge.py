"""Explicit actual-Row -> own-DAG adapter. No target/codec/model is invoked.

The caller supplies already-qualified same-endpoint hard Fractions and frozen
choices. Passing Python objects is not itself archive or runtime admission.
"""
from fractions import Fraction as F
import dg_contract as C
import dg_law as L
import dg_interval as I
import dg_root_input as RI


def original_pair(value):
    C.need(type(value) is dict and set(value)=={'n','d'}, 'Original exact pair schema')
    return I.rat([value['n'],value['d']])


def from_scored_rows(rows,choices,scores,origin):
    C.need(type(scores) in (list,tuple) and len(scores)==2,'Original complete pair of scored-row dictionaries')
    hard={}
    for i,(row,score) in enumerate(zip(rows,scores)):
        C.need(type(score) is dict and set(score)==set(row.nodes),'All same-row scored nodes')
        for key,item in score.items():
            C.need(type(item) is dict and 'value' in item and 'receipt' in item
                   and item['value']['node_identity']==row.nodes[key]['identity'],
                   'Original complete hard return from this exact current node')
            hard[(i,key)]=item['value']['hard']['joint']
    result=build(rows,choices,hard,origin)
    for name,entry in result['source_map'].items():
        entry['hard_return']=scores[entry['row']][entry['key']]
    return result


def build(rows, choices, hard, origin):
    C.need(type(rows) in (tuple,list) and len(rows)==2 and type(choices) is dict and type(hard) is dict,
           'Both complete actual rows and full frozen policy/hard tables')
    C.need(type(origin) is dict and origin.get('base_source_manifest_sha256')==C.DS_MF,
           'Exact DS scientific base source; successor identity is a separate gate')
    C.need(origin.get('forward_source_manifest_sha256') in (C.DS_MF,C.ROOT_FORWARD_MF),
           'Exactly one registered frozen forward source, no arbitrary compatible identity')
    if origin['forward_source_manifest_sha256']==C.ROOT_FORWARD_MF:
        C.need(all(row.root_exposure==RI.record(row.root_exposure['input']) for row in rows)
               and rows[0].root_exposure==rows[1].root_exposure,
               'Complete same shared ROOT input and original exact source hash')
    C.need(rows[0].W_sha256==rows[1].W_sha256 and all(row.index==i and row.endpoint=='current'
           and 1<=len(row.nodes)<=211 for i,row in enumerate(rows)), 'Same current W and two finite rows')
    expected={(i,key) for i,row in enumerate(rows) for key in row.nodes}
    C.need(set(choices)==set(hard)==expected and all(type(x) is F and 0<=x<=1 for x in hard.values()),
           'Every original node hard quality, with no recomputation or missing policy choice')
    nodes=[];laws={}; source_map={};row_roots=[]; flow_map={}
    for i,row in enumerate(rows):
        seen=set()
        for key,node in reversed(tuple(row.nodes.items())):
            name='r%d:'%i+key;choice=choices[(i,key)]
            decision=F(1,2000) if node['remaining_flows'] else F(0)
            fees=row.fees
            C.need(all(type(fees[k]) is F and fees[k]>=0 for k in ('root','emit','flow')),
                   'Original exact paid tariff fields')
            if choice=='stop':
                item={'id':name,'kind':'leaf','role':'hard_stop','offset':hard[(i,key)]-fees['emit']-decision}
            elif choice=='reset':
                child=node['children']['reset']
                C.need(child is not None and child in seen,'Actual prior reset child, never root reconstruction')
                item={'id':name,'kind':'add_cost','role':'reset','children':('r%d:'%i+child,),
                      'offset':-F(1,2000)-decision}
            else:
                C.need(type(choice) is str and choice.startswith('flow:') and choice[5:] in node['children']['flows'],
                       'One real issued exposure slot, not argmax recomputation')
                children=node['children']['flows'][choice[5:]]
                C.need(len(children)==16 and all(c in seen for c in children), 'Original ordered16 child identities')
                signal=row.signals[key]['value'];original=signal['law']
                law=L.from_f64_words(original['input_f64le'])
                saved_p=tuple(original_pair(x) for x in original['p'])
                saved_dp=tuple(tuple(original_pair(x) for x in col) for col in original['dp'])
                C.need(saved_p==law['p'] and saved_dp==law['dp']
                       and tuple(original['law_from_project_indices'])==C.LAW_TO_PROJECT,
                       'Every actual atom and both interaction derivative terms match frozen law')
                lname='r%d:'%i+signal['identity']
                value={'p':law['p'],'h':C.H,'beta':C.BETA,'source_identity':signal['identity']}
                C.need(lname not in laws or laws[lname]==value,'Shared signal may only share identical law words')
                laws[lname]=value
                item={'id':name,'kind':'risk','role':'flow','children':tuple('r%d:'%i+c for c in children),
                      'law':lname,'gamma':C.GAMMA,'inside_fee':fees['flow'],
                      'offset':-(F(0) if node['entry_paid'] else F(1,2000))-decision}
                flow_map[name]={'row':i,'key':key,'slot':choice[5:],'law':law,'law_id':lname,
                                'signal_identity':signal['identity'],'children':tuple(children)}
            nodes.append(item);seen.add(key)
            source_map[name]={'row':i,'key':key,'node_identity':node['identity'],
                              'original_node_receipt':row.refs[key],'choice':choice,
                              'hard_source_key':(i,key)}
        root='r%d:root-prefix'%i
        nodes.append({'id':root,'kind':'add_cost','role':'root_prefix','children':('r%d:root'%i,),
                      'offset':-row.fees['root']})
        row_roots.append(root)
    laws['fixed-external-mu']={'p':C.MU,'h':C.INITIAL_H,'beta':C.INITIAL_BETA,'source_identity':'fixed-mu-half-half'}
    nodes.append({'id':'initial','kind':'risk','role':'initial','children':tuple(row_roots),
                  'law':'fixed-external-mu','gamma':F(1),'inside_fee':F(0),'offset':F(0)})
    graph={'schema':C.PROFILE+'.own-dag','nodes':tuple(nodes),'laws':laws,'root':'initial',
           'origin':{**origin,'hard_values_held_fixed':True,'selected_actions_held_fixed':True,
                     'external_mu':C.MU,'W_sha256':rows[0].W_sha256}}
    return {'graph':graph,'flow_map':flow_map,'source_map':source_map,
            'actual_producer_or_saved_reader_admitted_here':False,'live_contexts_created':0}
