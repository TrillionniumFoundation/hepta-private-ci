"""Only saved-word arithmetic and original metadata; no candidate imports/calls."""
from pathlib import Path
from fractions import Fraction as F
import ast, difflib, hashlib, json, math, os, resource, struct, time, zipfile

ROOT=Path(__file__).resolve().parent
DIRECT=Path('/workspace/scratch/93254713cb3c/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_direct_once_20261227_9325')
SHARED=Path('/workspace/scratch/29c21622cfa1/hepta-private-ci/experiments/multimodal_output_portfolio/supervised_joint_once_20261227_9325')
PARENT=Path('/workspace/scratch/29c21622cfa1/ndu_independent_direct_once_v1/source/dependencies/parent')
NORMAL=Path('/workspace/scratch/29c21622cfa1/root_supervised_direct_normal_v1')
ACTIVE=('T_weight','T_bias','I_weight','I_bias','A_weight','A_bias','V_weight','V_bias')
FROZEN=('modal_drive','critic_weight','critic_bias')
NAMES=ACTIVE+FROZEN
CHECKS=[]
DETAILS={}

def save(name,value):
    raw=json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False).encode()+b'\n'
    with (ROOT/name).open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def pin(p):
    raw=Path(p).read_bytes()
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def load(p): return json.loads(Path(p).read_bytes())
def word(x): return struct.pack('<d',x)
def fx(x): return F.from_float(x)
def exact(x): return {'numerator':str(x.numerator),'denominator':str(x.denominator),'approximate':float(x)}
def check(name,condition):
    CHECKS.append({'name':name,'passed':bool(condition)})
    if not condition: raise AssertionError(name)

def unwrap(p):
    v=load(p)
    if 'content' not in v: return v
    check(p.name+'.outer_success',v.get('isError') is False)
    a=[json.loads(x['text']) for x in v['content'] if x.get('type')=='text']
    check(p.name+'.single_json_text',len(a)==1)
    return a[0]

def npz_words(p):
    out={};members=[]
    with zipfile.ZipFile(p) as z:
        infos=z.infolist()
        check(p.name+'.unique_members',len(infos)==len({i.filename for i in infos}))
        for i in infos:
            raw=z.read(i)  # full member and CRC, no NumPy import
            check(p.name+':'+i.filename+'.header',raw[:8]==b'\x93NUMPY\x01\x00')
            n=struct.unpack('<H',raw[8:10])[0]
            h=ast.literal_eval(raw[10:10+n].decode('latin1').strip());a=raw[10+n:]
            shape=h['shape'];count=math.prod(shape)
            check(p.name+':'+i.filename+'.layout',h['descr']=='<f8' and h['fortran_order'] is False and isinstance(shape,tuple) and len(a)==8*count)
            values=struct.unpack('<'+'d'*count,a)
            check(p.name+':'+i.filename+'.finite',all(math.isfinite(x) for x in values))
            out[i.filename.removesuffix('.npy')]={'shape':list(shape),'raw':a,'values':values}
            members.append({'name':i.filename,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
                'array_raw_sha256':hashlib.sha256(a).hexdigest(),'words':count,'shape':list(shape)})
    return out,members

def snapshot_inputs():
    inputs={}
    for label,base in [('direct',DIRECT),('normal',NORMAL)]:
        for p in sorted(base.rglob('*')):
            if p.is_file(): inputs[label+'/'+p.relative_to(base).as_posix()]={'path':str(p),**pin(p)}
    names=['original/RESULT.json','original/HARD_BEFORE.json','original/HARD_AFTER.json',
        'original/ALL_HARD_PAYLOAD_COMPARISONS.json','original/NEW11_BEFORE.npz','original/NEW11_AFTER.npz',
        'original/CHECKPOINTS.json','original/TERMINAL_DEFINITION.json','frozen_source/SOURCE_MANIFEST.json']
    names+=['frozen_source/'+n for n in ('once_support.py','saved_checkpoint.py','science_common.py','supervised_terminal.py','vector_retention.py')]
    for n in names: inputs['shared/'+n]={'path':str(SHARED/n),**pin(SHARED/n)}
    pm=load(PARENT/'SOURCE_MANIFEST.json')
    for n in ['SOURCE_MANIFEST.json']+list(pm['files']): inputs['parent/'+n]={'path':str(PARENT/n),**pin(PARENT/n)}
    save('INPUT_IDENTITIES.json',inputs)
    return inputs

def source_check(pub):
    for p in pub['members']:check('publication:'+p['name'],pin(DIRECT/p['name'])=={k:p[k] for k in ('bytes','sha256')})
    check('published_members_43',len(pub['members'])==43)
    mf=load(DIRECT/'frozen_source/SOURCE_MANIFEST.json')
    check('Direct_manifest',pin(DIRECT/'frozen_source/SOURCE_MANIFEST.json')['sha256']=='ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155')
    for n,p in mf['files'].items():
        check('source:'+n,pin(DIRECT/'frozen_source'/n)==p)
        if n.endswith('.py'): ast.parse((DIRECT/'frozen_source'/n).read_text(),filename=n)
    pm=load(PARENT/'SOURCE_MANIFEST.json')
    check('parent_manifest',pin(PARENT/'SOURCE_MANIFEST.json')['sha256']=='128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0')
    for n,p in pm['files'].items(): check('parent:'+n,pin(PARENT/n)==p)
    inherited=['once_support.py','saved_checkpoint.py','science_common.py','supervised_terminal.py','vector_retention.py']
    for n in inherited: check('same_shared_helper:'+n,(DIRECT/'frozen_source'/n).read_bytes()==(SHARED/'frozen_source'/n).read_bytes())
    DETAILS['source_scope']={'Direct_members':len(mf['files']),'parent_members':len(pm['files']),
        'five_identical_helpers':inherited,'candidate_AST_only':True}

def parameters(result,reader,share):
    cp=load(DIRECT/'original/CHECKPOINTS.json')
    check('same_before_bytes',(DIRECT/'original/NEW11_BEFORE.npz').read_bytes()==(SHARED/'original/NEW11_BEFORE.npz').read_bytes())
    check('distinct_after_bytes',(DIRECT/'original/NEW11_AFTER.npz').read_bytes()!=(SHARED/'original/NEW11_AFTER.npz').read_bytes())
    check('same_58array_pin',cp['original_complete_saved_npz']==share['checkpoint_files']['original_complete_saved_npz'])
    check('same_old_base_kernel',all(cp[k]==share['checkpoint_files'][k] for k in ('frozen_base_identity','frozen_kernel_identity')))
    arrays={};npzs={}
    for label,rel in [('before','original/NEW11_BEFORE.npz'),('after','original/NEW11_AFTER.npz'),
        ('gradient','independent_readback/GRADIENTS_NEW8.npz'),('direction','independent_readback/DIRECTIONS_NEW8.npz')]:
        arrays[label],npzs[label]=npz_words(DIRECT/rel)
        check('npz_names:'+label,set(arrays[label])==set(NAMES if label in ('before','after') else ACTIVE))
    save('NPZ_MEMBER_IDENTITIES.json',npzs)
    for phase in ('before','after'):
        check('checkpoint_file:'+phase,pin(DIRECT/'original'/cp[phase]['file'])=={k:cp[phase][k] for k in ('bytes','sha256')})
        for n,a in arrays[phase].items():
            check('checkpoint_raw:'+phase+':'+n,{'bytes':len(a['raw']),'sha256':hashlib.sha256(a['raw']).hexdigest(),'shape':a['shape'],'dtype':'<f8'}==cp[phase]['blocks'][n])
    summary={x['name']:x for x in result['gradient_summary']};changes={x['name']:x for x in result['proposal_changes']};rows=[]
    for n in NAMES:
        old,new=arrays['before'][n],arrays['after'][n]
        changed=sum(old['raw'][8*i:8*i+8]!=new['raw'][8*i:8*i+8] for i in range(len(old['values'])))
        row={'name':n,'words':len(old['values']),'active':n in ACTIVE,'changed_words':changed,'clipped_words':0}
        if n in ACTIVE:
            g,d=arrays['gradient'][n],arrays['direction'][n]
            check('shapes:'+n,old['shape']==new['shape']==g['shape']==d['shape'])
            maximum=max(map(abs,g['values']))
            check('normalized_all_words:'+n,b''.join(word(x/maximum if maximum else 0.0) for x in g['values'])==d['raw'])
            raw=[a+(1.0/16.0)*v for a,v in zip(old['values'],d['values'])]
            projected=[min(4.0,max(-4.0,x)) for x in raw]
            check('update_all_words:'+n,b''.join(map(word,projected))==new['raw'])
            row['clipped_words']=sum(word(x)!=word(y) for x,y in zip(raw,projected))
            pairing=sum((fx(x)*fx(y) for x,y in zip(g['values'],d['values'])),F(0))
            check('positive_saved_gradient_pairing:'+n,pairing>0)
            check('gradient_linf:'+n,word(maximum)==word(summary[n]['gradient_linf']))
            row.update(gradient_linf=maximum,exact_saved_gradient_direction_pairing=exact(pairing),
                gradient_raw_sha256=hashlib.sha256(g['raw']).hexdigest(),direction_raw_sha256=hashlib.sha256(d['raw']).hexdigest())
        else: check('frozen_all_words:'+n,old['raw']==new['raw'])
        check('change_report:'+n,changed==changes[n]['changed_words']==reader['changed_words'][n] and row['clipped_words']==changes[n]['clipped_words']==reader['clipped_words'][n])
        rows.append(row)
    check('active_frozen_word_counts',sum(r['words'] for r in rows if r['active'])==16120 and sum(r['words'] for r in rows if not r['active'])==135)
    save('SAVED_PARAMETER_WORD_AUDIT.json',{'blocks':rows,'new_gradient_evaluations':0,'new_candidate_calls':0,
        'all_normalized_direction_update_words_verified':True,'scope':'Saved arithmetic identity; not a gradient correctness proof in every coordinate.'})

def saved_fd(reader):
    fd=load(DIRECT/'original/DIRECT_FD_RESULT.json');ad=reader['AD_source_Python_sum'];seq=0.0
    for x in reader['AD_block_contributions']:seq+=x
    ex=sum(map(fx,reader['AD_block_contributions']),F(0))
    check('AD_reduction_words',word(seq)==word(reader['AD_sequential_addition']) and word(float(ex))==word(ad) and word(seq)!=word(ad))
    out=[]
    for i,c in enumerate(fd['checks']):
        p=load(DIRECT/f'original/Direct_FD_h{i}_plus.json');m=load(DIRECT/f'original/Direct_FD_h{i}_minus.json');h=2.0**(-12-i)
        v=(p['value']-m['value'])/(2*h);e=abs(v-ad);tol=5e-9+2e-4*max(abs(v),abs(ad))
        check('saved_FD_reduction:'+str(i),c['h']==h and c['plus']==p['value'] and c['minus']==m['value'] and c['analytic']==ad and c['finite_difference']==v and c['absolute_error']==e and c['tolerance']==tol and e<=tol)
        out.append({'h':h,'saved_AD':ad,'FD_from_saved_outputs':v,'error':e,'tolerance':tol})
    a=(DIRECT/'independent_readback/FAILED_READER_V1_SOURCE.py').read_text();b=(DIRECT/'independent_readback/readback_direct.py').read_text()
    diff=''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='FAILED_READER_V1_SOURCE.py',tofile='readback_direct.py'))
    with (ROOT/'READER_V1_V2.exact.patch').open('xb') as f:f.write(diff.encode());f.flush();os.fsync(f.fileno())
    st=unwrap(DIRECT/'independent_readback/FAILED_READER_V1_STATUS.json');logs=unwrap(DIRECT/'independent_readback/FAILED_READER_V1_LOG.json')
    check('failed_reader_preserved',st['job_id']=='1a2b8cf779c-49c7-9f4' and st['state']=='failed' and st['exit_code']==1 and st['output_complete'] and st['output_durable'])
    raw=bytes.fromhex(logs['stderr']['bytes_hex'])
    check('failed_reader_stream',len(raw)==525 and raw.decode()==logs['stderr']['text'] and logs['stderr']['eof'] and b'analytic==fd_direction' in raw)
    DETAILS['FD']={'saved_scalar_reductions':out,'one_joint_direction':True,'four_saved_points':True,'new_FD_forward_calls':0,
        'sequential':seq,'source_sum':ad,'exact_rational_sum_rounded':float(ex),'difference':exact(fx(ad)-fx(seq)),
        'scope':'Two h on one joint direction, not all coordinates or all blocks independently.'}

def hard_comparisons(result,share):
    dh=[load(DIRECT/f'original/HARD_{p}.json') for p in ('BEFORE','AFTER')]
    sh=[load(SHARED/f'original/HARD_{p}.json') for p in ('BEFORE','AFTER')]
    pairs=load(DIRECT/'original/ALL_HARD_PAYLOAD_COMPARISONS.json')
    shared_pairs=load(SHARED/'original/ALL_HARD_PAYLOAD_COMPARISONS.json')
    sm={(x['row'],tuple(x['key']),x['mode']):x for x in shared_pairs['pairs']}
    seen=set();counts=[0]*4
    for x in pairs['pairs']:
        k=(x['row'],tuple(x['key']),x['mode']);check('unique_payload_key:'+str(k),k not in seen);seen.add(k);y=sm[k]
        check('shared_baseline_payload_pin:'+str(k),(x['before_bytes'],x['before_sha256'])==(y['before_bytes'],y['before_sha256']))
        check('payload_change_flag:'+str(k),x['changed']==((x['before_bytes'],x['before_sha256'])!=(x['after_bytes'],x['after_sha256'])))
        if x['changed']:counts[x['mode']]+=1
        if x['key']==['static',0]:check('static0_payload:'+str(k),x['changed'] is False)
    check('complete_payload_keys',seen=={(i,('static',m),a) for i in range(2) for m in range(16) for a in range(4)})
    for phase,h in enumerate(dh):
        check('target_law:'+str(phase),h['target_law_identity']==sh[phase]['target_law_identity'])
        for i,row in enumerate(h['rows']):
            shared_map={tuple(x['key']):x for x in sh[phase]['rows'][i]['hard_bundles']}
            for b in row['bundles']:
                qs=tuple(F(x) for x in b['per_modality_exact']);gross=sum(qs,F(0))/8+min(qs)/2
                check(f'exact_joint:{phase}:{i}:{b["key"][1]}',gross==F(b['joint_exact']) and float(gross)==b['joint'] and [float(x) for x in qs]==b['per_modality'])
                if phase==0:check(f'shared_baseline_quality:{i}:{b["key"][1]}',b==shared_map[tuple(b['key'])])
        best=max(range(16),key=lambda k:(h['constant_static_values'][k],-k))
        check('fixed_best_saved_value:'+str(phase),best==h['best_static_development_diagnostic'] and h['constant_static_values'][best]==h['best_static_value'] and h['constant_static_values'][15]==h['fixed_static15_value'])
    check('same_baseline_16_values',dh[0]['constant_static_values']==sh[0]['constant_static_values'])
    check('fees_preserved',dh[0]['fee_identities']==dh[1]['fee_identities'])
    changes=[]
    for i in range(2):
        before={tuple(x['key']):x for x in dh[0]['rows'][i]['bundles']};after={tuple(x['key']):x for x in dh[1]['rows'][i]['bundles']}
        for mask in range(16):
            b,a=before['static',mask],after['static',mask]
            delta=[F(x)-F(y) for x,y in zip(a['per_modality_exact'],b['per_modality_exact'])]
            check(f'text_quality_same:{i}:{mask}',delta[0]==0)
            check(f'no_saved_modal_decrease:{i}:{mask}',all(x>=0 for x in delta))
            changes.append({'row':i,'mask':mask,'modal_delta':[exact(x) for x in delta],
                            'joint_delta':exact(F(a['joint_exact'])-F(b['joint_exact']))})
    save('SAVED_HARD_COMPARISONS.json',{'scope':'Existing quality fractions and payload pins; no new scorer or payload body read.',
        'payload_pairs':128,'changed_by_mode':counts,'same_shared_baseline_128_pins':True,'changes':changes})
    def delta(a,b):return {'before':a,'after':b,'before_word':word(a).hex(),'after_word':word(b).hex(),'exact_difference':exact(fx(b)-fx(a))}
    comparisons={
        'Direct_fixed15_before_after':delta(result['before_hard_static15_CE'],result['after_hard_static15_CE']),
        'Direct_smooth15_before_after':delta(result['before_smooth_static15_CE'],result['after_smooth_static15_CE']),
        'Direct_best16_before_after_diagnostic':delta(result['before_hard_best_static'],result['after_hard_best_static']),
        'Direct_fixed15_to_shared_fixed15_after':delta(result['after_hard_static15_CE'],sh[1]['constant_static_values'][15]),
        'Direct_best16_to_shared_best16_after_diagnostic':delta(result['after_hard_best_static'],share['after_best_static']),
        'shared_dynamic_external_CE_to_Direct_fixed15_after':delta(share['after_hard_external_CE'],result['after_hard_static15_CE']),
        'shared_dynamic_recursive_NDU_to_Direct_fixed15_different_aggregation':delta(share['after_hard_recursive_NDU'],result['after_hard_static15_CE'])}
    save('SAVED_METRIC_COMPARISON.json',{'comparisons':comparisons,'new_CE_evaluations':0,'new_quality_evaluations':0,
        'warning':'Best16 is posthoc development diagnostic. Recursive NDU and external CE are distinct. Same upper allowance is not equal actual compute.'})

def normals(reader,pub):
    rows=[]
    for label,job,size in [('TRAINING','1a2b8ca3700-49c7-99e',695),('READBACK','1a2b8d1841a-49c7-a14',256)]:
        st=unwrap(NORMAL/(label+'_STATUS_001.original.json'));logs=unwrap(NORMAL/(label+'_LOGS_001.original.json'))
        check('formal_normal:'+label,st['job_id']==logs['job_id']==job and st['state']=='succeeded' and st['exit_code']==0 and st['output_complete'] and st['output_durable'] and st['automatic_retry'] is False)
        for stream,n in [('stdout',size),('stderr',0)]:
            b=bytes.fromhex(logs[stream]['bytes_hex'])
            check('formal_stream:'+label+':'+stream,len(b)==n==logs[stream]['size']==logs[stream]['next_offset'] and logs[stream]['offset']==0 and logs[stream]['eof'] and b.decode()==logs[stream]['text'] and b==(NORMAL/(label+'.'+stream+'.original')).read_bytes())
            check('stream_status:'+label+':'+stream,st['log_bytes'][stream]=={'seen':n,'stored':n} and st['log_synced'][stream] and not st['log_truncated'][stream] and st['log_errors'][stream] is None)
        last=json.loads(bytes.fromhex(logs['stdout']['bytes_hex']).decode().splitlines()[-1])
        check('stdout_result_pass:'+label,last['passed'] is True)
        if label=='TRAINING':check('normal_archive_identity',last['archive']==reader['archive']=={k:pub['full_original_archive'][k] for k in ('bytes','sha256')})
        else:check('normal_reader_result_identity',last['result']==pin(DIRECT/'independent_readback/RESULT.json'))
        rows.append({'label':label,'job_id':job,'stdout_bytes':size,'stderr_bytes':0,'complete_durable':True,
                     'request_start_not_locally_present':True})
    DETAILS['normal_records']=rows

def main():
    t=time.monotonic();resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20));resource.setrlimit(resource.RLIMIT_CPU,(40,45))
    inputs=snapshot_inputs();pub=load(DIRECT/'PUBLICATION_MANIFEST.json');source_check(pub)
    result=load(DIRECT/'original/RESULT.json');reader=load(DIRECT/'independent_readback/RESULT.json')
    status=load(DIRECT/'original/STATUS.json');protocol=load(DIRECT/'original/PROTOCOL.json');share=load(SHARED/'original/RESULT.json')
    check('success_records',result['passed'] is True and reader['passed'] is True and status['passed'] is True and status['error'] is None)
    check('same_terminal_bytes',(DIRECT/'original/TERMINAL_DEFINITION.json').read_bytes()==(SHARED/'original/TERMINAL_DEFINITION.json').read_bytes())
    check('same_terminal_target_ids',result['terminal_definition_identity']==share['terminal_definition_identity'] and result['target_binding_identities']==share['target_binding_identities'])
    check('fixed_mask_blocks_step',result['fixed_training_static_mask']==15 and protocol['active_blocks']==list(ACTIVE) and protocol['update']['block_step']=='1/16')
    parameters(result,reader,share);saved_fd(reader);hard_comparisons(result,share);normals(reader,pub)
    DETAILS['counts']={'active_words':16120,'frozen_words':135,'new_science_candidate_calls':0,
        'saved_named_recorder_rows':65+61+2*749+4*28,'named_rows_not_all_function_calls':True,
        'saved_science_payloads':256,'saved_science_codec_decodes':520,'public_decode_included':8,
        'external_reader_archive_members':10648,'external_reader_selected_full_typed_graphs':70,
        'this_audit_full_archive_downloaded':False,'this_audit_compact_zip_present':False}
    for k,p in inputs.items():check('unchanged:'+k,pin(p['path'])=={n:p[n] for n in ('bytes','sha256')})
    DETAILS['elapsed_seconds']=time.monotonic()-t
    DETAILS['method']='One bounded stdlib saved-evidence pass; individual checks are not experiments.'
    return {'passed':True,'check_count':len(CHECKS),'details':DETAILS,'checks':CHECKS}

if __name__=='__main__':
    error=None
    try: report=main()
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc)}
        report={'passed':False,'error':error,'check_count':len(CHECKS),'details':DETAILS,'checks':CHECKS}
    identity=save('SAVED_EVIDENCE_AUDIT.json',report)
    print(json.dumps({'passed':report['passed'],'checks':len(CHECKS),'result':identity,'error':error},sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)
