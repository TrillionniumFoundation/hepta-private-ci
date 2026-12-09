"""Reconcile original role enum, observed Rust commands and both HCSN software panels."""
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import zipfile

D=Path(__file__).resolve().parent
W=Path('/workspace/scratch/ca1a004c2239')
P=W/'continued-hepta-reports/work'
R=W/'hepta-cell-integrated'
S=Path('/tmp/hepta-ca1a-sharing-v15-public')
ST=Path('/tmp/hepta-stage-d-seven-slots-20261209-v1')
ZIP=W/'hepta-ff4c-ordinary-originals-20261209-v1/seven-run1/FF4C-SEVEN-OBSERVED-PUBLIC-STAGES.zip'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def main():
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    source=D/'cell_roles.rs';orig=source.read_bytes();blob=hashlib.sha1(('blob '+str(len(orig))+'\x00').encode()+orig).hexdigest()
    assert blob=='249c3a069d5a5d7ce259fd020a4f85e23c269e26'
    enum=re.search(rb'pub enum CellFunctionalRoleV1 \{(.*?)\n\}',orig,re.S)[1]
    names=re.findall(rb'^    (\w+),$',enum,re.M);names=[v.decode() for v in names]
    assert len(set(names))==len(names)==7
    contract=re.search(rb'pub struct CellCapabilityContractV1 \{(.*?)\n\}',orig,re.S)[1]
    fields=[s.decode() for s in re.findall(rb'^    pub (\w+):',contract,re.M)]
    assert fields==['type_id','generation','role','input_schema_digest','output_schema_digest','state_schema_digest','behavior_contract_digest']
    graphraw=(D/'FF4C-FROZEN-SOURCE-GRAPH.json').read_bytes()
    assert sha(graphraw)=='99cb1f4dc8bc23df4b60c573ef3c08adf3fc9ef0cfe18be5d4848a61a47d2dc1'
    graph=json.loads(graphraw)
    aliases={'entry':'codex-rs/hepta-agentd/src/bin/hepta-learning-research.rs','program':'codex-rs/hepta-agentd/src/research_readout_program_entry.rs','pen':'codex-rs/hepta-agentd/src/hcsn_pen_model.rs'}
    paths={p.stem[5:]:p for p in sorted(D.glob('ff4c-*.rs'))}
    evidence={}
    def src(p,needle):
        if isinstance(p,str):p=paths[p]
        b=p.read_bytes();lines=b.decode().splitlines();hits=[i for i,s in enumerate(lines,1) if needle in s]
        if len(hits)>1 and needle.startswith('Request::'):
            decoder=next(i for i,s in enumerate(lines,1) if 'fn decode_request(' in s)
            hits=[i for i in hits if i<decoder and lines[i-1].strip()==needle]
        if len(hits)!=1:raise ValueError((str(p),needle,hits))
        if p in paths.values():
            key=p.stem[5:];path=aliases.get(key,'codex-rs/hepta-agentd/src/'+key+'.rs')
            assert graph[path]==sha(b),(path,graph[path],sha(b))
        else:path=str(p)
        return {'path':path,'line':hits[0],'symbol_or_call':needle,'sha256':sha(b)}
    for k,p in paths.items():
        path=aliases.get(k,'codex-rs/hepta-agentd/src/'+k+'.rs')
        assert graph[path]==sha(p.read_bytes())
    role_path='codex-rs/hepta-neuron/src/cell_roles.rs'
    membership=role_path in graph
    with zipfile.ZipFile(ZIP) as z:
        def fact(file,pointer):
            b=z.read(file);v=json.loads(b)
            for key in pointer:v=v[key]
            return {'file':file,'bytes':len(b),'sha256':sha(b),'json_keys':pointer,'actual':v}
        actual=json.loads(z.read('RESULT.json'))['observed_commands']
        commands=[]
        for row in actual:
            name=row['name'];q=z.read(name+'-REQUEST.json');r=z.read(name+'-RECEIPT.json')
            assert sha(q)==row['request_sha256'] and sha(r)==row['status']['receipt_sha256']
            commands.append({'name':name,'exit':row['status']['exit_code'],'pid':row['pid'],'binary':row['actual_binary_sha256'],'argv':row['argv'],
                             'request_sha':sha(q),'receipt_sha':sha(r)})
        assert [(v['name'],v['exit']) for v in commands]==[('CREATE',0),('PROGRAM',0),('TRAIN',0),('COLD',0),('LEARNED-PROGRAM',1)]
        mfile='software-learned-task/NORMAL-SCORES.json';f_file='software-learned-task/NORMAL-FEATURES.json';end='software-learned-task/RESULT.json'
        feat=[fact(f_file,[k]) for k in ['actual_forwards','actual_prompt_tokens','original_source_sha256']]
        train=fact('TRAIN-RECEIPT.json',['fit','fit','returned_readout_sha256'])
        cold=fact('COLD-RECEIPT.json',['original','readout_sha256'])
        used=fact(mfile,['actual_numerical_return','readout_sha256'])
        assert train['actual']==cold['actual']==used['actual']=='c9a408374a5baa912cc42f4fd71570b6e776ebfede1d522c2c3096dfd370d415'
        fscore=fact(mfile,['actual_numerical_return','feature_source_sha256'])
        assert feat[2]['actual']==fscore['actual']
        def role(i,code,real_input,return_value,records,owner,missing):
            return {'role':names[i],'declaration':src(source,names[i]+','),'observed_sources':code,'real_input':real_input,
                    'real_return':return_value,'observed_evidence':records,'authority_owner':owner,'unwired_boundary':missing,
                    'capability_contract_instance_proven_in_ordinary_ff4c':False}
        pipeline_file=P/'native_hcsn_tool_skill_v2.py';associate=S/'associative_hcsn_native.py'
        ownerpy=P/'sqlite_skill_owner.py';holder=R/'experiments/stateful_tool_loop_v2/owner_admission.py'
        rows=[
          role(0,[src('entry','Request::Features {'),src('frozen_software_feature_process','pub fn execute_once('),src(pipeline_file,'def encoded(events):')],
           'Registered software pair and frozen feature process; independent HCSN panel encodes admitted integer token/function pairs as public event channels.',
           'Native program returned two feature forwards totalling 316 prompt tokens. HCSN research input is seven encoded events.',
           feat,'FrozenSoftwareFeatureProcessV1 owns encoder identity, source and invocation. SQLite journal owner admits event facts.',
           'Two 1024-term native dot products consume frozen native feature source. The 4x226 HCSN state lacks this native feature provenance and model contract.'),
          role(1,[src('entry','Request::InitializeToolStateBatches {'),src('research_readout_memory','pub(crate) struct ResearchMemoryOwnerV1'),src(R/'experiments/stateful_tool_loop_v2/belief.py','def restore(value):')],
           'Rust readout owner loads signed memory/source namespace. Independent Stage D cold worker restores seven exact SQLite-admitted probe bodies.',
           '384 fixed + 384 empirical + 384 Bayesian tasks restored seven facts; true last-known-token inference 47 times per arm.',
           [fact('COLD-RECEIPT.json',['original','current_use_authority'])],
           'ResearchMemoryOwnerV1 binds HostCurrentCutMemory, current lease and retained access. Stage D Python checkpoint is public research evidence.',
           'Public memory source ids/SQLite joins do not supply Rust Replay authority or a stateful native seven-slot adoption.'),
          role(2,[src(pipeline_file,'owner=KineticState.from_cut('),src(associate,'cell=KineticState.from_cut('),src('pen','pub async fn predict_pen_phase('),src('research_readout_decision_scoring','async fn score_research_decision(')],
           'Two distinct paths: real 860201 HCSN full-cut plus admitted seven-event history and immutable readout; FF4C active native model receives software features and ModelUse.',
           'Independent replay joined 14,336 score words and 3,072 owner effects/observations. Rust scored its original cold learned readout in two dot products.',
           [used,fscore,fact(mfile,['actual_numerical_return','completed_dot_products']),fact(mfile,['actual_numerical_return','completed_logit_multiply_accumulates'])],
           'HCSN research KineticState owns numeric state only. HcsnPenPhaseProfileV1 is a separate signed raw-u8 8x2 pen, 24 cells, 10 logits. Actual software scoring requires native ModelUse.',
           'No original current software artifact/dataset lineage or source grant maps these HCSN score words into the real FF4C command.'),
          role(3,[src('entry','Request::LearnedResearchProgram {'),src('program','let permission=cold.issue_decision_model_use('),src('program','let append=cold.append_research_decision_once('),src(associate,'def position(prefix, scores=None):')],
           'Research token selection from score matrix and public four-fact constraint. FF4C original model use, proposal, random draw, signed decision material and current ledger.',
           'Research selections presealed, executed by SQLite scorer. Fifth Rust command reached native scores; actual Decision admission expired.',
           [fact(end,['error']),fact(mfile,['qualified_risk'])],'Independent research selector has no effect grant. Native decision append crosses the registered authority with a fresh current time and original writer.',
           'A research argmax or matching cannot substitute for the native Decision current admission or invoke program execution after expiry.'),
          role(4,[src('entry','Request::Program {'),src('research_fixed_program_effect','fn create_fixed_program_effect('),src('program','let program=cold.execute_research_program_once('),src(ownerpy,'def issue(')],
           'Native fixed registered software and final-use scope; separate teacher-independent SQLite probes at input 13 using actual selected tokens.',
           'Native PROGRAM returned a real actor operation and goal_error=false. SQLite scored a rollback probe; distinct Stage D task runs did perform actual CAS commit.',
           [fact('software-task/RESULT.json',['complete_result','actual_actor_operation_id']),fact('software-task/RESULT.json',['complete_result','actual_actor_goal_error'])],
           'Rust FinalUse and registered program effect owner; SQLite store.apply_request for research worlds.',
           'The fifth command did not execute a program after failed Decision admission; rollback-probe success is not a native external effect receipt.'),
          role(5,[src('registered_software_outcome','async fn record_independent_verification('),src(holder,'def admit('),src(D/'verify_hcsn_tool_observations.py','def verify_panel(')],
           'Presealed HCSN token, known target, original SQL exposure and owner-produced response. Separate native registered software observer tracks observed operation.',
           'All 3,072 public bodies and authority-neutral admission audits matched their original SQL records byte for byte. Full vs masked on hidden slots is 77 vs 69 of 256; qualification failed.',
           [fact('software-task/RESULT.json',['complete_result','independent_qualification_cases']),fact(mfile,['qualified_risk'])],
           'Independent native registered software outcome owner or research SQL journal owner. A readout never supplies its own outcome.',
           'Research credit does not mint QualifiedRisk, append a native outcome or provide automatic native model adoption.'),
          role(6,[src('entry','Request::TrainFreshReadout {'),src('entry','Request::RecoverFreshReadout {'),src('fresh_goal_error_training','async fn train_fresh_goal_error_v1('),src(pipeline_file,'def model_fit(')],
           'Native one-row registered training source and preexisting namespace; separately 64 software worlds fit a frozen HCSN ridge readout.',
           'Native TRAIN, COLD and learned numerical scoring use the same 51763-byte readout. Cross-family 7-slot allocation formally held.',
           [fact('TRAIN-RECEIPT.json',['fit','fit','actual_training_rows']),train,cold,used,fact('COLD-RECEIPT.json',['original','readout_bytes']),fact(end,['adoption'])],
           'Native trainer and signed source/artifact custody distinguish replay, model training and model use. External historical-fit model is read-only.',
           'No native seven-role system update, qualified architecture adoption, or recursively improved operator follows from these outcomes.')]
    assert [v['role'] for v in rows]==names
    numeric=read(D/'HCSN-ORIGINAL-WORDS-TO-SQL.json')
    assert sum(v['owner_receipts_readmitted'] for v in numeric['panels'])==3072 and sum(v['differing_score_bits'] for v in numeric['panels'])==0
    from_native=sha(ZIP.read_bytes())
    q=read(ST/'observed/INDEPENDENT-REVIEW.json')
    assert all(v['goals']==384 and v['forced_last']==47 for v in q['arm'].values())
    sys.path.insert(0,str(R));from experiments.verification_cell_verify1 import model_protocol
    from experiments.stateful_tool_loop_v2 import belief
    real=read(P/'HCSN-ASSOCIATIVE-CHOICES.json')['rows'][0];rejections={}
    for name,fn in [('verify1 ACK-only input',lambda:model_protocol.messages(real,'neutral')),('public memory restore',lambda:belief.restore(real))]:
        try:fn()
        except ValueError as e:rejections[name]=str(e)
        else:raise ValueError('untyped actual claim unexpectedly crossed '+name)
    out={'schema':'hepta.observed_seven_role_contract_edge_inventory.v1','contract_git_commit':'f83e9323d9f402efa9590b73b4ab402b9fb5af77',
         'contract_git_blob':blob,'contract_sha256':sha(orig),'contract_fields':fields,'registered_roles':names,
         'native_projection':'ff4c97204c76e87974c913ef6dcc5b47cd1bef53','parent_full_repository_commit':'5acb743b9f613821b29f93d435ce77e1347f03f7',
         'native_pre_run_graph_sha256':sha(graphraw),'native_projection_file_count':len(graph),'same_role_declaration_file_in_projection':membership,
         'native_command_archive_sha256':from_native,'observed_native_commands':commands,'roles':rows,
         'declared_not_resolved':{'role_count':7,'concrete_seven_native_contracts_verified':0,'ordinary_combined_same_task_seven_run_observed':False},
         'two_legitimate_read_only_edges':{'cold_model_digest_train_to_cold_to_score':train['actual'],'actual_feature_digest_forward_to_score':fscore['actual'],
                 'independent_hcsn_numerical_to_external_sql_originals':sha((D/'HCSN-ORIGINAL-WORDS-TO-SQL.json').read_bytes())},
         'foreign_record_shape_rejections':rejections,'qualification':'0 new owner effects, samples or deployment authority',
         'wall_ns_before_output':time.perf_counter_ns()-start,'cpu_ns_before_output':time.process_time_ns()-cpu}
    b=(json.dumps(out,sort_keys=True,indent=2)+'\n').encode()
    with (D/'SEVEN-ROLE-MATRIX.json').open('xb') as f:f.write(b)
    print(len(b),sha(b),len(graph),membership,rejections)
if __name__=='__main__':main()
