"""Callable finite validation on exported actual words; never calls a model.

The source/archive extractor and runtime admission are deliberately separate.
This function does not accept an upstream 'passed' boolean as source evidence.
"""
from fractions import Fraction as F
import dg_contract as C
import dg_interval as I
import dg_wire as W
import dg_law as L
import dg_exposure as E
import dg_dag as D
import dg_jvp as J


def calculate(inputs):
    C.need(type(inputs) is dict and set(inputs)=={'schema','graph','marginal_words','directions','exposures'}
           and inputs['schema']==C.PROFILE+'.algebra-input', 'Exact finite validation input')
    graph=inputs['graph'];D.validate(graph)
    flow_ids={n['law'] for n in graph['nodes'] if n['kind']=='risk' and n['role']=='flow'}
    C.need(type(inputs['marginal_words']) is dict and set(inputs['marginal_words'])==flow_ids,
           'All and only actual flow probability words')
    C.need(all(type(words) is tuple and len(words)==4 for words in inputs['marginal_words'].values()),
           'Original four-word tuple ABI')
    law_records={key:L.from_f64_words(words) for key,words in inputs['marginal_words'].items()}
    for key,record in law_records.items():
        C.need(record['p']==graph['laws'][key]['p'],'Actual word-law and complete graph share all16 masses')
    primal=D.forward(graph);reverse=D.reverse(graph,primal)
    law_vjp={key:L.vjp(record,reverse['probability_bar'][key]) for key,record in law_records.items()}
    directions=inputs['directions']
    C.need(type(directions) is tuple and len(directions)==4,'Exactly four independent raw-moment directions')
    directional=[];labels=set()
    for entry in directions:
        C.need(type(entry) is dict and set(entry)=={'label','marginal_tangents'}
               and type(entry['label']) is str and 1<=len(entry['label'])<=64 and entry['label'] not in labels
               and type(entry['marginal_tangents']) is dict and set(entry['marginal_tangents'])==flow_ids
               and all(type(d) is tuple and len(d)==4 for d in entry['marginal_tangents'].values()),
               'Complete uniquely named marginal direction')
        labels.add(entry['label'])
        tangents={key:L.jvp(record,entry['marginal_tangents'][key]) for key,record in law_records.items()}
        for key,law in graph['laws'].items():
            if key not in tangents:tangents[key]=tuple(F(0) for _ in law['p'])
        independent=J.directional(graph,tangents)
        comparison=J.necessary_reverse_overlap(reverse,tangents,independent)
        C.need(comparison['necessary_overlap'],'Independent directional intervals must overlap')
        directional.append({'label':entry['label'],'law_tangents':tangents,
                            'independent':independent,'comparison':comparison})
    exposures=inputs['exposures'];out=[];names=set()
    C.need(type(exposures) is tuple and len(exposures)<=96,'Bounded actual selected exposure records')
    for item in exposures:
        C.need(type(item) is dict and set(item)=={'id','row','physical_identity','alpha','drives','held_bar','dalpha','ddrives'}
               and type(item['id']) is str and item['id'] not in names and type(item['row']) is int
               and item['row'] in (0,1) and type(item['physical_identity']) is str,
               'Complete distinct actual exposure interface')
        names.add(item['id'])
        C.need(all(type(item[k]) is tuple for k in ('alpha','drives','dalpha','ddrives'))
               and all(type(row) is tuple for row in item['drives']+item['ddrives']),
               'Canonical complete exposure tuple ABI shared with the independent reader')
        C.need(type(item['held_bar']) is tuple and len(item['held_bar'])==5
               and all(type(x) is F for x in item['held_bar']), 'Full exact lifted physical cotangent')
        forward=E.forward(item['alpha'],item['drives'])
        slope=E.jvp(item['alpha'],item['drives'],item['dalpha'],item['ddrives'])
        pulled=E.vjp(item['alpha'],item['drives'],tuple(I.iv(x) for x in item['held_bar']))
        left=sum((a*b for a,b in zip(item['held_bar'],slope)),F(0))
        right=I.total([I.scale(a,b) for a,b in zip(pulled['alpha_bar'],item['dalpha'])]+
            [I.scale(a,b) for row,drow in zip(pulled['drive_bar'],item['ddrives']) for a,b in zip(row,drow)])
        C.need(right==(left,left),'Complete simultaneous-exposure dual pairing')
        out.append({'id':item['id'],'forward_real_extension':forward,'direction':slope,'reverse':pulled,
                    'dual_left':left,'dual_right':right,'RNE_primal_reproduced':False})
    return {'schema':C.PROFILE+'.algebra-result','input_pin':W.fingerprint(inputs),
        'law_records':law_records,'primal':primal,'reverse':reverse,'law_vjp':law_vjp,
        'directions':tuple(directional),'exposures':tuple(out),
        'counts':{'forward_passes':1,'reverse_passes':1,'raw_moment_directional_passes':4,
                  'flow_laws':len(law_records),'exposure_records':len(out)},
        'physical_primitives_or_codec_called':False,'source_archive_admitted_here':False,
        'full_model_gradient_error_bound':None,'actual':None}
