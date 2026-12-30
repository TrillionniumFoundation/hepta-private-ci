"""Fresh issued DS-compatible tapes -> conditional full-state/embedding VJP.

This adapter does not create a tape, rerun a forward, read a target, or turn an
old keep_live=False result into a differentiable object. All primitive error
bounds remain unqualified. The caller must separately qualify the exact source,
same-point primal, target-free frozen policy, and issued context ownership.
"""
from fractions import Fraction as F
import dg_contract as C
import dg_law as L
import dg_wire as W


def physics_vjp(row, edge, state_bar):
    import numpy as np
    import qvi_batch as q
    import natural400_adaptive_actor_core as core
    from natural400_common import owned, stable_tanh_derivative
    import gc_contract as G
    import jw_exact as X
    import jw_calls
    p = edge['physics']
    alpha = p['portfolio']
    C.need(type(alpha) is tuple and len(alpha)==4 and all(type(a) is F and a>=0 for a in alpha)
           and sum(alpha,F(0))==1 and tuple(p['law_order_project_indices'])==C.LAW_TO_PROJECT,
           'Actual exact exposure and T,A,I,V-to-project permutation')
    if edge['parent_key']=='root':
        C.need(edge['share_id']=='ROOT' and alpha==row.root_exposure['portfolio']
               and p['root_exposure_source_sha256']==row.root_exposure['source_sha256'],
               'Actual shared root parameter source in the complete physical seal')
    else:
        C.need(edge['share_id'] in C.CONTINUATION_SHARES and alpha==C.CONTINUATION_SHARES[edge['share_id']]
               and p['root_exposure_source_sha256'] is None,'Unchanged post-root exposure')
    C.need(p['parent_identity']==row.nodes[edge['parent_key']]['identity']
           and p['atom']==edge['atom'] and p['share_id']==edge['share_id'],
           'Actual edge/physical parent, atom and exposure identity')
    terminal = q.State(*(state_bar[k] for k in C.STATE_NAMES))
    (body,inputs,previous),origin = jw_calls.call(row.retain,'dg.actual_trace_vjp',q.pullback,p['trace'],
        np.zeros((17,1,8),dtype='<f8'),terminal=terminal)
    C.need(inputs.shape==(16,1,5) and np.all(np.isfinite(inputs)), 'All sixteen original input cotangents')
    held = np.zeros((1,5),dtype='<f8')
    for tick in range(16):
        held += inputs[tick]
    C.need(np.all(np.isfinite(held)), 'Finite ordered held-input accumulation')
    encoded = np.zeros_like(row.root.encoded)
    drive = np.zeros_like(row.owner.drive_raw)
    drive_seeds,alpha_bar,conversions = [],[],[]
    for column,(mode,d) in enumerate(zip(C.LAW_TO_PROJECT,p['drives'])):
        C.need(d['driven'].shape==(1,5) and d['driven'].dtype==np.dtype('<f8')
               and np.all(np.isfinite(d['driven'])), 'Actual complete original drive words')
        seed = np.empty((1,5),dtype='<f8'); converted=[]
        for j in range(5):
            seed[0,j],record = X.rne64(alpha[column]*F.from_float(float(held[0,j])))
            converted.append(record)
        drive_seeds.append(owned(seed));conversions.append(tuple(converted))
        encoded += seed
        drive[mode] = seed[0]*core.OFFSET*stable_tanh_derivative(d['raw'])
        alpha_bar.append(sum((F.from_float(float(held[0,j]))*F.from_float(float(d['driven'][0,j]))
                              for j in range(5)),F(0)))
    C.need(np.all(np.isfinite(encoded)) and np.all(np.isfinite(drive)), 'Finite real-extension seed transfer')
    value = {'parent_key':edge['parent_key'],'child_key':edge['child_key'],'physical_identity':p['identity'],
        'parent_identity':p['parent_identity'],'source_trace_identity':core.trace_id(p['trace']),
        'actual_trace_call':origin,'body_fixed_diagnostic':body,
        'held_input_sum_order':'positive-zero-then-ticks-0-through-15','held_input_bar':owned(held),
        'portfolio':alpha,'law_to_project':C.LAW_TO_PROJECT,'drive_seeds':tuple(drive_seeds),
        'drive_seed_conversions':tuple(conversions),'alpha_bar_exact_from_returned_words':tuple(alpha_bar),
        'encoded':owned(encoded),'frozen_drive_parameter_diagnostic':owned(drive),
        'parent_state':{k:owned(a) for k,a in zip(C.STATE_NAMES,previous.arrays())},
        'derivative_of_RNE_claimed':False,'primitive_error_qualification':None}
    return value,G.keep(row.retain,'dg.complete_current_physics_vjp',value)


def reverse_row(row, bridge, primal, reverse, choices, *, set_phase):
    import numpy as np
    import qvi_batch as q
    import natural400_common as common
    import learned_mass_readout as readout
    import initial_walsh_field as initial
    import natural400_input as input_layer
    import gc_contract as G
    import jw_exact as X
    import jw_calls
    graph = bridge['graph']
    C.need(row.keep_live is True and not row.reverse_started and not row.closed,
           'Fresh genuinely issued live contexts; historical false tapes are rejected')
    C.need(row.endpoint=='current' and row.index in (0,1)
           and graph['origin']['W_sha256']==row.W_sha256
           and primal['graph_pin']==reverse['graph_pin']==W.fingerprint(graph)
           and reverse['primal_pin']==W.fingerprint(primal), 'Exact same current graph/primal/reverse')
    C.need(graph['origin']['forward_source_manifest_sha256']==C.ROOT_FORWARD_MF,
           'Fresh derivative successor must name the exact ROOT-forward parent')
    row.reverse_started=True
    set_phase('dg_current_r%d_reverse'%row.index,row.packet.identity)
    def zero():
        return {k:np.zeros(s,dtype='<f8') for k,s in zip(C.STATE_NAMES,C.STATE_SHAPES)}
    def add(dst,src):
        C.need(set(src)==set(C.STATE_NAMES),'Full400 state names')
        for k,shape in zip(C.STATE_NAMES,C.STATE_SHAPES):
            C.need(src[k].shape==shape and np.all(np.isfinite(src[k])), 'Finite full400 incoming cotangent')
            dst[k]+=src[k]
            C.need(np.all(np.isfinite(dst[k])), 'Finite state cotangent accumulation')
    origin_bar=zero();encoded_bar=np.zeros_like(row.root.encoded)
    visited=set();consumed_edges=[];consumed_laws=[];flow_count=0
    node_refs={};alpha_by_parent={}
    def visit(key):
        nonlocal flow_count
        row.gate()
        C.need(key not in visited,'Issued physical tree context cannot be consumed through two aliases')
        visited.add(key)
        node=row.nodes[key];name='r%d:'%row.index+key;sm=bridge['source_map'][name]
        C.need(sm['node_identity']==node['identity'] and sm['original_node_receipt']==row.refs[key]
               and sm['choice']==choices[(row.index,key)], 'Same fixed selected action and saved node')
        state=zero();action=choices[(row.index,key)]
        record={'key':key,'node_identity':node['identity'],'action':action,
                'global_value_bar':reverse['node_bar'][name],'hard_quality_derivative':None,
                'raw_output_cotangents_zero_by_conditional_definition':True}
        if action=='stop':
            record['child_returns']=()
        elif action=='reset':
            child=node['children']['reset'];C.need(child is not None,'Actual reset successor')
            add(origin_bar,visit(child))
            record.update(child_returns=(node_refs[child],),physical_seed_destination=row.root.identity,
                          raw_output_seed_destination=node['parent']['identity'])
        else:
            info=bridge['flow_map'][name];signal=row.signals[key]
            C.need(action=='flow:'+info['slot'] and info['signal_identity']==signal['value']['identity']
                   and not signal['consumed'] and info['law_id'] not in consumed_laws,
                   'One selected actual flow, fresh actual signal and law')
            signal['consumed']=True;consumed_laws.append(info['law_id']);flow_count+=1
            C.need(flow_count<=C.MAX_SELECTED_FLOWS_PER_ROW,'Finite selected sparse flow count')
            child_refs=[];alpha_sum=[F(0)]*4
            for atom,child in enumerate(info['children']):
                downstream=visit(child);edge=row.edges[child]
                C.need(edge['parent_key']==key and edge['atom']==atom and edge['share_id']==info['slot']
                       and not edge['consumed'] and edge['primitive'].context is not None,
                       'The actual issued live ActiveStep, once, at the same atom')
                edge['consumed']=True
                zraw=tuple(np.zeros(a.shape,dtype='<f8') for a in node['parent']['raws'])
                zout=tuple(np.zeros(a.shape,dtype='<f8') for a in node['parent']['outputs'])
                pulled,active_origin=jw_calls.call(row.retain,'dg.actual_active_vjp',edge['primitive'].vjp,
                    edge['flow'],zout,zraw,downstream)
                C.need(all(np.all(a==0) for a in (*pulled['parent_raw'],*pulled['parent_output']))
                       and np.all(pulled['feature_bar']==0),'No invented conditional hard/codec cotangent')
                physical,pr=physics_vjp(row,edge,pulled['parent_physical'])
                add(state,physical['parent_state']);encoded_bar[:]+=physical['encoded']
                for j,a in enumerate(physical['alpha_bar_exact_from_returned_words']):alpha_sum[j]+=a
                consumed_edges.append(child)
                C.need(len(consumed_edges)<=C.MAX_SELECTED_EDGES_PER_ROW,'At most48 actual selected branches')
                child_refs.append({'child_key':child,'child_reverse_receipt':node_refs[child],
                    'active_vjp_receipt':edge['primitive'].last_reverse_receipt,
                    'actual_active_call':active_origin,'physical_vjp_receipt':pr})
            alpha_by_parent[key]=tuple(alpha_sum)
            sv=signal['value'];bars=L.vjp(info['law'],reverse['probability_bar'][info['law_id']])
            feature=np.zeros((1,16),dtype='<f8');kernel_refs=[]
            for column,bar in enumerate(bars['marginal_law_order']):
                seed,conversion=X.seed_from_interval(X.interval(bar[0],bar[1],grid=False))
                cr=G.keep(row.retain,'dg.actual_law_seed',{'key':key,'column':column,'interval':bar,
                    'conversion':conversion,'signal_receipt':signal['receipt'],
                    'global_probability_bar_already_includes_initial_q_and_flow_gamma':True})
                sig=sv['signals'][column]
                pb,kr=jw_calls.call(row.retain,'dg.actual_kernel_vjp',sig.owner.pullback,sig,
                                   common.owned(np.asarray([seed],dtype='<f8')))
                C.need(pb.shape==(1,15) and np.all(np.isfinite(pb)), 'Actual original kernel feature ABI')
                feature[:,:8]+=pb[:,:8];encoded_bar[:]+=pb[:,8:13]
                kernel_refs.append(G.keep(row.retain,'dg.complete_law_path_vjp',{'key':key,'column':column,
                    'signal_receipt':signal['receipt'],'seed_conversion_receipt':cr,
                    'actual_kernel_call':kr,'feature_bar':pb,
                    'reference_clock_bar_diagnostic':common.owned(pb[:,13:]),
                    'reference_clock_fixed':True,'kernel_parameter_VJP':None}))
            rp,rr=jw_calls.call(row.retain,'dg.current_kernel_readout_vjp',readout.pullback,
                               node['parent']['composed'].readout_tape,common.owned(feature))
            add(state,rp['state'])
            record.update(child_returns=tuple(child_refs),kernel_returns=tuple(kernel_refs),
                          current_cache_identity=node['parent']['composed'].identity,
                          actual_readout_call=rr,alpha_bar=tuple(alpha_sum))
        record['full_state_bar']={k:common.owned(a) for k,a in state.items()}
        node_refs[key]=G.keep(row.retain,'dg.complete_node_conditional_vjp',record)
        return state
    add(origin_bar,visit('root'))
    ip,ir=jw_calls.call(row.retain,'dg.once_origin_initial_vjp',initial.pullback,row.root.initial_tape,
                       q.State(*(origin_bar[k] for k in C.STATE_NAMES)))
    inp,xr=jw_calls.call(row.retain,'dg.once_origin_input_vjp',input_layer.pullback,row.root.input_tape,
                        common.owned(encoded_bar+ip['encoded']))
    embedding=common.owned(inp['embedding']+ip['embedding'])
    C.need(embedding.shape==(1,4,768) and np.all(np.isfinite(embedding)), 'Complete finite input embedding bar')
    value={'schema':C.PROFILE+'.full-embedding','endpoint':'current','row':row.index,
        'W_sha256':row.W_sha256,'root_identity':row.root.identity,'embedding':embedding,
        'origin_full_state_bar':{k:common.owned(a) for k,a in origin_bar.items()},
        'encoded_bar_before_initial':common.owned(encoded_bar),
        'missing_ambient':common.owned(inp['missing']+ip['missing']),
        'selected_node_keys':tuple(sorted(visited)),'consumed_active_keys':tuple(consumed_edges),
        'consumed_law_ids':tuple(consumed_laws),'alpha_bar_by_parent':alpha_by_parent,
        'root_node_reverse_receipt':node_refs['root'],'actual_initial_call':ir,'actual_input_call':xr,
        'initial_vjp_calls':1,'input_vjp_calls':1,'fixed_external_mu':C.MU,'initial_nu_direct_seed':0,
        'hard_codec_differentiated':False,'frozen_discrete_policy_differentiated':False,
        'conditional_not_full_hard_quality_gradient':True,'foundation_tower_VJP_calls':0,
        'primitive_error_qualification':None}
    return {'value':value,'receipt':G.keep(row.retain,'dg.complete_row_conditional_adjoint',value)}


def consume(rows,bridge,primal,reverse,choices,*,retain,set_phase):
    import gc_contract as G
    C.need(len(rows)==2 and tuple(row.index for row in rows)==(0,1)
           and rows[0].W_sha256==rows[1].W_sha256, 'Two actual rows of one W')
    result=[];primary=None
    try:
        for row in rows:result.append(reverse_row(row,bridge,primal,reverse,choices,set_phase=set_phase))
        root_bars=tuple(r['value']['alpha_bar_by_parent'].get('root',(F(0),)*4) for r in result)
        shared=tuple(sum((r[j] for r in root_bars),F(0)) for j in range(4))
        complete={'schema':C.PROFILE+'.embedding-seed','column':'conditional_fixed_mu_U',
            'graph_pin':W.fingerprint(bridge['graph']),'primal_pin':W.fingerprint(primal),
            'reverse_pin':W.fingerprint(reverse),'W_sha256':rows[0].W_sha256,
            'embedding':tuple(r['value']['embedding'] for r in result),
            'row_returns':tuple(r['receipt'] for r in result),'fixed_external_mu':C.MU,
            'learned_request_reweighting':False,'hard_codec_differentiated':False,
            'no_extra_average':True,'primitive_error_qualification':None}
        complete.update(shared_root_alpha_bar_exact_from_returned_words=shared,
            shared_root_three_free_bar=tuple(shared[j]-shared[3] for j in range(3)),
            row_root_alpha_bars=root_bars,full_machine_gradient_interval=None)
        return {'value':complete,'receipt':G.keep(retain,'dg.complete_embedding_seed',complete),'rows':tuple(result)}
    except BaseException as error:
        primary=error
        G.failure(retain,'dg.reverse_failed_prefix',error,{'completed_rows':tuple(r['receipt'] for r in result)})
        raise
    finally:
        failures=[]
        for row in rows:
            try:row.close()
            except BaseException as error:failures.append(repr(error))
        if failures:
            if primary is not None:primary.add_note('Owned row cleanup failures: '+repr(failures))
            else:raise ValueError('Owned row cleanup failures: '+repr(failures))
