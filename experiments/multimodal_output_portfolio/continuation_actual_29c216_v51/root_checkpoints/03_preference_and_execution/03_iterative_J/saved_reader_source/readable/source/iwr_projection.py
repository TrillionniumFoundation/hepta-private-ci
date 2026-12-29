"""Saved eight-Linear/pool -> same-point J seeds -> shared W return joins."""
from hashlib import sha256
import struct
from reader_io import require,same,pin,canonical
from saved_words import WordArray
from iwr_words import fixed,promote32,narrow64
from iwr_common import PACKETS
import iwr_contract as R


def tensor(value,shape=None):
    require(type(value) is dict and set(value)=={'kind','dtype','shape','stride','device','layout',
        'byteorder','contiguous_value_bytes','nbytes','sha256'}
        and value['kind']=='torch-tensor-values-v1' and value['dtype']=='torch.float32'
        and value['device']=='cpu' and value['layout']=='torch.strided' and value['byteorder']=='little',
        'Exact complete original CPU float32 tensor descriptor')
    raw=value['contiguous_value_bytes']; count=1
    for n in value['shape']:
        require(type(n) is int and 0<n<=1024,'Bounded original tensor dimensions'); count*=n
    require(count<=1024*768 and type(raw) is bytes and len(raw)==4*count
        and value['nbytes']==len(raw) and value['sha256']==pin(raw)['sha256']
        and len(value['stride'])==len(value['shape'])
        and (shape is None or tuple(value['shape'])==tuple(shape)), 'All original tensor bytes and shape')
    for (w,) in struct.iter_unpack('<I',raw): fixed(w,32)
    return raw


def verify(ret,origin,raw_W,iteration,kind,previous=None):
    context={'profile':'ndu.shared-W.iterative-J.two-proposals.v1','source_manifest_sha256':R.PRODUCER_SOURCE,
        'run_identity':ret.identity,'iteration':iteration,'endpoint':kind,'W':pin(raw_W),
        'shape':(768,512),'parameter':'language_model.embedding_projection.weight'}
    linearq=ret.series('iw.projection.linear.request',8); linearr=ret.series('iw.projection.linear.return',8)
    poolq=ret.series('iw.projection.pool.request',8); poolr=ret.series('iw.projection.pool.return',8)
    tickets=[]; units=[]; prior=0
    for row,seq in enumerate(ret.series('iw.projection.new_actual_value',2)):
        ticket=ret.value(seq); pairs=[]
        require(all(same(ticket[k],v) for k,v in context.items()) and ticket['row']==row
            and ticket['packet_identity']==PACKETS[row] and ticket['origin_F_source']==R.FORWARD_SOURCE
            and same(ticket['origin_F_ticket'],origin['F'][row]['original_ticket'])
            and same(ticket['origin_F_journal'],origin['F'][row]['origin_readback']['whole_journal'])
            and tuple(ticket[k] for k in ('new_linear_calls','new_pool_calls','new_foundation_calls'))==(4,4,0)
            and ticket['original_F_ticket_reissued'] is False and ticket['new_F_or_R_normal_claimed'] is False,
            'Actual new cached-value ticket at this owner, not a reissued historical F')
        require(ticket['ticket_sha256']==sha256(canonical({k:v for k,v in ticket.items() if k!='ticket_sha256'})).hexdigest(),
                'Full new ticket canonical byte identity')
        for mode in range(4):
            pos=4*row+mode; qs,rs,ps,pr=linearq[pos],linearr[pos],poolq[pos],poolr[pos]
            require(prior<qs<rs<ps<pr<seq,'Actual eight shared projection calls and returns in row/mode order')
            q,r,p,o=(ret.value(s) for s in (qs,rs,ps,pr)); v=q['value']; cv=origin['caches'][(row,mode)]
            h=tensor(v['H']); mask=tensor(v['mask']); tokens=v['H']['shape'][1]
            require(tuple(v['H']['shape'])==(1,tokens,512) and 1<=tokens<=1024
                and tuple(v['mask']['shape'])==(1,tokens,1)
                and same(v['H'],cv['preprojection']) and same(v['mask'],cv['pool']['mask'])
                and same(v['context'],context) and v['row']==row and v['mode']==mode
                and same(v['origin_F_journal'],ticket['origin_F_journal'])
                and q['id']==r['id']==2*pos+1 and p['id']==o['id']==2*pos+2,
                'Frozen full H/mask and current shared-W context at the actual call')
            tensor(r['value'],(1,tokens,768)); out=o['value']
            require(set(out)=={'mask','count','pooled','norm','unit'} and same(out['mask'],v['mask'])
                and same(p['value']['context'],context) and p['value']['row']==row and p['value']['mode']==mode
                and ret.check_ack(p['value']['linear_return'],'iw.projection.linear.return')==rs,
                'Pool uses this complete actual Linear return')
            pooled=tensor(out['pooled'],(1,768)); unit=tensor(out['unit'],(1,768))
            count=tensor(out['count'],(1,1)); norm=tensor(out['norm'],(1,1))
            require(struct.unpack('<f',count)[0]>0 and struct.unpack('<f',norm)[0]>1e-12,
                    'Original finite pool domain, not a fresh normalization')
            source=ticket['mode_sources'][mode]
            require(source['mode']==mode and source['H']=={k:cv['preprojection'][k] for k in ('shape','nbytes','sha256')}
                and source['mask']=={k:cv['pool']['mask'][k] for k in ('shape','nbytes','sha256')}
                and ret.check_ack(source['linear_return'])==rs and ret.check_ack(source['pool_return'])==pr,
                'Ticket names full real cache sources and real return ACKs')
            pairs.append(pooled+unit); units.append(out['unit']); prior=pr
        require(tuple(bytes.fromhex(x) for x in ticket['raw_unit_pairs_f32le_hex'])==tuple(pairs)
            and bytes.fromhex(ticket['embedding_f64le_hex'])==b''.join(promote32(x[3072:]) for x in pairs),
            'Both raw/unit values and exact F32-to-F64 embedding promotion')
        if previous is not None:
            require(same(ticket['raw_unit_pairs_f32le_hex'],previous[row]['raw_unit_pairs_f32le_hex'])
                and ticket['embedding_f64le_hex']==previous[row]['embedding_f64le_hex'],
                'Fresh current projection exactly reproduces last accepted projection words')
        tickets.append(ticket); prior=seq
    return context,tuple(tickets),tuple(units)


def reverse(ret,context,rows,units,endpoint):
    complete=ret.one('gc.complete_five_column_VJP')
    require(len(complete['columns'])==5 and complete['native_VJP']==8
        and complete['active_tapes_consumed_once']==16 and complete['foundation_encoder_trained'] is False
        and complete['uniform_real_gradient_error_bounds'] is None
        and complete['no_IEEE_derivative_or_hard_quality_gain_claim'] is True,
        'Same-point full five-column reverse remains a conditional boundary')
    inputs=[ret.value(s)[1] for s in ret.series('modal.input:return',2)]
    roots={}
    for ci,name in enumerate(R.COLUMNS):
        column=complete['columns'][ci]; v=ret.ack(column['receipt'],'gc.'+name+'.complete_VJP','center_reverse')
        require(same(v,column['value']) and v['column']==name and same(v['value'],endpoint['values'][ci])
            and v['hard_codec_generator_gradient'] is False and v['fixed_external_eta']==4.0
            and v['state_dependent_frozen_preference_map'] is True and v['utility_head_training'] is False,
            'Five columns belong to the complete current hard-held-fixed graph')
        for row,ack in enumerate(v['row_returns']):
            root=ret.ack(ack,'gc.'+name+'.root.'+str(row)+'.complete_return','center_reverse')
            require(root['column']==name and root['row_identity']==rows[row]['identity']
                and root['embedding_input_identity']==inputs[row]['identity']
                and root['foundation_encoder_parameter_gradients'] is None
                and root['no_second_psi_addition'] is True and same(root['embedding'],v['embedding'][row]),
                'Actual root input, raw/output carry boundary, and psi chain used once')
            bar=root['embedding']; require(type(bar) is WordArray and bar.dtype=='<f8' and bar.shape==(1,4,768),
                'Complete original embedding cotangent')
            roots[(row,name)]=(root,ack)
        matrix=complete['parameter_matrix']; require(type(matrix) is WordArray and matrix.shape==(16255,5)
            and matrix.dtype=='<f8','Complete shared 16255 by five parameter matrix')
        column_bytes=b''.join(v['parameters'][n].raw for n in complete['parameter_order'])
        require(len(column_bytes)==16255*8 and column_bytes==b''.join(
            matrix.raw[(5*k+ci)*8:(5*k+ci+1)*8] for k in range(16255)),
            'Every shared parameter-column word in the complete original matrix')
    seeds=[]
    for row,seq in enumerate(ret.series('iw.projection.J_seed.original',2)):
        s=ret.value(seq); root,ack=roots[(row,'J')]
        require(s['row']==row and same(s['common_return'],root) and same(s['common_return_receipt'],ack)
            and same(s['J_aggregate_receipt'],complete['columns'][0]['receipt'])
            and s['context_average_already_upstream'] is True and s['extra_average_applied'] is False
            and same(ret.ack(s['new_ticket']['receipt'],'iw.projection.new_actual_value'),s['new_ticket']['value'])
            and s['new_ticket']['value']['W']==context['W'], 'Exact same-point J seed, no old seed or second average')
        raw=root['embedding'].raw
        for mode in range(4): seeds.append(narrow64(raw[mode*6144:(mode+1)*6144]))
    q=ret.one('iw.projection.shared_J_vjp.request'); r=ret.one('iw.projection.shared_J_vjp.return')
    require(q['id']==r['id']==17 and same(q['value']['context'],context)
        and q['value']['all_eight_outputs_share_one_current_W'] is True
        and q['value']['additional_division_by_two'] is False
        and same(q['value']['unit_outputs'],units) and len(q['value']['actual_seeds'])==8,
        'One actual shared-W VJP over all eight current unit outputs')
    for got,want in zip(q['value']['actual_seeds'],seeds): require(tensor(got,(1,768))==want,'Explicit F64 seed to F32 RNE')
    require(len(r['value'])==1,'One shared trainable W return'); gradient=tensor(r['value'][0],(768,512))
    bar=ret.one('iw.projection.complete_J_weight_bar')
    require(same(bar['context'],context) and bar['W']==context['W'] and bar['column']=='J'
        and bar['gradient_F32']==gradient and bar['gradient_F64_exact_promotion']==promote32(gradient)
        and ret.check_ack(bar['actual_vjp_receipt'],'iw.projection.shared_J_vjp.return')==ret.series('iw.projection.shared_J_vjp.return',1)[0]
        and bar['shared_8_output_VJP_calls']==1 and bar['F64_seed_to_F32_rounding_explicit'] is True
        and bar['conditional_hard_table_held_fixed'] is True and bar['hard_codec_derivative_claimed'] is False
        and bar['state_dependent_psi_transmitted_once_by_original_native_full_state'] is True,
        'Whole returned shared W gradient, exact promotion, and explicit derivative scope')
    return bar,{'five_column_rows':10,'shared_W_VJP':1,'original_seed_words_joined':6144,
        'gradient_F32':pin(gradient),'gradient_F64':pin(bar['gradient_F64_exact_promotion']),
        'VJP_or_model_recomputed':False}
