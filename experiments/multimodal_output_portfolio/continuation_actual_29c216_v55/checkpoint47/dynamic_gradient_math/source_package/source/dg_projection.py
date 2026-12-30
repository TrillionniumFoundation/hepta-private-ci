"""New fixed-mu U plus unchanged ordinary J, one real eight-output W VJP.

Only the boundary schema is changed. No old J-only ticket is relabelled.
Primitive numerical errors and hard-codec derivatives remain unqualified.
"""
from hashlib import sha256
import gc_contract as G
import iw_projection as old
import dg_contract as C


def backward(live,ordinary,joint,joint_rows,captured_J,*,retain,check,torch,np,words):
    C.need(type(live) is old.Live and not live.consumed and len(live.calls)==16
           and len(ordinary['reverse']['columns'])==5 and set(captured_J)=={0,1}
           and joint['value']['column']=='conditional_fixed_mu_U'
           and joint['value']['fixed_external_mu']==C.MU
           and joint['value']['learned_request_reweighting'] is False,'Fresh mixed boundary, not a relabeled J bar')
    live.consumed=True
    seeds=[];seed_refs=[]
    try:
        J=ordinary['reverse']['columns'][0]
        C.need(J['value']['column']=='J','Unchanged original paid-J reverse')
        for row in (0,1):
            check();saved=captured_J[row];j=saved['value'];u=joint['rows'][row]['value']
            old_row=ordinary['rows'][row];new_row=joint_rows[row]
            C.need(saved['receipt']==J['value']['row_returns'][row]
                and j['row_identity']==old_row['identity']
                and j['embedding_input_identity']==old_row['root'].input_tape.identity
                and saved['receipt']['phase_id']=='center_reverse'
                and j['foundation_encoder_parameter_gradients'] is None
                and u['root_identity']==new_row.root.identity
                and u['W_sha256']==sha256(live.raw).hexdigest()
                and u['conditional_not_full_hard_quality_gradient'] is True
                and u['initial_nu_direct_seed']==0 and u['fixed_external_mu']==C.MU,
                'Same actual owner and two independently retained origin reverse paths')
            G.same(j['embedding'],J['value']['embedding'][row],'Original full same-point J seed')
            G.same(u['embedding'],joint['value']['embedding'][row],'Original full new conditional U seed')
            for origin in (old_row['root'],new_row.root):
                G.same(origin.input_tape.embedding,origin.initial_tape.embedding,'Both initial/input edges')
                C.need(origin.input_tape.embedding.tobytes().hex()==live.tickets[row]['value']['embedding_f64le_hex'],
                       'One actual shared projection feeds both complete graphs')
            a,b=j['embedding'],u['embedding']
            C.need(a.shape==b.shape==(1,4,768) and np.all(np.isfinite(a)) and np.all(np.isfinite(b)),
                   'Two finite full F64 cotangent blocks')
            # Ordered RN64 addition first, followed by exactly one RN32 per output.
            combined=np.empty_like(a)
            for mode in range(4):
                for k in range(768):combined[0,mode,k]=float(a[0,mode,k])+float(b[0,mode,k])
            C.need(np.all(np.isfinite(combined)),'No clipping of a nonfinite mixed seed')
            item={'schema':C.SEED_SCHEMA,'row':row,'ticket':live.tickets[row],
                'J_row_return':saved,'J_aggregate_receipt':J['receipt'],
                'U_row_return':joint['rows'][row],'U_aggregate_receipt':joint['receipt'],
                'J_F64':a,'U_F64':b,'mixed_F64':combined,
                'mixing_coefficients':(1,1),'sum_before_single_F32_rounding':True,
                'extra_average_applied':False,'hard_codec_derivative_claimed':False}
            seed_refs.append(G.keep(retain,'dg.mixed_projection.original_seeds',item))
            for mode in range(4):
                seed=torch.from_numpy(np.array(combined[:,mode,:],dtype='<f8',copy=True)).to(torch.float32)
                C.need(bool(torch.isfinite(seed).all()),'Finite explicit mixed F64-to-F32 conversion')
                seeds.append(seed)
        call={'id':17,'role':'shared_mixed_J_U_vjp','attempted':False,'returned':False}
        live.calls.append(call)
        call['request']=G.keep(retain,'dg.projection.shared_mixed_vjp.request',{'id':17,
            'schema':C.SEED_SCHEMA,'value':words.tensor_words({'context':live.context,
                'actual_seeds':tuple(seeds),'unit_outputs':live.units,
                'all_eight_outputs_share_one_current_W':True,'additional_division_by_two':False},torch,np),
            'original_seed_receipts':tuple(seed_refs)})
        try:
            check();call['attempted']=True
            with torch.enable_grad():
                returned=torch.autograd.grad(live.units,(live.parameter,),grad_outputs=tuple(seeds),
                    allow_unused=False,retain_graph=False,create_graph=False,materialize_grads=False)
            call['returned']=True
            packed=words.tensor_words(returned,torch,np)
            call['return']=G.keep(retain,'dg.projection.shared_mixed_vjp.return',{'id':17,'value':packed})
            C.need(words.tensor_byte_count(packed)<=1572864,'Complete one-matrix tensor return cap')
        except BaseException as error:
            G.failure(retain,'dg.projection.shared_mixed_vjp.failure',error,{'call':call})
            raise
        gradient=returned[0]
        C.need(len(returned)==1 and tuple(gradient.shape)==(768,512) and gradient.dtype==torch.float32
            and bool(torch.isfinite(gradient).all()) and live.parameter.grad is None
            and live.parameter.detach().contiguous().view(torch.uint8).numpy().tobytes()==live.raw,
            'One exact-owner finite eight-output W VJP, no parameter mutation')
        f32=gradient.detach().contiguous().view(torch.uint8).numpy().tobytes()
        f64=np.frombuffer(f32,dtype='<f4').astype('<f8').tobytes()
        value={'schema':C.SEED_SCHEMA,'context':live.context,'W':old.pin(live.raw),
            'column':'conditional_J_plus_fixed_mu_U','gradient_F32':f32,'gradient_F64_exact_promotion':f64,
            'actual_vjp_receipt':call['return'],'seed_receipts':tuple(seed_refs),
            'shared_8_output_VJP_calls':1,'one_F64_sum_then_one_F32_seed_conversion':True,
            'state_dependent_psi_transmitted_once_by_original_J_full_state':True,
            'hard_quality_and_joint_policy_held_fixed':True,'hard_codec_derivative_claimed':False,
            'foundation_tower_VJP_calls':0,'native_worker_alone_differentiates_W':False,
            'fixed_external_mu':C.MU,'primitive_error_qualification':None}
        return {'value':value,'receipt':G.keep(retain,'dg.complete_mixed_W_bar',value)}
    finally:live.discard()
