"""Independent saved-byte joins only; no HIA module, Core or client import."""
from collections import Counter
from hashlib import sha256
import io
from pathlib import Path, PurePosixPath
import struct
import zipfile
from c3_origin import decode, pin, need, same
from saved_inputs import decode_token
from boundary_origin import token, fword, PRIMAL_NAMES, REVERSE_NAMES, extract_boundary
from retention import wire
import replay_contract as C


def verify(archive_raw,receipt_raw,source_raw,check):
    def ck(ok,label):check();need(ok,label)
    receipt=decode(receipt_raw);source=decode(source_raw)
    ck(receipt['passed']is True and receipt['closing_deadline_extension']is False
       and receipt['archive']==pin(archive_raw),'Actual complete successful producer archive')
    rows=receipt['members'];ck(type(rows)is list and 0<len(rows)<=4096,'All finite actual output members')
    members={};total=0
    for row in rows:
        ck(type(row)is dict and set(row)=={'path','bytes','sha256'},'Complete saved member descriptor')
        n=row['path'];p=PurePosixPath(n)
        ck(type(n)is str and p.as_posix()==n and not p.is_absolute()and '..'not in p.parts
           and '\\'not in n and n not in members and type(row['bytes'])is int
           and 0<=row['bytes']<=128<<20,'Unique bounded safe actual member')
        members[n]={k:row[k]for k in('bytes','sha256')};total+=row['bytes']
    ck(total<=128<<20,'Complete output extent fits frozen producer cap')
    with zipfile.ZipFile(io.BytesIO(archive_raw))as z:
        ck(z.namelist()==[r['path']for r in rows]and not z.comment,'Complete original ZIP namespace/order')
        for info in z.infolist():
            ck(not info.is_dir()and not info.flag_bits&1
               and info.file_size==members[info.filename]['bytes'],'Exact original central member')
            h=sha256();n=0
            with z.open(info)as f:
                while True:
                    check();b=f.read(65536)
                    if not b:break
                    n+=len(b);ck(n<=info.file_size,'Bounded member EOF');h.update(b)
            ck({'bytes':n,'sha256':h.hexdigest()}==members[info.filename],'Whole member SHA/CRC/EOF')
        def raw(n):
            ck(n in members,'Required actual member present')
            b=z.read(n);ck(pin(b)==members[n],'Full relation member identity');return b
        def obj(n):return decode(raw(n))
        result_raw=raw('retained/RESULT.json');result=decode(result_raw)
        ck(pin(result_raw)==receipt['result']and result['passed']is True and result['errors']==[]
           and result['schema']==C.PROFILE and result['source_manifest_sha256']==pin(source_raw)['sha256'],
           'Actual final result under this exact source')
        expected={r['path']:{k:r[k]for k in('bytes','sha256')}for r in source['files']}
        ck(obj('retained/SOURCE_BEFORE.json')==obj('retained/SOURCE_AFTER.json')==expected,
           'Complete frozen source before/after')
        binding=obj('retained/BINDING.original.json')
        ck(binding['schema']==C.PROFILE and binding['source_manifest_sha256']==pin(source_raw)['sha256']
           and binding['installation']==C.INSTALLATION and binding['state_root']==str(C.STATE)
           and binding['retained_state_scope']==C.STATE_SCOPE
           and binding['root_authorization']is True
           and binding['root_authorizes_public_retained_state_updates']is True
           and binding['hepta_root']==str(C.HEPTA)and binding['python']==C.PYTHON
           and binding['output']==str(C.OUTPUT)
           and binding['normal_request']==C.normal_request(),'Actual bound current backend and declared state scope')
        for phase,key in (('BEFORE','state_before'),('AFTER','state_after')):
            snapshot=obj('retained/STATE_%s_MANIFEST.json'%phase)
            ck(same(snapshot,result[key])and snapshot['root']==str(C.STATE)
               and snapshot['phase']==phase and snapshot['cloned_or_forged_owner']is False,
               'Full actual retained-state snapshot origin')
            ck(type(snapshot['directories'])is list and 0<len(snapshot['directories'])<=1024
               and len(set(snapshot['directories']))==len(snapshot['directories'])
               and snapshot['directories'][0]=='.'and len(snapshot['files'])<=1024,
               'Complete bounded retained-state namespace')
            amount=0
            for n,item in snapshot['files'].items():
                p=PurePosixPath(n)
                ck(p.as_posix()==n and not p.is_absolute()and '..'not in p.parts,
                   'Exact safe retained-state member')
                b=raw('retained/'+item['retained']['path']);amount+=len(b)
                ck(pin(b)==item['identity']=={k:item['retained'][k]for k in('bytes','sha256')},
                   'Entire actual state file retained before any snapshot claim')
            ck(amount==snapshot['bytes']and amount<=32<<20,'Complete actual retained-state byte extent')
        comparison=obj('retained/ACTUAL_COMPARISON.json')
        ck(same(comparison,result['comparison'])and comparison['passed']is True
           and comparison['fields_compared']==168 and comparison['unequal_words']==[],
           'Whole final168 comparison body')
        # Read the original transferred callback body from the real preserved
        # input table. No expected buffer is ever assigned to an actual slot.
        spec=binding['extractor']['transfer'];source_row=result['originals'][spec['path']]
        transfer_raw=raw('retained/'+source_row['retained']['path'])
        ck(pin(transfer_raw)=={k:spec[k]for k in('bytes','sha256')},'Exact original transfer body')
        transfer=decode(transfer_raw);callbacks=decode_token(transfer['callbacks_token'])
        retained_origin=[]
        dataset=extract_boundary(callbacks,transfer['origin'],retain=lambda label,value:retained_origin.append((label,value)))
        ck(len(retained_origin)==2 and len(dataset['rows'])==8,'Full original71 callback/wire/seed join')
        historical=decode((Path(__file__).resolve().parents[1]/'C3_ORIGIN_CONTRACT.json').read_bytes())
        old_source=result['originals'][binding['origin']['archive_path']]['retained']['path']
        old_zip=raw('retained/'+old_source)
        ck(pin(old_zip)==historical['archive'],'Exact full priorR3 archive bytes')
        with zipfile.ZipFile(io.BytesIO(old_zip))as prior:
            prior_result_raw=prior.read('retained/RESULT.json')
        ck(pin(prior_result_raw)==historical['result'],'Exact previously qualified role metadata')
        old_roles={r['role']:r for r in decode(prior_result_raw)['roles']if r['role']in('forward','vjp')}
        actual=[];all_events=[]
        ck(len(result['events'])==135,'All135 actual client/boundary events')
        for index,e in enumerate(result['events']):
            ck(e['file']['path']=='EVENT_%03d.json'%index,'Complete actual event order')
            b=raw('retained/'+e['file']['path']);ck(pin(b)=={k:e['file'][k]for k in('bytes','sha256')},'Actual event pin')
            v=decode(b);ck(v['kind']==e['kind'],'Actual event category')
            value=decode_token(v['value']);all_events.append((e['kind'],value))
            if e['kind']=='client':actual.append(value)
        expected_counts={('hia_law_registration','returned'):2,('hia_law_numeric','request'):16,
            ('hia_law_numeric','returned'):16,('hia_law_buffer','returned'):48,
            ('hia_law_primal','returned'):8,('hia_law_pullback','returned'):8,
            ('hia_law_client_terminal','returned'):1}
        ck(dict(Counter((e['operation'],e['phase'])for e in actual))==expected_counts,
           'All99 complete actual client callback records')
        order=[('hia_law_registration','returned')]*2
        for i in range(16):
            order.extend([('hia_law_numeric','request'),('hia_law_numeric','returned')]
                         +[('hia_law_buffer','returned')]*3
                         +[('hia_law_primal'if i<8 else 'hia_law_pullback','returned')])
        order.append(('hia_law_client_terminal','returned'))
        ck([(e['operation'],e['phase'])for e in actual]==order,
           'Exact actual request/return/buffer/decode order')
        boundary=[e for e in all_events if e[0]!='client']
        border=['hia_boundary.original_callbacks','hia_boundary.complete_origin_join','hia_boundary.replay_input']
        border+=['hia_boundary.forward.'+k for i in range(8)for k in('request','return')]
        border+=['hia_boundary.reverse.'+k for i in range(8)for k in('request','return')]
        border+=['hia_boundary.complete_comparison']
        ck([e[0]for e in boundary]==border,'Complete fixed boundary event order')
        ck(token(boundary[0][1])==token({'origin':transfer['origin'],'callbacks':callbacks})
           and token(boundary[1][1])==token(dataset)==token(boundary[2][1])
           and same(boundary[-1][1],comparison),'Whole original/input/comparison boundary joins')
        registrations={e['role']:e for e in actual if e['operation']=='hia_law_registration'}
        function_names=('finite_law_linearize','finite_law_vjp')
        ck(set(registrations)==set(function_names),'Both exact actual public function roles')
        for old_name,function in zip(('forward','vjp'),function_names):
            reg=registrations[function];old=old_roles[old_name];lease=reg['binding']['lease']
            ck(lease['artifact']==old['build']['native_artifact']and lease['id']!=old['lease']['id']
               and lease['generation']=='1'and lease['slot']==old['adopted']['target_slot']
               and reg['native_metadata']['installation']==C.INSTALLATION
               and reg['build']['installation']==C.INSTALLATION,
               'Fresh capability uses the exact previously qualified image and installation')
            refs=[old['verified']['verification_receipt'],old['encoded']['verification_receipt'],
                old['independent_machine_refinement']['verification_receipt'],
                old['evaluation']['evaluation_receipt'],old['adopted']['adoption_receipt']]
            ck(reg['binding']['official_originals']==refs and len(reg['originals'])==len(refs),
               'Complete old official registration/refinement-boundary provenance')
            for ref,item in zip(refs,reg['originals']):
                ck(item['ref']==ref and sha256(item['raw']).hexdigest()==ref['sha256'],
                   'Whole genuine official original bytes')
        requests=[e['request']for e in actual if e['operation']=='hia_law_numeric'and e['phase']=='request']
        returns=[e for e in actual if e['operation']=='hia_law_numeric'and e['phase']=='returned']
        buffers=[e for e in actual if e['operation']=='hia_law_buffer']
        primals=[e for e in actual if e['operation']=='hia_law_primal']
        reverse=[e for e in actual if e['operation']=='hia_law_pullback']
        calls=[]
        for i,(req,ret)in enumerate(zip(requests,returns)):
            function=function_names[0 if i<8 else 1]
            ck(req['sequence']==i+1 and token(req)==token(ret['request'])and req['role']==function
               and req['lease']==registrations[function]['binding']['lease'],
               'Exact actual request/return sequence/function/current lease')
            a=ret['actual'];ck(a['status']=='returned'and a['termination_confirmed']is True
                and a['values']==[0]and a['artifact']==req['lease']['artifact']
                and a['generation']==req['lease']['generation'],'Genuine public native return')
            parts={}
            for b in buffers[3*i:3*i+3]:
                row=b['row'];data=b['raw'];n=row['argument']
                ck(row in a['buffers']and n not in parts and type(data)is bytes
                   and row['byte_length']==len(data)and row['sha256']==sha256(data).hexdigest(),
                   'Complete actual retained native buffer words')
                ck(b['metadata']=={'lease':req['lease']['id'],'generation':req['lease']['generation'],
                    'artifact':req['lease']['artifact'],'function':req['role'],'argument':n,
                    'termination_confirmed':True},'Original native buffer ownership')
                parts[n]=data
            ck(set(parts)=={0,1,2},'Three whole actual buffers per native call')
            for n,arg in enumerate(req['arguments']):
                if 'bytes_hex'in arg:ck(parts[n].hex()==arg['bytes_hex'],'Actual readonly loan preserved')
            calls.append(parts)
        fields=0
        for i,row in enumerate(dataset['rows']):
            forward=calls[i];back=calls[i+8];primal=primals[i];adj=reverse[i]
            fq,fr=boundary[3+2*i][1],boundary[4+2*i][1]
            rq,rr=boundary[19+2*i][1],boundary[20+2*i][1]
            ck(token(fq)==token({'index':i,'conditioning_digest':row['conditioning_digest'],
                'input_words':row['input_words'],'original_handle':row['original_handle']})
               and token(fr)==token({'index':i,'actual':primal['result']})
               and token(rq)==token({'index':i,'actual_hia_primal':primal['result'],
                    'seed_words':row['seed_words'],'old_rust_handle':row['original_handle']})
               and token(rr)==token({'index':i,'actual':adj['result']}),
               'All actual boundary requests/results retain the same typed source and tape handles')
            ck(forward[0]==b''.join(bytes.fromhex(w)[::-1]for w in row['input_words']),
               'New forward consumed six original actual input words')
            ck(primal['tape']==forward[2]and len(forward[2])==176
               and back[0]==forward[2]and adj['tape_sha256']==sha256(forward[2]).hexdigest()
               and primal['result']['tape_sha256']==sha256(forward[2]).hexdigest()
               and adj['primal_handle']==primal['result']['handle']==i+1,
               'Each real VJP consumes its own new176-byte forward tape')
            seed=b''.join(bytes.fromhex(w)[::-1]for w in row['seed_words'])
            ck(back[1]==adj['seed']==seed,'Two original real mixed upstream seeds, unchanged')
            fw=tuple(fword(x)for x in struct.unpack('<13d',forward[1]))
            rw=tuple(fword(x)for x in struct.unpack('<8d',back[2]))
            ck(fw==row['rust_primal_words']and rw==row['rust_reverse_words'],
               'Independent all168 actual native output-word comparison')
            for phase,words,names,record in (('forward',fw,PRIMAL_NAMES,primal['result']),
                                            ('reverse',rw,REVERSE_NAMES,adj['result'])):
                c=comparison[phase][i]
                # RESULT is the original Store JSON projection; EVENT carries
                # the explicit tuple/list-preserving token. Only this declared
                # JSON boundary uses same(); every F64 word is checked below.
                ck(c['index']==i and same(c['actual'],record), 'Complete actual comparison result JSON origin')
                ck(tuple(fword(record[n])for n in names)==words,'Public decoded fields match actual raw buffer')
                ck(len(c['comparisons'])==len(names),'All named scalar fields retained')
                for name,word,record in zip(names,words,c['comparisons']):
                    ck(record=={'field':name,'rust_word':word,'hia_word':word,'word_equal':True},
                       'Exact field provenance and equality');fields+=1
        terminal=actual[-1]
        ck(terminal['operation']=='hia_law_client_terminal'and terminal['commands']==16
           and terminal['contexts']==8 and terminal['failed']is False
           and terminal['root_owned_leases_released_here']is False,'Python client closure is not service release')
        lifecycle=obj('retained/PUBLIC_LIFECYCLE.json');ops=lifecycle['operations']
        ck(set(lifecycle)=={'operations','owned','control_errors','closing_errors','cleanup_started',
                           'old_capabilities_reused','new_service_state_cloned','scope'}
           and lifecycle['control_errors']==[]and lifecycle['closing_errors']==[]
           and lifecycle['cleanup_started']is True and lifecycle['old_capabilities_reused']is False
           and lifecycle['new_service_state_cloned']is False and lifecycle['scope']==C.STATE_SCOPE
           and len(ops)==4
           and [r['request']['action']for r in ops]==['acquire_slot','acquire_slot','release_slot','release_slot'],
           'Exactly two public acquisitions and their real releases')
        for index,op in enumerate(ops):
            ck(set(op)=={'index','request','return','error','call_attempted','return_observed','retention_errors'}
               and type(op['index'])is int and op['index']==index and op['call_attempted']is True
               and op['return_observed']is True and op['error']is None and op['retention_errors']==[],
               'Every actual control call and return completed without a preservation failure')
            ck(raw('retained/PUBLIC_%02d_REQUEST.json'%index)==wire(op['request'])+b'\n'
               and raw('retained/PUBLIC_%02d_RETURN.json'%index)==wire(op['return'])+b'\n',
               'Standalone full public request/return bytes match the same lifecycle operation')
        owned=lifecycle['owned']
        ck(type(owned)is list and len(owned)==2,'Only the two actually acquired capabilities are owned')
        for index,(old_name,function)in enumerate(zip(('forward','vjp'),function_names)):
            owner=owned[index];acquire=ops[index]
            ck(set(owner)=={'function','acquisition_index','lease','release_operation_index'}
               and owner['function']==function and type(owner['acquisition_index'])is int
               and owner['acquisition_index']==index and type(owner['release_operation_index'])is int
               and owner['release_operation_index']==3-index,
               'Exact forward/reverse ownership order and one cleanup operation per capability')
            ck(acquire['request']=={'action':'acquire_slot','arguments':{
                    'target_slot':old_roles[old_name]['adopted']['target_slot']}}
               # PUBLIC is the original sort_keys JSON projection; EVENT
               # preserves typed dictionary insertion order. Only this JSON
               # metadata boundary uses canonical same(), as declared above.
               and same(acquire['return'],owner['lease'])
               and same(owner['lease'],registrations[function]['binding']['lease']),
               'Actual public acquire return is the owned capability used for registration and all invocations')
        for acquire,release in ((ops[0],ops[3]),(ops[1],ops[2])):
            ck(acquire['error']is None and release['error']is None
               and acquire['return']==release['request']['arguments']['lease']
               and release['return']=={'released':True,'generation':acquire['return']['generation'],
                                      'artifact_retained':True}, 'All actual capabilities really released')
        ck(fields==168 and result['public_operations_total']==20
           and result['local_expected_Core_constructions']==2
           and all(result[k]==0 for k in('official_new_worker_dispatches','official_new_emit_calls',
               'official_new_build_calls','official_new_evaluate_calls','new_VM_calls','new_Rust_calls',
               'new_model_calls','new_target_reads')),'Exact finite call accounting')
        return {'passed':True,'archive':pin(archive_raw),'receipt':pin(receipt_raw),
            'source_manifest_sha256':pin(source_raw)['sha256'],'members':len(rows),'expanded_bytes':total,
            'actual_forward_calls':8,'actual_VJP_calls':8,'exact_word_fields_checked':fields,
            'public_acquisitions':2,'public_releases':2,'fresh_tapes':8,
            'acquire_to_registration_joins':2,'standalone_public_byte_joins':8,
            'new_numeric_evaluations_here':0,'new_HIA_service_calls_here':0,
            'producer_external_normal_reaudited_here':False,
            'full_400state_or_all_input_refinement_claimed':False}
