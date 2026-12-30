"""All saved branches -> root-alpha law tangents, fixed encoder/W/body/heads.

This does not need old ActiveStep tapes, because the current physical endpoint
is an exact carry around the hard actuator. It is NOT a W or hard-codec JVP.
No probabilistic path is sampled. Both rows and all416 physical edges are used.
"""
from fractions import Fraction as F
import dg_contract as C
import dg_physics_jvp as P
import dg_root_input as RI


def route(rows,dalpha,*,retain,mathematical_forward_parent_manifest_sha256):
    import numpy as np
    import qvi_batch as q
    import gc_contract as G
    from natural400_common import owned
    C.need(mathematical_forward_parent_manifest_sha256==C.ROOT_FORWARD_MF,
           'Exact mathematical forward parent; fresh runtime/source identity is separately qualified')
    C.need(type(dalpha) is tuple and len(dalpha)==4 and all(type(a) is F for a in dalpha)
           and sum(dalpha,F(0))==0,'Exact shared root simplex direction')
    C.need(len(rows)==2 and tuple(row.index for row in rows)==(0,1)
           and rows[0].W_sha256==rows[1].W_sha256,'Same fixed W and two current rows')
    C.need(all(row.root_exposure==RI.record(row.root_exposure['input']) for row in rows)
           and rows[0].root_exposure==rows[1].root_exposure,'Complete original same shared dyadic ROOT input')
    output=[]
    for row in rows:
        C.need(row.index in (0,1) and row.endpoint=='current' and len(row.nodes)<=211
               and tuple(row.nodes['root']['children']['flows'])==('ROOT',),
               'Only the explicit root-exposure successor, never legacy U relabelled')
        states={};marginals={};node_refs={};edge_refs=[];steps=0
        def zero():return {k:np.zeros(s,dtype='<f8') for k,s in zip(C.STATE_NAMES,C.STATE_SHAPES)}
        states['root']=zero()
        for key,node in row.nodes.items():
            row.gate();state=states[key]
            if key in row.signals:
                signal=row.signals[key]['value'];feature=np.zeros((1,15),dtype='<f8')
                # The legacy/learned readout's first8 features are this exact affine map.
                feature[:,:8]=2*state['boundary']/q.SPAN
                du=[];returns=[]
                for sig in signal['signals']:
                    sig.owner.check()
                    raw_direction=feature@sig.owner.weight[:,sig.action-1]
                    e=np.exp(-np.abs(sig.raw))
                    value=(14/16)*e/(1+e)**2*raw_direction
                    C.need(value.shape==(1,) and np.all(np.isfinite(value)),'Finite actual feature-to-law JVP')
                    du.append(F.from_float(float(value[0])))
                    returns.append({'actual_action':sig.action,'actual_raw':sig.raw,
                                    'feature_direction':owned(feature),'raw_direction':owned(raw_direction),
                                    'probability_direction':owned(value)})
                marginals[key]=tuple(du)
                node_refs[key]=G.keep(retain,'dg.root_alpha.actual_kernel_jvp',{'row':row.index,'key':key,
                    'node_identity':node['identity'],'signal_receipt':row.signals[key]['receipt'],
                    'law_order_to_project':C.LAW_TO_PROJECT,'kernel_directions':tuple(returns),
                    'encoder_and_reference_clocks_fixed':True,'kernel_parameter_direction':None})
            for slot,children in node['children']['flows'].items():
                for child in children:
                    edge=row.edges[child];physics=edge['physics'];alpha=physics['portfolio']
                    C.need(edge['parent_key']==key and edge['share_id']==slot
                           and physics['parent_identity']==node['identity'], 'Actual edge/current physics binding')
                    C.need(alpha==(row.root_exposure['portfolio'] if key=='root' else C.CONTINUATION_SHARES[slot])
                           and physics['root_exposure_source_sha256']==(row.root_exposure['source_sha256'] if key=='root' else None),
                           'Actual exposure source at root; unchanged downstream shares')
                    da=dalpha if key=='root' else (F(0),)*4
                    C.need(key!='root' or slot=='ROOT','Root actual exposure, not another action')
                    held=np.empty((1,5),dtype='<f8')
                    # One RN64 conversion of the exact lifted-word directional sum;
                    # its error is not silently set to zero.
                    conversions=[]
                    import jw_exact as X
                    for j in range(5):
                        exact=sum((da[m]*F.from_float(float(physics['drives'][m]['driven'][0,j])) for m in range(4)),F(0))
                        held[0,j],conversion=X.rne64(exact);conversions.append(conversion)
                    result=P.trace_direction(physics['trace'],state,owned(np.broadcast_to(held,(16,1,5))))
                    for name in C.STATE_NAMES:
                        G.same(getattr(row.nodes[child]['physical'],name),getattr(physics['state'],name),
                               'Actual active step carries complete current physical state')
                    states[child]=result['state_direction'];steps+=16
                    edge_refs.append(G.keep(retain,'dg.root_alpha.actual_trace_jvp',{'row':row.index,'parent_key':key,
                        'child_key':child,'physical_identity':physics['identity'],'portfolio':alpha,
                        'root_direction':da,'held_direction':owned(held),'held_conversions':tuple(conversions),
                        'trace_tangent':result,'conditional_raw_output_direction_zero':True}))
            reset=node['children']['reset']
            if reset is not None:
                states[reset]=zero()
                # The root alpha does not change the encoder-created reset origin.
                G.keep(retain,'dg.root_alpha.reset_origin_tangent',{'row':row.index,'parent_key':key,
                    'child_key':reset,'origin_root_identity':row.root.identity,'state_direction':states[reset],
                    'full_W_reset_direction_is_not_claimed_zero':True})
        C.need(set(states)==set(row.nodes) and len(marginals)<=5 and len(edge_refs)<=208,
               'Complete graph direction, including unselected alternatives')
        output.append({'row':row.index,'W_sha256':row.W_sha256,'root_identity':row.root.identity,
            'marginal_tangents':marginals,'node_receipts':node_refs,'edge_receipts':tuple(edge_refs),
            'physical_tangent_ticks':steps,'hard_quality_directions':None})
    return {'schema':C.PROFILE+'.root-alpha-physical-jvp','rows':tuple(output),'shared_root_direction':dalpha,
            'all_graph_physical_tangent_ticks':sum(x['physical_tangent_ticks'] for x in output),
            'full_W_JVP':None,'primitive_error_qualification':None,'actual':None}


def algebra_direction(result,bridge,label):
    C.need(result['schema']==C.PROFILE+'.root-alpha-physical-jvp'
           and type(label) is str and 1<=len(label)<=64,'Exact root JVP result label')
    directions={}
    for name,info in bridge['flow_map'].items():
        row=result['rows'][info['row']]
        C.need(row['row']==info['row'] and row['W_sha256']==bridge['graph']['origin']['W_sha256'],
               'Same actual row and W before scalar aggregation')
        direction=row['marginal_tangents'][info['key']]
        C.need(info['law_id'] not in directions or directions[info['law_id']]==direction,
               'One consistent direction for every shared probability owner')
        directions[info['law_id']]=direction
    return {'label':label,'marginal_tangents':directions}
