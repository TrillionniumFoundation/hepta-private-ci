"""Read-only independent complete-model identity audit; no author imports/forward."""
import collections,gzip,hashlib,json,os,pathlib,struct,sys,time,traceback,zipfile
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE=ROOT/'owner_inputs/b49_fixed177_value_preparation'
C=collections.Counter()
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise AssertionError(m)
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def put(p,x):
    raw=canon(x)+b'\n'
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return dict(bytes=len(raw),sha256=sha(raw))
def pin(p,h,pins):
    b=p.read_bytes();need(sha(b)==h,'SHA '+str(p));pins.append(dict(path=str(p),bytes=len(b),sha256=h));C['regular_files_rehashed']+=1;return b
def widen(w):
    s=w>>31;e=(w>>23)&255;m=w&((1<<23)-1);need(e!=255,'finite existing F32')
    if e:return (s<<63)|((e-127+1023)<<52)|(m<<29)
    if m==0:return s<<63
    k=m.bit_length()-1
    return (s<<63)|((k-149+1023)<<52)|((m-(1<<k))<<(52-k))
def tensor_words(model,raw,h):
    specs={'w1':([48,85],0,16320),'b1':([48],16320,16512),'w2':([4,48],16512,17280),'b2':([4],17280,17296)}
    need(set(h)=={'network.'+k for k in specs} and set(model['network'])==set(specs),'four tensors')
    for k,(shape,lo,hi) in specs.items():
        need(h['network.'+k]==dict(dtype='F32',shape=shape,data_offsets=[lo,hi]),'tensor schema')
        v=model['network'][k];need(isinstance(v,list) and len(v)==shape[0],'tensor outer dimension')
        if len(shape)==2:
            need(all(isinstance(row,list) and len(row)==shape[1] for row in v),'tensor inner dimension');v=[a for row in v for a in row]
        words=list(struct.iter_unpack('<I',raw[296+lo:296+hi]));need(len(v)==len(words),'complete word extent')
        for x,(w,) in zip(v,words):
            need(type(x) in (int,float) and struct.unpack('<Q',struct.pack('<d',x))[0]==widen(w),'independent IEEE F32 widening')
            C['existing_F32_to_JSON_F64_word_checks']+=1
def main():
    cpu=time.process_time();wall=time.monotonic();out=HERE/'execution_v1';out.mkdir();pins=[]
    put(out/'CLAIM.json',dict(key='wsp4f65-b49-fixed177-independent-model-identity-20261221-v1',source_sha256=sha(pathlib.Path(__file__).read_bytes()),automatic_retry=False,read_only=True))
    r=dict(review_status='FAIL')
    try:
        result_raw=pin(BASE/'identity_v2/RESULT.json','68e881751ff050df9df8992127fefe6d0b2ef11ac8cb74bb2353bb1021c7b2ff',pins);a=json.loads(result_raw)
        need(a['completed'] is True and a['error'] is None and a['deployment_admission'] is False,'identity-only complete result')
        source=pin(BASE/'qualify_model_context_v2_once.py','b31b4d23d850a9da5d65bdab5534f1cc481eac40e63ee2a73d2d5f10f63102ee',pins)
        oldsource=pin(BASE/'qualify_model_context_once.py','73a1b692176c6c8373060c802a4f586076ab63b662f708d9ec05415e7aa948ee',pins)
        previous=json.loads(pin(BASE/'identity_v1/RESULT.json','8a59c563a66e3eeae4142bbd9eb7f2a6c91b9f8f22426478fcd2ce389eb986c2',pins))
        amendment_raw=(BASE/'IDENTITY_AMENDMENT_FROZEN.json').read_bytes();am=json.loads(amendment_raw)
        pins.append(dict(path=str(BASE/'IDENTITY_AMENDMENT_FROZEN.json'),bytes=len(amendment_raw),sha256=sha(amendment_raw)))
        need(previous['completed'] is False and previous['status']=='FAILED_BEFORE_QUALIFICATION' and all(x==0 for x in previous['counts'].values()),'retain v1 zero-model failure')
        for version,rec,src in [('identity_v1',previous,oldsource),('identity_v2',a,source)]:
            b=pin(BASE/version/'CLAIM.json',rec['claim']['sha256'],pins);cl=json.loads(b)
            need(len(b)==rec['claim']['bytes'] and cl['automatic_retry'] is False and cl['scientific_forward_DP_authorized'] is False and cl['source_sha256']==sha(src),'original claim/source')
            need(cl['key']=='wsp4f65-b49-complete-model-context-identity-20261221-'+version[-2:],'separate version key')
        files={}
        for p in a['input_pins']:
            if 'path' in p:
                b=pin(ROOT/p['path'],p['sha256'],pins);need(len(b)==p['bytes'],'input extent');files[p['path']]=b
        zipname='neuron_audit/e6_alias_preflight/inputs/INPUTS_FROZEN.zip'
        br=files['neuron_audit/e6_alias_preflight/inputs/INPUT_BYTES_BINDING.json'];binding=json.loads(br)
        op=json.loads(files['neuron_audit/e6_alias_preflight/PROTOCOL_FROZEN.json'])
        local=b'/home/agent/wsp601614-research-20261220/value177/preparation_v1/INPUTS_FROZEN.zip'
        remote=b'/home/qq/.local/share/hepta-research/wsp601614-value177-20261220/original_preparation_v1/INPUTS_FROZEN.zip'
        need(br.count(local)==1 and br.count(remote)==0,'one historical transport path')
        need(sha(br)==am['original_local_sha256']==op['local_inputs']['original_preparation_binding']['sha256'] and sha(br.replace(local,remote))==am['remote_transport_sha256']=='eb3bc9b9e79bd6a9e49538a7683a68e7eb6c2e516e2b0da89abc94e4b1f80020','local old binding and transport-only remote digest')
        need(binding['bundle']['sha256']==sha(files[zipname]) and binding['worlds']==177 and binding['states']==76984,'old bundle metadata; no worlds evaluated')
        inventory={x['name']:x for x in binding['inventory']};need(len(inventory)==len(binding['inventory']),'unique inventory');members={}
        with zipfile.ZipFile(ROOT/zipname) as z:
            need(len(z.namelist())==len(set(z.namelist())),'unique zip entries')
            for p in a['input_pins']:
                if 'member' in p:
                    b=z.read(p['member']);old=inventory[p['member']]
                    need(len(b)==p['bytes']==old['bytes'] and sha(b)==p['sha256']==old['sha256'],'member original identity')
                    members[p['member']]=b;pins.append(dict(p))
        template=json.loads(gzip.decompress(members['provenance/EXPOSED16_PARENT_TEMPLATE.json.gz']));C['complete_model_JSON_parses']+=1
        need(template['schema']=='joint-policy-v1' and template['family']=='renewal' and template['head_dimensions']==[85,48,4] and template['public_dimensions']==43,'complete family/dimensions')
        context={k:v for k,v in template.items() if k!='network'};cr=canon(context)
        arms=json.loads(members['provenance/EXPOSED128_ARMS_PREPARED.json']);hm=json.loads(members['provenance/EXPOSED128_INPUT_MANIFEST.json'])
        need(sha(cr)==arms['nonnetwork_canonical_sha256']==a['nonnetwork_canonical_sha256']=='1a1feb47e0c83daf9bce1b451c3934702e7e87c84de5e351e15dcf3fb6cec5aa','historical complete nonnetwork context')
        need(sha(members['original_source/joint_deploy.py'])==a['original_Actor_source_sha256'],'Actor source pinned, never run')
        vr=json.loads(files['b49_matched_execution_preparation/execution_v1/verify/RESULT.json'])
        need(vr['scientific_completed'] is True and vr['full_three_arm_comparison_complete'] is True and vr['deployment_eligible'] is False and vr['NDU_or_OOS_qualification'] is False,'retain prior matched rejection')
        specs={'baseline':'b49_matched_execution_preparation/inputs/BP4.safetensors','direct':'b49_matched_execution_preparation/execution_v1/direct/QUARANTINED_CANDIDATE.safetensors','bp':'b49_matched_execution_preparation/execution_v1/bp/QUARANTINED_CANDIDATE.safetensors'}
        need([x['arm'] for x in a['models']]==['baseline','direct','bp'],'fixed three endpoints')
        baseline=files[specs['baseline']];allowed=set(range(17384,17576))|set(range(17588,17592));models=[]
        for item in a['models']:
            arm=item['arm'];raw=files[specs[arm]]
            need(len(raw)==17592 and struct.unpack_from('<Q',raw)[0]==288 and sha(raw)==item['source_safetensors_sha256'],'existing endpoint')
            h=json.loads(raw[8:296]);C['safetensors_header_parses']+=1
            need(all(x==y or i in allowed for i,(x,y) in enumerate(zip(raw,baseline))),'all nonB bytes original')
            af=item['artifact'];gz=pin(BASE/'identity_v2'/af['path'],af['sha256'],pins);need(len(gz)==af['bytes'],'container extent')
            encoded=gzip.decompress(gz);model=json.loads(encoded);C['complete_model_JSON_parses']+=1
            need(canon(model)==encoded and sha(encoded)==item['canonical_complete_model_sha256'],'canonical entire model')
            got={k:v for k,v in model.items() if k!='network'}
            need(got==context and canon(got)==cr and sha(cr)==item['nonnetwork_canonical_sha256'],'all context fields exact')
            tensor_words(model,raw,h)
            if arm=='baseline':
                old=arms['arms']['matched_bp4_f32']
                need(sha(encoded)==old['canonical_sha256']=='4f12b9d122529035a9b25f568e0a18111eb4f66d32f158cef5b7525beff1fd74' and sha(raw)==old['sha256'],'historical complete BP4 identity')
                need(any(v['path']==old['path'] and v['sha256']==sha(raw) and v['bytes']==len(raw) for v in hm['files']),'historical BP4 manifest')
            else:
                name='new_direct_f32' if arm=='direct' else 'new_autograd_f32'
                need(sha(raw)!=arms['arms'][name]['sha256'],'current matched B49 is not old Q147 arm')
            models.append(dict(arm=arm,safetensors_sha256=sha(raw),gzip_sha256=sha(gz),canonical_sha256=sha(encoded),all_nonB_bytes_identical=True,compared_F32_words=4324,changed_existing_B_words=sum(raw[i:i+4]!=baseline[i:i+4] for i in range(296,len(raw),4))))
        need(C['complete_model_JSON_parses']==4 and C['safetensors_header_parses']==3 and C['existing_F32_to_JSON_F64_word_checks']==12972,'complete independent coverage')
        r.update(review_status='PASS_IDENTITY_ONLY_NO_EVALUATION_ADMISSION',author_result_sha256=sha(result_raw),models=models,
          family='joint-policy-v1 / renewal / public43 / head85x48x4',nonnetwork_canonical_sha256=sha(cr),
          template_and_prior_BP4_canonical_identity_verified=True,all_existing_model_words_independently_widened=True,
          local_binding_original_unchanged=True,one_path_replacement_reproduces_declared_remote_digest=True,
          current_B49_endpoints_distinct_from_historical_Q147_pair=True,prior_B49_quality_rejections_retained=True,
          author_v1_cost={k:previous[k] for k in ('CPU_seconds','wall_seconds','counts')},
          author_v2_cost={k:a[k] for k in ('CPU_seconds','wall_seconds','counts')},
          author_cost_source='retained author results; not an independent parent resource meter',
          new_Actor_calls=0,new_head_calls=0,new_DP_calls=0,new_solver_calls=0,new_norm_checks=0,
          new_candidates=0,new_model_artifacts_written=0,new_world_or_law_values_read=0,
          author_scientific_modules_imported=0,new_evaluation_authorized=False,
          preparation_read_only_inspection_parses_and_time_not_in_script_counts=True)
    except BaseException:r['error']=traceback.format_exc()
    finally:
        r.update(independent_counts=dict(C),independent_cpu_seconds=time.process_time()-cpu,
                 independent_wall_seconds=time.monotonic()-wall,timing_excludes_interpreter_startup_and_final_fsync=True)
        put(out/'VERIFIED_INPUTS.json',pins);receipt=put(out/'INDEPENDENT_REVIEW.json',r)
        print(json.dumps(dict(status=r['review_status'],report=receipt,counts=dict(C),cpu=r['independent_cpu_seconds']),sort_keys=True))
    return 0 if r['review_status'].startswith('PASS') else 1
if __name__=='__main__':sys.exit(main())
