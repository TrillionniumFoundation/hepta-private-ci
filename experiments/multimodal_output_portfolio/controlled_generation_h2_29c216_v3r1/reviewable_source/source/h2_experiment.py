"""Five fixed fresh N2 forwards and one complete adjoint; no targets/update."""
from pathlib import Path
import gc,json,os
import numpy as np
import modal_actuators,modal_proposals,mm4_inputs,mm4_restore,mm4_fees,saved_checkpoint
import qvi_batch as q
import ndu_weighted_driver as driver
from native_c0_client import NativeClient
from modal_recording import Recorder,cost
from natural400_common import owned
import hl_contract as OLD
import h2_io as io
import h2_contract as C
import h2_qualification_contract as Q
import h2_budget as budget
import h2_engine as engine
import h2_objective as objective
import h2_reverse as reverse
import h2_native as native
import h2_directions as directions
from h2_probe_terminal import Probe,IDENTITY as PROBE_ID,DEFINITION as PROBE_DEFINITION
from h2_calls import call,keep
from h2_retention import successful_counts

def arrays_file(writer,store,name,arrays):
    store.snapshot(name+'.npz.request',{'name':name,'arrays':arrays})
    path=writer.root/(name+'.npz')
    writer.reserve_file(2*1024**2)
    with path.open('xb') as f:
        np.savez(f,**arrays);f.flush();os.fsync(f.fileno())
    io.sync_directory(path.parent);pin=writer.adopt(path.name)
    store.snapshot(name+'.npz.original_return',pin)
    with np.load(path,allow_pickle=False,max_header_size=65536) as original:
        if set(original.files)!=set(arrays):raise ValueError('Whole NPZ members')
        descriptors={}
        for key,value in arrays.items():
            saved=original[key]
            if saved.shape!=value.shape or saved.dtype!=value.dtype or saved.tobytes()!=value.tobytes():
                raise ValueError('Whole NPZ actual word readback')
            descriptors[key]={'dtype':value.dtype.str,'shape':list(value.shape),**io.pin(value.tobytes())}
    result={'file':pin,'arrays':descriptors}
    store.snapshot(name+'.npz.complete_readback',result);return result

def _generate(base,owner,control,public,kernel,case,store):
    rows=[];ledgers=[]
    for i,(embedding,packet) in enumerate(zip(public['embeddings'],public['packets'])):
        phase=case+'_row%d'%i;store.set_phase(phase);emit=(case=='center')
        recorder=Recorder(budget.offline_limits(4,emit=emit),store.retain,max_calls=4096)
        store.snapshot('H2.generate_row.request',{'case':case,'row':i,'base_identity':base.identity,
            'owner_identity':owner.identity,'critic_identity':control.identity,'kernel':kernel.source_id,
            'embedding':embedding,'packet':packet,'emit_all':emit,'expected_work':recorder.limits})
        # The core's root/node/decision/emission graphs are the complete return
        # layout. A second unbounded whole-tree encoding is explicitly forbidden.
        value=engine.generate_row(base,owner,control,embedding,packet,kernel,recorder=recorder,emit_all=emit)
        ledger=recorder.record();store.snapshot('H2.generate_row.return_layout',{'index':value['index'],'ledger':ledger})
        if len(ledger['rows'])!=(2611 if emit else 1662) or ledger['failed']:
            raise ValueError('Fixed complete per-row primitive calls')
        rows.append(value);ledgers.append(ledger)
    return tuple(rows),tuple(ledgers)

def run(root,source_sha,store,writer,environment,client_slot):
    root=Path(root);old=root/'dependencies/paired';base_root=old/'dependencies/base'
    if np.__version__!=environment['lock']['numpy_version']:raise ValueError('Exact original NumPy')
    raw=io.read_file(old/'metadata/PUBLIC_INPUT_BINDING.original.json',Q.META_CAP)
    if io.sha(raw)!=OLD.PUBLIC_SOURCE:raise ValueError('Original two exposed public contexts')
    admitted=call(store.snapshot,'H2.public_admission',mm4_inputs.admit_public_binding,json.loads(raw),str(base_root))
    store.set_phase('inputs');recorder=Recorder(cost(decode=8),store.retain,max_calls=128)
    public=mm4_inputs.load_public(admitted,recorder);base,kernel=mm4_restore.load(admitted,recorder=recorder)
    input_ledger=recorder.record();store.snapshot('H2.complete_public_and_base',{'public':public,'base':base,'kernel':kernel,
        'ledger':input_ledger},compare=True)
    if len(recorder.rows)!=65 or recorder.failed:raise ValueError('Complete original 65-call public input admission')
    store.set_phase('checkpoint');cp=Recorder(cost(),store.retain,max_calls=64)
    metadata=io.read_json(old/'metadata/JOINT_CHECKPOINT_METADATA.json',Q.META_CAP)
    owner,control=saved_checkpoint.load(base,kernel,metadata,recorder=cp)
    frozen=saved_checkpoint.frozen_words(base,kernel)
    before=arrays_file(writer,store,'NEW11_CENTER',modal_proposals.arrays(owner,control))
    ds=call(store.snapshot,'H2.fixed_directions',directions.build,owner,control)
    ds_files={group:arrays_file(writer,store,'DIRECTION_'+group,ds[group]['directions']) for group in ds}
    original_price_source=io.sha(io.read_file(base_root/'bindings/ORIGINAL_T_FEE_CONTRACT.txt',Q.META_CAP))
    price=call(store.snapshot,'H2.original_price',mm4_fees.policy,original_price_source)
    original_fees=tuple(call(store.snapshot,'H2.original_fee%d'%i,mm4_fees.per_row,p,price) for i,p in enumerate(public['packets']))
    fees=tuple(call(store.snapshot,'H2.new_explicit_fee_placement%d'%i,C.fees_from_original,f) for i,f in enumerate(original_fees))
    probe=Probe(public['packets']);store.snapshot('H2.fixed_probe_definition',{'identity':PROBE_ID,'definition':PROBE_DEFINITION,
        'positions':probe.positions,'model_training_or_quality_claimed':False})
    binding=io.read_json(base_root/'bindings/NATIVE_ORIGIN.json',Q.META_CAP)['binding']
    io.read_file(binding['binary_path'],16*1024**2,{'bytes':593656,'sha256':binding['binary_sha256']})
    client=NativeClient(binding,retain=store.native,before_compute=store.compute_gate);client_slot.append(client)
    adapter=native.H2NativeAdapter(q,driver,client)
    outputs={};rows,ledgers=_generate(base,owner,control,public,kernel,'center',store)
    store.set_phase('center_objective')
    live=objective.forward(base,owner,control,rows,fees,adapter,probe,definition_identity=PROBE_ID,retain=store.snapshot)
    outputs['center']={'value':live.summary['value'],'rows':tuple(row['index'] for row in rows),'scalar':live.summary}
    pull=reverse.pullback(live,retain=store.snapshot)
    gradient=arrays_file(writer,store,'GRADIENT_NEW11',directions.map_gradients(pull['parameters']))
    dots={group:call(store.snapshot,'H2.dot_'+group,directions.dot,pull['parameters'],ds[group]) for group in ds}
    # Same retained center outputs, no extra generator or codec call. Static
    # bypass uses original static15 cash per row, then the same normalized CE.
    static_values=owned(np.asarray([[float(live.terminals[i][()]['value']-original_fees[i]['static_total'][15])
        for i in (0,1)]],dtype='<f8'))
    static=objective.normalized_ce(owned(np.zeros((1,2),dtype='<f8')),static_values,
        retain=store.snapshot,label='static.context_CE')
    store.snapshot('H2.center_only_static_diagnostic',static)
    # Keep only complete scalar/index references in the small final result;
    # all actual large nodes and adjoint arrays already have typed captures.
    summaries={'center':{'value':outputs['center']['value'],'row_identities':tuple(x['identity'] for x in rows)}}
    del outputs,live,rows,ledgers,pull
    gc.collect()
    for case,group,sign in (('generator_plus','generator',1),('generator_minus','generator',-1),
                            ('control_plus','control',1),('control_minus','control',-1)):
        store.set_phase(case+'_proposal')
        proposal=directions.perturb(base,owner,control,ds[group],sign,source_sha,retain=store.snapshot,label=case)
        fresh_owner,fresh_control=proposal['actuator'],proposal['critic']
        rows,ledgers=_generate(base,fresh_owner,fresh_control,public,kernel,case,store)
        store.set_phase(case+'_objective')
        endpoint=objective.forward(base,fresh_owner,fresh_control,rows,fees,adapter,probe,
            definition_identity=PROBE_ID,retain=store.snapshot)
        summaries[case]={'value':endpoint.summary['value'],'row_identities':tuple(x['identity'] for x in rows),
            'actuator':fresh_owner.identity,'critic':fresh_control.identity,'clipped_words':0}
        store.snapshot('H2.complete_case_summary',{'case':case,**summaries[case]})
        saved_checkpoint.require_frozen(base,kernel,frozen)
        del endpoint,rows,ledgers,proposal,fresh_owner,fresh_control
        gc.collect()
    store.set_phase('native_close');client.close()
    fd={group:call(store.snapshot,'H2.fixed_FD_'+group,directions.difference,
        summaries[group+'_plus']['value'],summaries[group+'_minus']['value'],dots[group]['value']) for group in ds}
    counts=store.counts();checks=successful_counts(counts)
    checks.update({'FD_'+group:fd[group]['passed'] for group in fd})
    result={'schema':'ndu.H2.fixed-vector-qualification.result.v3','profile':Q.PROFILE,
        'source_manifest_sha256':source_sha,'passed':all(checks.values()),'checks':checks,
        'cases':summaries,'finite_differences':fd,'analytic_directional_returns':dots,
        'center_new11':before,'directions':ds_files,'gradient':gradient,
        'original_fees':original_fees,'new_explicit_fees':fees,
        'center_only_static_reference':static['value'],'probe_definition':PROBE_DEFINITION,
        'probe_definition_identity':PROBE_ID,'counts_before_final_capture':counts,
        'counts_scope':'after native close, before final capture/check; final INDEX recounts all captures',
        'original23_and_kernel_unchanged':True,'new_target_reads':0,'new_encoder_calls':0,
        'new_parameter_training_steps':0,'hard_quality_comparisons':0,
        'support_semantics':'empirical two fixed directions on a new normalized H2 real expression',
        'full_IEEE_or_global_gradient_qualification':False,'holdout_or_generalization_claim':False}
    store.snapshot('H2.COMPLETE_RESULT',result,compare=True)
    from hl_io import public as project
    writer.json('RESULT.json',project(result))
    if not result['passed']:raise ValueError('Fixed H2 qualification failed; full original result retained')
    return result
