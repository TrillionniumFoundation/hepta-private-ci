"""Inspect retained bytes and path arithmetic using stdlib; no model imports/calls."""
from pathlib import Path
import ast, hashlib, io, json, math, os, struct, zipfile

ROOT = Path('/tmp/hepta_theory_29c21622cfa1/frozen_emit_continuation_2552ae1_20261225')
PUBLIC = ROOT / 'study_public_overlay'
def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(path): return json.loads(path.read_bytes())
def npy(raw):
    assert raw[:6] == b'\x93NUMPY'
    major, minor = raw[6:8]
    assert major in (1, 2, 3) and minor == 0
    offset = 10 if major == 1 else 12
    length = struct.unpack('<H' if major == 1 else '<I', raw[8:offset])[0]
    head = ast.literal_eval(raw[offset:offset+length].decode('latin1' if major < 3 else 'utf8'))
    data = raw[offset+length:]
    assert head['descr'] == '<f8' and not head['fortran_order']
    assert len(data) == 8 * math.prod(head['shape'])
    return head, data
def vals(raw):
    head, data = npy(raw)
    result = struct.unpack('<'+'d'*math.prod(head['shape']), data)
    assert all(math.isfinite(x) for x in result)
    return result
def close(a,b,tol=2e-14):
    assert math.isfinite(a) and math.isfinite(b) and abs(a-b)<=tol*max(1.,abs(a),abs(b)),(a,b)
def attrs(path,row):
    for a in row['xattrs']: assert os.getxattr(path,a['name']).decode()==a['value']
    assert os.getxattr(path,'user.library-file-id').decode()==row['library_file_id']

def main():
    manifest=read(PUBLIC/'PUBLIC_MANIFEST.json')
    assert sha((PUBLIC/'PUBLIC_MANIFEST.json').read_bytes())=='86d4359fc34a4f444b78b3c35f1b8ccad406a463df4fe76fc5f06ccf92565e9a'
    for name,row in manifest['files'].items():
        b=(PUBLIC/name).read_bytes();assert len(b)==row['bytes'] and sha(b)==row['sha256']
    archives=read(PUBLIC/'ORIGINAL_ARCHIVES.json'); phases=read(PUBLIC/'PHASE_SUMMARY.json')
    verified=[]; states={}; sources={}; times=[0.,0.,0.]
    for item,summary in zip(archives['originals'],phases['phases'],strict=True):
        phase=item['phase'];assert phase==summary['phase']
        path=ROOT/(phase+'_attempt1')/'frozen_emit_continuation.original.zip'; b=path.read_bytes()
        assert len(b)==summary['archive']['bytes']==item['library']['file_size_bytes']
        assert sha(b)==summary['archive']['sha256']==item['library']['original_archive_sha256']
        attrs(path,item['library'])
        with zipfile.ZipFile(path) as z:
            m=json.loads(z.read('OUTER_FILE_MANIFEST.json'))
            assert len(z.namelist())==len(set(z.namelist()))
            assert set(z.namelist())==set(m['files'])|{'OUTER_FILE_MANIFEST.json'}
            # Qualification bytes were independently audited before publication 198.
            if phase!='qualification':
                for name,row in m['files'].items():
                    payload=z.read(name);assert len(payload)==row['bytes'] and sha(payload)==row['sha256'],(phase,name)
            receipt=json.loads(z.read('results/PHASE_RECEIPT.json'))
            outer=json.loads(z.read('OUTER_RECEIPT.json'))
            assert receipt['status']=='passed' and outer['child_exit_code']==0
            assert z.read('results/PHASE_RECEIPT.json')==(PUBLIC/'receipts'/phase/'PHASE_RECEIPT.json').read_bytes()
            execution=read(PUBLIC/'receipts'/phase/'EXECUTION_RECEIPT.json')
            assert execution['automatic_retries']==0 and not execution['timeout']
            assert execution['exit_code']==(1 if phase=='evaluation' else 0)
            assert summary['transport_under_32_mib']==(len(b)<=32*1024**2)
            times[0]+=summary['phase_seconds'];times[1]+=summary['supervised_group_seconds']
            if phase.startswith('segment'):
                times[2]+=summary['phase_seconds'];i=int(phase[-2:])
                seal=json.loads(z.read('results/SEGMENT_SEAL.json'))
                states[i]=json.loads(z.read('results/CONTINUATION_STATE.json'))
                assert seal['completed_iterations']==4*i and seal['assessment_sequence']==1+8*i
                assert seal['new_assessments_in_segment']==(9 if i==1 else 8)
            if phase in ('assembly','selection','evaluation'):
                sources[phase]=path
                for name in ('OPERATION_RECORDS.json',{'assembly':'TRAINING_SEAL.json','selection':'SELECTION_SEAL.json','evaluation':'EVALUATION.json'}[phase]):
                    assert z.read('results/'+name)==(PUBLIC/phase/name).read_bytes()
            verified.append({'phase':phase,'sha256':sha(b),'payloads':len(m['files']),'new_payloads_inspected':phase!='qualification'})
    train=read(PUBLIC/'assembly/TRAINING_SEAL.json');ops=read(PUBLIC/'assembly/OPERATION_RECORDS.json')
    assert train['completed_iterations']==train['accepted_updates']==32
    assert len(ops)==train['actual_distinct_full_tree_assessments']==65
    assert [r['assessment_id'] for r in ops]==list(range(65))
    for i,state in states.items():
        assert state['operations']==ops[:1+8*i] and state['history']==train['history'][:4*i]
        assert state['iterations']==state['updates']==4*i
    for i,row in enumerate(train['history'],1):
        assert row['iteration']==i and row['status']=='accepted' and row['trial_count']==1
        assert row['after_external_root_ce']>=row['current_external_root_ce'] and row['after_utility']>=row['current_utility']
        if i>1: assert row['before_parameters_sha256']==train['history'][i-2]['after_parameters_sha256']
    costs=read(PUBLIC/'COSTS.json')
    for observed,key in zip(times,('all_12_phase_seconds','all_12_supervised_group_seconds','training_phase_seconds'),strict=True):close(observed,costs[key])
    for phase in ('assembly','selection','evaluation'):
        records=read(PUBLIC/phase/'OPERATION_RECORDS.json');totals={}
        for record in records:
            assert record['status']=='completed'
            for boundary,counts in record['counts'].items():
                dest=totals.setdefault(boundary,{k:0 for k in counts})
                for key,value in counts.items():dest[key]+=value
        assert totals==costs['observed_boundaries'][phase]['recorded_call_boundary_totals']
        assert len(records)==costs['observed_boundaries'][phase]['full_tree_assessments']
    candidates=[];law_rows=arrays=words=0
    for phase,count,seed in [('selection',32,20261225032),('evaluation',64,20261225033)]:
        with zipfile.ZipFile(sources[phase]) as z:
            name='SELECTION_SEAL.json' if phase=='selection' else 'EVALUATION.json'
            result=json.loads(z.read('results/'+name))
            assert result['split']['count']==count and result['split']['seed']==seed
            assert result['selected_candidate_id']==0
            if phase=='evaluation':assert result['reselection_performed'] is False
            base=result['candidates'][0];assert base['candidate_id']==0 and base['name']=='static_emit3'
            with zipfile.ZipFile(io.BytesIO(z.read('results/emit3/originals.npz'))) as e:
                initial=npy(e.read('initial_state.npy'));outputs=npy(e.read('outputs.npy'))
                terminal=vals(e.read('terminal_ce.npy'))
                emit_ce=-math.log(math.fsum(math.exp(-4*(g-.0015)) for g in terminal)/count)/4
                close(emit_ce,base['metrics']['external_root_ce'])
            laws={}
            for candidate in result['candidates'][1:]:
                cid=candidate['candidate_id'];prefix=f'results/candidate{cid}/'
                law=json.loads(z.read(prefix+'path_law.json'));metrics=json.loads(z.read(prefix+'metrics.json'))
                assert metrics==candidate['metrics'] and len(law)==count*21 and metrics['fixed_emit_f64_words_equal']
                assert all(r['work_units']==4+18*r['depth'] and r['cost']==.0005*r['work_units'] and len(r['path'])==r['depth'] for r in law)
                ce=-math.log(math.fsum(r['mass']*math.exp(-4*r['external_net_terminal_ce']) for r in law)/count)/4
                work=math.fsum(r['mass']*r['work_units'] for r in law)/count
                close(ce,metrics['external_root_ce']);close(work,metrics['mean_physical_work'])
                with zipfile.ZipFile(io.BytesIO(z.read(prefix+'full_tree.npz'))) as a:
                    assert npy(a.read('candidate_node_0_state.npy'))==initial
                    assert npy(a.read('candidate_node_0_outputs.npy'))==outputs
                    arrays+=2;words+=math.prod(initial[0]['shape'])+math.prod(outputs[0]['shape'])
                    terminals=[vals(a.read(f'candidate_node_{j}_terminal_ce.npy')) for j in range(21)]
                    reaches=[vals(a.read(f'candidate_node_{j}_log_reach.npy')) for j in range(21)]
                    policies=[vals(a.read(f'candidate_node_{j}_policy.npy')) for j in range(21)]
                    for i in range(count):
                        rows=law[i*21:(i+1)*21]
                        assert all(r['context']==i for r in rows) and len({str(r['path']) for r in rows})==21
                        close(math.fsum(r['mass'] for r in rows),1.)
                        for j,r in enumerate(rows):
                            assert r['original_terminal_ce']==terminals[j][i]
                            close(r['log_mass'],reaches[j][i]+math.log(policies[j][3*i]))
                            close(r['mass'],math.exp(r['log_mass']))
                            assert r['external_net_terminal_ce']==r['original_terminal_ce']-r['cost']
                if phase=='selection':assert candidate['eligible'] is False and ce<emit_ce+1e-10
                laws[cid]=law;law_rows+=len(law)
                candidates.append({'phase':phase,'candidate':candidate['name'],'external_ce':ce,'expected_work':work,'law_rows':len(law)})
            first,last=laws[1],laws[5]
            output_term=math.fsum(a['mass']*(math.exp(-4*b['external_net_terminal_ce'])-math.exp(-4*a['external_net_terminal_ce'])) for a,b in zip(first,last,strict=True))/count
            mass_term=math.fsum((b['mass']-a['mass'])*math.exp(-4*b['external_net_terminal_ce']) for a,b in zip(first,last,strict=True))/count
            summary=read(PUBLIC/'SUMMARY.json')[phase+'_update32_moment_decomposition']
            close(output_term,summary['fixed_anchor_path_mass_output_term']);close(mass_term,summary['path_mass_change_term'])
            close(output_term+mass_term,summary['moment_difference'])
    failed=archives['failed_evaluation_transport_prefix']
    paths=list(ROOT.glob('evaluation_executor_attempt1/FAILED_PREFIX.original.zip'));assert len(paths)==1
    assert paths[0].stat().st_size==failed['file_size_bytes'] and sha(paths[0].read_bytes())==failed['original_sha256']
    attrs(paths[0],failed)
    out={'schema':'hepta.frozen-emit.root-complete-retained-study.v1','status':'passed',
      'source_commit':'2552ae17837f4bed220e63d180e86c56d2c9bd08','public_payloads_verified':len(manifest['files']),
      'archives':verified,'real_updates':32,'trial_candidates':32,'rejected_candidates':0,'global_assessments':65,
      'segment_history_prefixes':8,'call_boundary_totals_recomputed':True,'path_law_rows_recomputed':law_rows,
      'root_state_output_arrays_compared':arrays,'root_state_output_f64_words_compared':words,'finite_candidates':candidates,
      'selection_and_evaluation_candidate':0,'scientific_phases_passed':12,'transport_gates_passed':11,
      'evaluation_transport_failure_and_originals_preserved':True,'all_library_xattrs_verified':True,
      'model_imports_forward_backward_calls':0,
      'scope':'Retained archive bytes, exact histories, saved call counts, root array words and path arithmetic. No model or implicit kernel reexecution; no new qualification/training/selection/evaluation.'}
    Path(__file__).with_name('ROOT_COMPLETE_READBACK.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out))
if __name__=='__main__':main()
