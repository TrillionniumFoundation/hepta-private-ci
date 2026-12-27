"""One fixed eighty-input native/shared integration run; no quality sampling."""
import argparse, collections, hashlib, importlib, json, os, pathlib, struct, sys, time, traceback

def pin(data): return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
def read(item):
    p = pathlib.Path(item['path'])
    if not p.is_file() or p.is_symlink(): raise ValueError('bound regular file required')
    b = p.read_bytes()
    if pin(b) != item['identity']: raise ValueError('input identity mismatch')
    return b
def save(path, value):
    with pathlib.Path(path).open('xb') as f:
        f.write((json.dumps(value, sort_keys=True, indent=2)+'\n').encode()); f.flush(); os.fsync(f.fileno())

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--request',required=True); ap.add_argument('--out',required=True); a=ap.parse_args()
    request_raw=pathlib.Path(a.request).read_bytes(); request=json.loads(request_raw)
    out=pathlib.Path(a.out); out.mkdir(parents=True,exist_ok=False)
    start_cpu,start_wall=time.process_time(),time.monotonic(); result={'schema':'hepta.wsp.native-shared-integration.v1','completed':False,'request':pin(request_raw),'new_worlds':0,'new_endpoints':0,'new_training':0,'new_quality_alpha':0}
    counts=collections.Counter(); graph=None; policies=None; writer=None; native=None; records=None; error=None
    try:
        for item in request['inputs'].values(): read(item)
        if pathlib.Path(request['inputs']['runner']['path']).resolve()!=pathlib.Path(__file__).resolve():raise ValueError('actual runner path')
        save(out/'REQUEST.private.json',request)
        old=json.loads(read(request['inputs']['shared_request']))
        for item in old['source_files'].values(): read(item)
        original=json.loads(read(old['original_request'])); freeze=json.loads(read(old['original_freeze']))
        if freeze['request_identity']!=pin(read(old['original_request'])):raise ValueError('original request freeze')
        qualified=json.loads(read(request['inputs']['native_qualification'])); outer=json.loads(read(request['inputs']['native_outer']))
        if not qualified['ok'] or not outer['ok'] or outer['result']!=pin(read(request['inputs']['native_qualification'])):raise ValueError('native qualification not complete')
        if qualified['bindings']['native_image']!=request['inputs']['native_image']['identity']:raise ValueError('native artifact identity')
        for directory in [pathlib.Path(old['source_files']['shared_root_forward.py']['path']).parent,
                          pathlib.Path(old['original_request']['path']).parent,
                          pathlib.Path(request['inputs']['native_loader']['path']).parent]:sys.path.insert(0,str(directory))
        previous=importlib.import_module('run_shared_replay'); shared=importlib.import_module('shared_root_forward')
        actor=importlib.import_module('root_scope_actor'); core=importlib.import_module('root_scope_core')
        loader=importlib.import_module('native_root_control'); integrated=importlib.import_module('native_shared_root')
        for module,item in [(previous,old['source_files']['run_shared_replay.py']),(shared,old['source_files']['shared_root_forward.py']),
                            (loader,request['inputs']['native_loader']),(integrated,request['inputs']['integrated_graph'])]:
            if pathlib.Path(module.__file__).resolve()!=pathlib.Path(item['path']).resolve() or pin(pathlib.Path(module.__file__).read_bytes())!=item['identity']:
                raise ValueError('actual imported source identity')
        for module,name in [(actor,'root_scope_actor.py'),(core,'root_scope_core.py')]:
            if pin(pathlib.Path(module.__file__).read_bytes())!=original['implementation'][name]:raise ValueError('original actor/core identity')
        policies=actor.Policies(original)
        if previous.wire(policies.profile)!=previous.wire(freeze['numeric_profile']):raise ValueError('same frozen numeric profile')
        helpers,ast_proof=shared.bind_helpers(policies); save(out/'AST_BINDING.public.json',ast_proof)
        native=loader.NativeRootControl(request['inputs']['native_image']['path'],request['inputs']['native_image']['identity']['sha256'])
        records=(out/'NATIVE_CALLS.private.bin').open('xb')
        class RecordingControl:
            def control_words(self,*words):
                actual=native.control_words(*words); records.write(struct.pack('<7Q',*words,actual)); return actual
        graph=integrated.NativeSharedRootGraph(policies,helpers,core.public_price_scope,RecordingControl())
        save(out/'SHARED_IDENTITIES.public.json',graph.shared_identity)
        writer=previous.Writer(out,67108864)
        rows=list(previous.saved_rows(old,small=True))+list(previous.old_iid_rows(old))
        if len(rows)!=80:raise ValueError('fixed eighty inputs')
        for row in rows:
            value=previous.run_one(graph,row,shared.LABELS,counts,core,'native_shared_integration')
            value['control_backend']='pinned_HIA_native_root_v2'; writer.row(value)
            records.flush(); os.fsync(records.fileno())
        expected={'graph_queries':80,'full_output_pairs_exact':248,'F64_word_pairs_exact':12400,
                  'paired_G_tail_equalities':1280,'parent_SUBMIT_queries':42,'parent_non_SUBMIT_queries':38,'scope_false_queries':16}
        if any(counts[k]!=v for k,v in expected.items()):raise ValueError('fixed complete-output checks')
        expected_graph={'graph_queries':80,'native_phase0_calls':80,'native_phase1_calls':168,
                        'representation_invocations_source_bound':80,'encoder_invocations_source_bound':122,
                        'original_4x48_head_invocations_source_bound':248,'full_prediction_outputs':248}
        if any(graph.counts[k]!=v for k,v in expected_graph.items()) or native.calls!=248:raise ValueError('fixed integrated call graph')
        graph.verify_method_identity(); save(out/'ACTOR_IDENTITIES_AFTER.private.json',policies.verify_unchanged())
        for item in request['inputs'].values():read(item)
        for item in old['source_files'].values():read(item)
        result.update(completed=True,original_methods_unmodified=True,models_unchanged=True,sources_unchanged=True)
    except BaseException as exc:
        error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
        save(out/'FAILURE.private.json',error)
    finally:
        if writer is not None:writer.finish()
        if records is not None:records.flush();os.fsync(records.fileno());records.close()
        if native is not None:result['actual_native_calls']=native.calls;native.close()
        result.update(checks=dict(counts),graph_counts={} if graph is None else dict(graph.counts),
                      actor_control_counts={} if policies is None else dict(policies.counts),
                      CPU_seconds=time.process_time()-start_cpu,wall_seconds=time.monotonic()-start_wall,
                      failure=error,scope='Actual 64 saved OOD and 16 saved IID inputs; no claim of a new full 32768 native-integrated replay or model quality sample.')
        raw=out/'NATIVE_CALLS.private.bin'
        if raw.exists():result['native_call_records']=pin(raw.read_bytes());result['native_record_layout']='<7Q: six ABI args and actual result'
        save(out/'RESULT.public.json',result)
        print(json.dumps({'completed':result['completed'],'actual_native_calls':result.get('actual_native_calls',0),'checks':dict(counts),'CPU_seconds':result['CPU_seconds'],'failure':error}))
    return 0 if result['completed'] else 1

if __name__=='__main__':sys.exit(main())
