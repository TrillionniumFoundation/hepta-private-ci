"""Source/metadata preparation only: no target module imports or payload reads."""
from pathlib import Path
import ast,hashlib,json,os

ROOT=Path(__file__).absolute().parent
REMOTE='/home/qian-qi/wsp0b80-b49-shared-head-feasibility-v1'
THREADS=('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def read(path,cap=1<<20):
    assert path.is_file() and not path.is_symlink() and path.stat().st_size<=cap
    raw=path.read_bytes();assert len(raw)<=cap;return raw


def save(path,raw):
    with path.open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==raw


def literal(tree,name):
    nodes=[n.value for n in tree.body if isinstance(n,ast.Assign) and
        any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
    assert len(nodes)==1;return ast.literal_eval(nodes[0])


def main():
    dest=ROOT/'source_review_v1';dest.mkdir(mode=0o700)
    controller=ast.parse(read(ROOT/'run_real_once.py'));names=literal(controller,'NAMES')
    assert len(names)==24
    sources={}
    for name in sorted(names):
        raw=read(ROOT/name)
        if name.endswith('.py'):ast.parse(raw,filename=name)
        save(dest/name,raw);sources[name]=pin(raw)
    iraw=read(ROOT/'INPUT_INDEX_DRAFT.json');index=json.loads(iraw)
    assert pin(iraw)==dict(bytes=304957,sha256='8d24ccf7752af9857ceef58091e58cee2a6f7ce16f30abababf3361facd62773')
    save(dest/'INPUT_INDEX_FROZEN.json',iraw)
    meta=dest/'metadata';meta.mkdir(mode=0o700)
    for name,ref in index['metadata'].items():
        raw=read(ROOT/'metadata'/name);assert pin(raw)=={k:ref[k] for k in ('bytes','sha256')};save(meta/name,raw)
    limits=dict(prepare=(40,41,60,16<<20,32<<20,3000000),solve=(15,16,25,4<<20,8<<20,1000000),
        actual=(15,16,25,4<<20,8<<20,1000000),synthetic=(15,16,20,4<<20,4<<20,1000000))
    resources=dict(phases={k:dict(cpu_soft=v[0],cpu_hard=v[1],wall=v[2],output=v[3],research_reads=v[4],guarded_fraction_calls=v[5])
        for k,v in limits.items()},controller_cpu_soft=5,controller_cpu_hard=6,controller_wall=100,
        total_cpu_soft=75,total_cpu_hard_sum=79,external_timeout=120,H_timeout=135,AS_bytes=768<<20,
        H_memory_bytes=960<<20,total_output_bytes=32<<20,single_cpu=True,nice=15,file_cap=8<<20,
        child_log_cap=64<<10,controller_output_cap=8<<20,controller_read_cap=64<<20,
        per_numeric_phase_runtime_hash_read_cap=256<<20,expansion_cap=256<<20,
        fraction_value_bits=16384,fraction_preoperation_bits=32770,modular_operations=8000000,
        synthetic_external_timeout=25,synthetic_H_timeout=35,synthetic_H_memory_bytes=832<<20,
        parent_prefork_cpu_soft=5,parent_prefork_cpu_hard=41,parent_prefork_SIGXCPU_default_fatal=True)
    common=dict(schema='hepta.b49-shared-head-once-protocol.v1',root=REMOTE,status='DRAFT_AWAITING_REVIEW',
        execution_authorized=False,source_files=sources,resources=resources,
        original_numeric_profile=index['metadata']['ORIGINAL_NUMERIC_PROFILE.json'],
        teacher='filtered_direct_belief49',protected_parameter_words=147,mutable_parameter_words=49,
        original_rho_squared=index['parameter_contract']['rho_squared'],strict_margin='1/1099511627776',
        inner_log_grid_bits=120,log_series_bits=136,log_max_terms=64,one_modular_prime=65537,
        forbidden=['new_teacher','independent_law','64_or_1024_worlds','new_BFS','encoder','DP','PMF','Q147_box',
            'second_solver','retuned_margin','rerun_historical_UNKNOWN','radial_repair','candidate_selection'],
        every_failed_or_unknown_event_retained=True,automatic_retry=False,
        runtime_hash_IO_separate_from_research_IO=True,all_numerical_cost_in_phase_limits=True)
    protocols={}
    for mode in ('synthetic','real'):
        p=dict(common,event_key='wsp0b80-b49-shared-head-'+mode+'-once-v1',mode=mode)
        if mode=='real':
            p.update(input_index=dict(path=REMOTE+'/INPUT_INDEX_FROZEN.json',**pin(iraw)),
                synthetic_qualification=None,worlds=177,original_states=76984,support_states=1236,
                phases=['prepare','solve','actual'],max_solver_calls=1,max_parent_head=1236,max_candidate_head=1236,
                ideal_full_rank_submission_branch='ideal-family-excluded; no actual F64 exclusion claim',
                actual_word_gate_precedes_producer=True,inner_exact_row_gate_reported_separately=True)
        else:p.update(actual_payload_reads=0,max_solver_calls=1,head_calls=0,qualification_pass_key='passed')
        raw=(json.dumps(p,sort_keys=True,indent=2)+'\n').encode();save(dest/(mode.upper()+'_PROTOCOL_DRAFT.json'),raw)
        protocols[mode]=pin(raw)
    listing=dict(scope='source/metadata only; zero targets imported or executed',sources=sources,
        protocols=protocols,input_index=pin(iraw),payload_files=533,payload_bytes=21451286,
        source_bytes=sum(x['bytes'] for x in sources.values()))
    save(dest/'REVIEW_INDEX.json',(json.dumps(listing,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps(listing))


if __name__=='__main__':main()
