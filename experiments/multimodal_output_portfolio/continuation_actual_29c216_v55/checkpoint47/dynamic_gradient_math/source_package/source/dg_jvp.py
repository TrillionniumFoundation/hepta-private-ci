"""Independent raw-moment directional recurrence, without q/g or reverse imports."""
from fractions import Fraction as F
import dg_interval as I
import dg_contract as C


def root(a):
    C.need(F(1)<=a[0]<=a[1]<=65,'Independent radicand bound')
    unit=1<<96; ends=[]
    for value,upper in ((a[0],False),(a[1],True)):
        lo,hi=unit,16*unit;steps=0
        while lo+1<hi:
            mid=(lo+hi)//2
            if mid*mid*value.denominator<=value.numerator*unit*unit:lo=mid
            else:hi=mid
            steps+=1;C.need(steps<=101,'Bounded bisection')
        exact=lo*lo*value.denominator==value.numerator*unit*unit
        ends.append(F(lo if exact or not upper else hi,unit))
    C.need(ends[0]**2<=a[0] and ends[1]**2>=a[1],'Independent endpoint square relations')
    return I.iv(*ends)


def directional(graph, law_tangents):
    C.need(type(graph) is dict and graph.get('schema')==C.PROFILE+'.own-dag'
           and 1<=len(graph['nodes'])<=C.MAX_NODES and len(graph['laws'])<=C.MAX_LAWS,
           'Bounded separately source-validated graph')
    C.need(set(law_tangents)==set(graph['laws']), 'Complete law directions including explicit zero mu')
    values={};slopes={};trace=[]
    for n in graph['nodes']:
        key=n['id'];C.need(key not in values,'Unique ordered directional node')
        if n['kind']=='leaf':v=I.iv(n['offset']);dv=I.iv(F(0));record=None
        elif n['kind']=='add_cost':
            v=I.add(values[n['children'][0]],I.iv(n['offset']));dv=slopes[n['children'][0]];record=None
        else:
            C.need(n['kind']=='risk','Independent registered operator')
            law=graph['laws'][n['law']];p=law['p'];dp=law_tangents[n['law']]
            C.need(len(dp)==len(p) and all(type(x) is F for x in dp) and sum(dp,F(0))==0,
                   'Normalized-law tangent, not free probability coordinates')
            if n['role']=='initial':C.need(all(x==0 for x in dp),'External task mu is fixed')
            x=[values[c] for c in n['children']];dx=[slopes[c] for c in n['children']]
            m=I.total(I.scale(a,w) for a,w in zip(x,p))
            e2=I.total(I.scale(I.square(a),w) for a,w in zip(x,p))
            var=I.meet(I.sub(e2,I.square(m)),I.iv(F(0),(C.K[1]-C.K[0])**2/4))
            sigma=root(I.add(I.iv(F(1)),I.scale(var,1/law['h'])))
            dm=I.total(I.add(I.scale(a,dw),I.scale(da,w)) for a,da,w,dw in zip(x,dx,p,dp))
            de2=I.total(I.add(I.scale(I.square(a),dw),I.scale(I.mul(a,da),2*w))
                       for a,da,w,dw in zip(x,dx,p,dp))
            dvar=I.sub(de2,I.scale(I.mul(m,dm),F(2)))
            dg=I.sub(dm,I.scale(I.div(dvar,sigma),law['beta']/2))
            g=I.sub(m,I.scale(I.sub(sigma,I.iv(F(1))),law['h']*law['beta']))
            g=I.meet(g,I.iv(min(a[0] for a in x),max(a[1] for a in x)))
            v=I.add(I.scale(I.sub(g,I.iv(n['inside_fee'])),n['gamma']),I.iv(n['offset']))
            dv=I.scale(dg,n['gamma'])
            record={'mean':m,'second':e2,'variance':var,'sigma':sigma,'dm':dm,'dsecond':de2,'dvariance':dvar}
        C.need(C.K[0]<=v[0]<=v[1]<=C.K[1],'Independent full interval domain')
        values[key],slopes[key]=v,dv
        trace.append({'id':key,'value':v,'direction':dv,'raw_moments':record})
    return {'schema':C.PROFILE+'.raw-moment-jvp','value':values[graph['root']],
            'direction':slopes[graph['root']],'trace':tuple(trace),'uses_q_or_g':False,
            'whole_model_JVP_qualified':False,'actual':None}


def necessary_reverse_overlap(reverse, law_tangents, independent):
    terms=[]
    C.need(set(reverse['probability_bar'])==set(law_tangents),'Same complete direction')
    for key,bar in reverse['probability_bar'].items():
        C.need(len(bar)==len(law_tangents[key]),'Whole law seed width')
        terms.extend(I.scale(a,d) for a,d in zip(bar,law_tangents[key]))
    dot=I.total(terms); jvp=independent['direction']
    return {'reverse_dot':dot,'jvp':jvp,'necessary_overlap':max(dot[0],jvp[0])<=min(dot[1],jvp[1]),
            'sufficient_gradient_proof':False,'primitive_FD_or_runtime_qualified':False}
