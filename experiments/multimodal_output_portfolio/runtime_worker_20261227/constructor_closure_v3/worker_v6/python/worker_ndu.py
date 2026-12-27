"""One fresh N2 tree, native recursive NDU, and one complete 22-block VJP.

This new caller is source-only until separately published/admitted. Every
mathematical implementation it calls is the unchanged isolated-readout source.
Fixed saved G/M plus one original head extension are diagnostic inputs, not a
new hard-codec score or a claimed calibrated product tariff.
"""
import hashlib
from pathlib import Path
import struct
from artifact_wire import checked,put,canonical,descriptor,array_domain
from worker_sources import scientific_paths

EXTRA_OPERATIONS=('worker_owner','worker_kernel','visible_admit','input_missing',
 'worker_extension','worker_attach_leaf_bars','worker_flatten_gradient','worker_merge_check',
 # Original constructors now run inside the metered caller. The old nine-tree
 # qualifier restored these three owners before installing its Patch.
 'input_owner','head_owner','walsh_initial_owner')

def run(profile,request,inputs,output,gate):
    source=scientific_paths(profile)
    import numpy as np
    import natural400_runtime as runtime
    from artifact_wire import parse_json
    lock=parse_json(checked(source/'prior427/bindings/ENVIRONMENT_LOCK.json',profile['environment_lock'],1<<20))
    before=runtime.before(lock,np);put(output/'ENVIRONMENT_BEFORE.json',canonical(before))
    from n4_retention import Store
    from n4_return_pack import PURE_PROFILE
    from learned_meter import Meter,bind
    from nobj_support import Patch
    import qvi_batch as q
    import ndu_weighted_driver as driver
    import hcsn_weighted_adapter as old_adapter
    import natural400_media as media
    import natural400_input as inp
    import natural400_heads as heads
    import initial_walsh_field as initial
    import learned_mass_readout as readout
    import natural400_walsh_readout_core as core
    import natural400_walsh_readout_adjoint as adjoint
    import natural400_objective_walsh_readout_native as objective
    import walsh_readout_parameters as parameters
    import walsh_tree_parameters as base_parameters
    import ntrain_parameters as old_parameters
    from natural400_kernel import FrozenInnovationKernel
    from natural400_common import owned
    from native_walsh_readout_entry import NativeWalshReadoutScope
    from integration_math import make_extension,attach_leaf_bars
    from walsh_readout_math import once_chain_check
    from worker_readback import verify

    def array(t):
        # Original LE F64 words; no rescale, renormalization or quantization.
        raw=inputs['bodies'][t['artifact']['sha256']]
        return owned(np.frombuffer(raw,dtype='<f8').reshape(t['shape']))
    values={name:array(t) for name,t in request['parameters'].items()}
    embedding=array(request['embedding']);missing=array(request['missing'])
    fee=array(request['qualification_initial_fee'])
    gross={row['path']:owned(np.frombuffer(row['gross'],dtype='<f8')) for row in inputs['leaves']['rows']}
    moments={row['path']:owned(np.frombuffer(row['moments'],dtype='<f8')) for row in inputs['leaves']['rows']}
    parameters.admit(values)
    store=None;meter=None;finish_attempted=False;result=None;failure=None;errors=[];readback=None
    try:
        gate()
        store=Store(output/'records',pure_profile=PURE_PROFILE,
            seconds=min(float(profile['work_seconds']),request['resources']['wall_millis']/1000),
            raw_cap=min(3<<30,request['resources']['retained_bytes']//3))
        meter=Meter(store)
        meter.pure_operations=frozenset((*meter.pure_operations,*EXTRA_OPERATIONS,'memory_admit','decode'))
        meter.phase='worker';meter.case='single_retained_ndu_vjp'
        def before_compute():gate();store.gate()
        def factory(words,mode):
            parameters.admit(words)
            wi=inp.weights(*(words[n] for n in old_parameters.INPUT_NAMES))
            wh=heads.make_owner(tuple(words['head_w'+str(m)] for m in range(4)),tuple(words['head_b'+str(m)] for m in range(4)))
            first=initial.make_owner(*(words[n] for n in base_parameters.INITIAL_NAMES),mode=mode)
            wr=readout.make_owner(*(words[n] for n in parameters.READOUT_NAMES))
            return core.make_owner(wi,wh,first,wr,*(words[n] for n in old_parameters.CONTROL_NAMES))
        native_raw=checked(Path(profile['native_executable']['path']),profile['native_executable']['artifact'],16<<20)
        put(output/'native_numeric.original',native_raw);(output/'native_numeric.original').chmod(0o700)
        build=dict(profile['native_binding'],binary_path=str(output/'native_numeric.original'))
        if build['binary_sha256']!=descriptor(native_raw)['sha256']:raise ValueError('Native original and build binding')
        put(output/'BUILD_BINDING.json',canonical(build))
        with Patch(meter,old_adapter.HcsnWeightedAdapter(q,driver)) as patch:
            # Exactly 8 observed input decodes, before the profile seals every
            # output/target/codec route. The input masks come from actual raw.
            packets=tuple(meter.call('visible_admit',media.admit_packet,tuple(row)) for row in inputs['packets'])
            actual_missing=owned(np.stack([meter.call('input_missing',media.missing_fraction,p) for p in packets]))
            meter.keep('actual_input_mask_return_before_assert',actual_missing)
            if actual_missing.tobytes()!=missing.tobytes():raise ValueError('Requested missing words differ from actual observed raw')
            if [p.identity for p in packets]!=profile['input_bindings']['packet_identities']:raise ValueError('Original input packet identities')
            bind(patch)
            owner=meter.call('worker_owner',factory,values,request['initial_mode'])
            if owner.identity!=request['owner_identity']:raise ValueError('Actual original constructor owner identity')
            kernel=meter.call('worker_kernel',FrozenInnovationKernel,array(request['kernel_weight']),array(request['kernel_bias']))
            with NativeWalshReadoutScope(meter,patch,build,before_compute=before_compute) as native:
                tree=core.forward(owner,embedding,packets,kernel,
                    source_manifest_sha256=request['source_manifest'],qualification_initial_fee=fee)
                coefficients=meter.call('worker_extension',make_extension,tree)
                obj=objective.evaluate_independent_inputs(tree,gross,moments,native.adapter,
                    retain_c0=meter.c0_retainer(),native_profile=True)
                bars=native.recursive_cotangents(tree,obj)
                bars=meter.call('worker_attach_leaf_bars',attach_leaf_bars,bars,coefficients)
                gradient,upstream,reverse=adjoint.proposal_pullback(tree,bars['head_bars'],bars['actor_logit_bars'],
                    bars['signal_probability_bars'],bars['state_bars'])
                flat=meter.call('worker_flatten_gradient',parameters.flatten_gradient,gradient)
                merge=meter.call('worker_merge_check',once_chain_check,upstream,meter.first_bar,meter.bridge_bar)
                # All actual returns above were captured before these semantic
                # assertions. No second root/physical/native VJP is computed.
                if (len(tree.nodes)!=21 or reverse['complete_edge_reverse_sweeps']!=20
                    or reverse['initial_reverse_sweeps']!=1 or reverse['input_bridge_reverse_sweeps']!=1
                    or not merge['passed'] or sum(x.size for x in flat.values())!=829263):
                    raise ValueError('Complete 21-node chain and unique root/input return')
                arrays={};packed=bytearray()
                def add(name,a,*,domain='finite',policy=None):
                    if type(a) is not np.ndarray or a.dtype!=np.dtype('<f8'):raise ValueError('Actual complete F64 result array')
                    if domain=='log_policy' and (not name.endswith('/log_policy') or type(policy) is not np.ndarray
                        or policy.dtype!=np.dtype('<f8') or policy.shape!=a.shape):
                        raise ValueError('Only original log_policy with its actual same-shape policy')
                    raw=a.tobytes(order='C')
                    value_domain=array_domain(raw,list(a.shape),domain=domain,
                        policy_raw=None if policy is None else policy.tobytes(order='C'))
                    offset=len(packed);packed.extend(raw)
                    if len(packed)>64<<20:raise ValueError('Complete numeric array pack bound')
                    arrays[name]={'dtype':'<f8','shape':list(a.shape),'offset':offset,
                        'value_domain':value_domain,**descriptor(raw)}
                for name,a in flat.items():add('gradient/'+name,a)
                for name,a in upstream.items():add('upstream/'+name,a)
                add('input/encoded',tree.input_tape.output);add('fees/qualification_initial',fee)
                for j,path in enumerate(obj.paths):
                    node=tree.nodes[path];prefix='node_%02d/'%j
                    for name,a in zip(('boundary','active','age','escape'),node.state.arrays()):add(prefix+'state/'+name,a)
                    add(prefix+'readout',node.readout_tape.output)
                    for m,(raw,out,bar) in enumerate(zip(node.head_tape.raws,node.head_tape.outputs,bars['head_bars'][path])):
                        add(prefix+'head_%d_raw'%m,raw);add(prefix+'head_%d_output'%m,out);add(prefix+'head_%d_bar'%m,bar)
                    for name in ('actor_logits','policy','log_reach'):add(prefix+name,getattr(node,name))
                    add(prefix+'log_policy',node.log_policy,domain='log_policy',policy=node.policy)
                    for name in ('gross','moments','values','action_values','action_posteriors'):add(prefix+name,getattr(obj,name)[path])
                    for name,a in bars['state_bars'][path].items():add(prefix+'local_state_bar/'+name,a)
                    add(prefix+'actor_logit_bar',bars['actor_logit_bars'][path])
                for name in ('row_fixed_fees','context_values','context_posterior','external_path_posterior','physical_path_mass'):
                    add('objective/'+name,getattr(obj,name))
                packed_ref=put(output/'NUMERICAL_ARRAYS.f64le',bytes(packed))
                numerical={'schema':'ndu.bounded-worker.numeric-return.v1','request_sha256':request['request_sha256'],
                    'tree_identity':tree.identity,'owner_identity':owner.identity,'objective_identity':obj.identity,
                    'recursive_ndu':float(obj.recursive_ndu),'recursive_ndu_f64_le':struct.pack('<d',float(obj.recursive_ndu)).hex(),
                    'external_ce':float(obj.external_ce),'external_ce_f64_le':struct.pack('<d',float(obj.external_ce)).hex(),
                    'array_file':{'name':'NUMERICAL_ARRAYS.f64le',**packed_ref},'arrays':arrays,
                    'ordered_paths':obj.paths,'reverse':reverse,'direct_plus_encoded_check':merge,
                    'qualification_initial_fee_is_fixed_input':True,'calibrated_product_tariff':False,
                    'gradient_scope':'one-fresh-base STRENGTH=2^-6 retained-G head extension; recursive NDU only',
                    'cross_request_scope':'Each request has its own local anchor; repeated requests are not a common-objective FD oracle.',
                    'external_ce_gradient_returned':False,'new_hard_score_calls':0,'private_target_reads':0,
                    'new_encoder_calls':0,'new_fd_calls':0,'adoption_authority':'DENY_ALL'}
                put(output/'NUMERICAL_RESULT.json',canonical(numerical))
                result={'schema':'ndu.bounded-worker.retained-ndu-vjp.v1','numerical':numerical,
                    'captured_full_tree_and_objective':True,'fixed_moments_semantics':'retained conditional moments, independent inputs',
                    'model_calls':{'dynamic_tree':1,'static_tree':0,'whole_graph_vjp':1},'authority':'DENY_ALL'}
            # Native close/QUIT originals are part of the same journal.
        meter.keep('worker_complete_result',result)
        finish_attempted=True;meter.finish();close=store.close()
        put(output/'GROUP_CLOSE_RETURN.json',canonical(close));index=meter.final_index()
        put(output/'FINAL_CALL_INDEX.json',canonical(index))
        counts=meter.record()
        if (counts['actual_returned_calls']!=counts['recorded_return_calls']
            or counts['actual_returned_calls']!=counts['durable_return_calls']
            or counts['pending_return_ids'] or counts['actual_returned_without_complete_capture_ids']
            or counts['logging_errors'] or counts['open_call_ids']):raise ValueError('Durable complete calls')
        # The one-tree mathematical matrix is new; old 9-tree qualification
        # totals are not transplanted as its actual counters.
        calls=counts['calls']
        for name,wanted in (('tree_forward',1),('tree_pullback',1),('q_step',320),('q_pullback',20),
                            ('walsh_initial_pullback',1),('input_pullback',1),('memory_admit',8),('decode',8),
                            ('worker_owner',1),('input_owner',1),('head_owner',1),
                            ('walsh_initial_owner',1),('readout_owner',1),('learned_core_owner',1)):
            c=calls.get('worker:'+name,{})
            if c!={'requested':wanted,'attempted':wanted,'returned':wanted,'failed':0,'refused_before_call':0}:
                raise ValueError('Fixed actual essential call count: '+name)
        readback=verify(source,output,meter,result)
        put(output/'ACTUAL_COUNTS.json',canonical(counts))
        return {'result':result,'readback':readback,'counts':counts,'new_scientific_entry_executed':True}
    except BaseException as error:failure=error;raise
    finally:
        if meter is not None and not finish_attempted:
            try:finish_attempted=True;meter.finish()
            except BaseException as e:errors.append({'stage':'finish','type':type(e).__name__,'message':str(e)})
        if store is not None and not store.close_attempted:
            try:store.close()
            except BaseException as e:errors.append({'stage':'close','type':type(e).__name__,'message':str(e)})
        if store is not None:
            for name,value in (('RETENTION_TIMING.json',store.timing_report()),('CLOSE_PREFIX.json',store.close_report)):
                try:put(output/name,canonical(value))
                except BaseException as e:errors.append({'stage':name,'message':str(e)})
        if meter is not None:
            try:put(output/'ACTUAL_COUNTS_FINALLY.json',canonical(meter.record()))
            except BaseException as e:errors.append({'stage':'counts','message':str(e)})
        try:put(output/'ENVIRONMENT_AFTER.json',canonical(runtime.after(lock,before)))
        except BaseException as e:errors.append({'stage':'environment_after','message':str(e)})
        if errors:
            put(output/'FINALIZATION_FAILURE.json',canonical(errors))
            if failure is None:raise RuntimeError('Worker numerical finalization failed')
