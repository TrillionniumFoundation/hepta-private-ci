"""Host-only preregistration preparation. Does not sample worlds or run fits."""
import argparse
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import zipfile

HERE=Path(__file__).resolve().parent
SOURCES=(
    'baseline_certificate.py','checkpoint_edit.py','compile_problem.py','context.py',
    'fit_one.py','fixed_eta_certificate.py','research_io.py','real_actor.py',
    'safety_envelope.py','margin_solver.py','materialize.py','test_blocks.py',
    'pooled_enclosure.py','aggregate_test.py','statistics.py','finalize.py',
    'validate_family.py','worlds.py','stage_entry.py',
    'source/joint_deploy.py','source/joint_task.py','source/joint_law.py',
    'source/legacy_task.py','source/planning.py','source/policy.py',
    'source/risk_graph.py','source/risk_summary.py')
MODEL={'bytes':161922,'sha256':'5eb60cd9e3199b635e73f720cd9aa96d68ff0f1dec38460e14904f98aaca76e5'}
CHECKPOINT={'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'}
EVALUATION={'bytes':192,'sha256':'2ffa6e4380762b49df7070f1fd5a3dec6a92aed306cfbbd4deb739fb02a95fbe'}
SELECTED=['selected_'+x for x in ('direct','adam','apg','direct_no_safety','direct_old_occupancy')]


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def write(path,raw):
    with path.open('xb') as stream:stream.write(raw)
    os.chmod(path,0o600)


def prepare(destination,model_path):
    os.umask(0o077);destination.mkdir(parents=True,exist_ok=False)
    source={name:(HERE/name).read_bytes() for name in SOURCES}
    for name,raw in source.items():ast.parse(raw,filename=name)
    assert len(source)==27 and len(source['stage_entry.py'])<=262144
    task_ast=ast.parse(source['source/joint_task.py'])
    action_node=next(n for n in task_ast.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ACTIONS' for t in n.targets))
    assert tuple(ast.literal_eval(action_node.value))==('STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1')
    model=model_path.read_bytes();assert pin(model)==MODEL
    assert 'nominal_raw' not in json.loads(gzip.decompress(model))
    contrasts=[['selected_direct','selected_adam'],['selected_direct','selected_apg']]
    contrasts += [[label,'e6'] for label in SELECTED]
    contrasts += [['selected_direct','selected_direct_no_safety'],['selected_direct','selected_direct_old_occupancy']]
    protocol={
        'schema':'hepta-original147-safe-action-margin-protocol-v6',
        'study_id':'e044-safe-margin-v6-20261226','frozen_before_new_worlds_and_fits':True,
        'upstream_reviewed_commit':'da9e4800954dba524804a4e5ad93ca60c29af66e',
        'independent_theory_commit':'d41e7663870ad0cdebbdacc98a1d11986b31911c',
        'sources':{name:pin(raw) for name,raw in source.items()},
        'model':MODEL,'checkpoint':CHECKPOINT,'evaluation_law':EVALUATION,
        'actions':['STOP','WAIT','READ','REPAIR','SUBMIT_0','SUBMIT_1'],
        'editable_support':'original w2[:3,:48] and b2[:3], 147 F64 words',
        'protected_network_words':4177,'network_words_total':4324,
        'radius':'708199901541993/1125899906842624','radius_is':'R, not squared radius',
        'ridge':'1/65536','anchor_margin':'1/4096',
        'objective':'ridge*||delta||^2/2 + sum_i max(b_i-A_i delta,0)^2/2, ||delta||<=R',
        'row_weight':1,'row_normalization':'none; deduplicated class/unsafe pairs and anchor comparisons each weight 1',
        'NDU_objective':'E[R] - CVaR_0.95(-R)/4 - E[inclusive calls]/100; task fees already included in R',
        'train_seed':secrets.randbits(128),'selection_seed':secrets.randbits(128),
        'train_worlds':32,'train_validation_blocks':2,'selection_worlds':16,
        'test_blocks':32,'test_worlds_per_block':32,'test_worlds':1024,
        'test_sampling':'new IID public worlds; learned and independent transition laws evaluated on each same world and fixed actual actions',
        'test_entropy':'one 32-byte os.urandom after seal and full materialization; SeedSequence spawns exactly 32 block seeds; no redraw',
        'train_block_semantics':'compile chooses one pooled baseline eta across all 32; each 16-world block uses that fixed eta and returns exact support/PMFs; only merged complete32 PMFs determine CVaR/J and gates',
        'anchors':['wait','read','repair','terminal'],
        'anchor_selection':'positive baseline-occupancy support gain in all-state alias-safe intersection; prefer root-containing class, then greatest exact gain, first world/state/action; one witness per category; missing category remains explicit zero arm',
        'safety_envelope':'baseline action beats each unsafe action with half its positive original machine margin; ties retain first-argmax order; affine proposal only, actual serialized Actor gates decide safety',
        'main_methods':['direct','adam','apg'],
        'direct':{'active_quadratic_steps_max':64,'ball_mu_bisections':96,'line_search':'all piecewise-quadratic breakpoints plus endpoints/adjacent machine values','network_backward':False,'derivatives':'analytic first/second order inside convex solver, not wholly derivative-free'},
        'adam':{'steps':4096,'learning_rate':1/64,'beta1':.9,'beta2':.999,'epsilon':1e-8,'returned_iterate':'lowest same-objective value; first tie'},
        'apg':{'steps':4096,'backtracking_max':32,'adaptive_restart':True,'returned_iterate':'lowest same-objective value; first tie'},
        'numeric_ball':'R*(1-2^-40) in proposals; actual saved Fraction differences and certificate use original R',
        'uniform_surrogate_certificate':'exact rational Fenchel lower bound with y>=0 and tau>=0; report requested and actual saved-difference primal, lower and gap separately',
        'mechanism_ablations':{
            'direct_no_safety':'same Direct and witness, only anchor rows, remove all safety rows',
            'direct_old_occupancy':'same Direct and witness; recompute safe intersections using baseline-positive-occupancy members only, omitting all other augmented states',
            'selection':'both inherit the selected main Direct witness; never independently select on selection/test; retain failed raw arms; unavailable inherited candidate stays unavailable'},
        'raw_arms':20,'raw_families':['direct','adam','apg','direct_no_safety','direct_old_occupancy'],
        'selection_rule':'main methods require all TRAIN and selection augmented states safe and strict exact pooled J improvement; maximize selection J with fixed anchor order ties; otherwise exact original E6',
        'test_labels':['e6','zero147']+SELECTED,'maximum_distinct_test_actors':6,
        'exact_no_difference_exit':'before drawing entropy, if all five selected full and staged checkpoint bytes equal original E6 and zero-edit proof holds, report exact identity/zero difference, preserve every fit/TRAIN/selection result, generate no test worlds',
        'evaluation_gates':'for each frozen selected main or ablation, both laws require all candidate-reachable actions safe under global baseline eta and certified empirical pooled J noninferiority; mean/CVaR/calls reported without individual nonregression gate',
        'pooled_arithmetic':{'probability_bits':128,'method':'per-atom outward dyadic probability/call endpoints, never renormalize; negative rewards reverse mean endpoints; min H_lower and min H_upper enclose global CVaR',
            'eta':'smallest loss atom minimizing H_upper; not claimed exact optimizer',
            'baseline_support_J_gap_upper':'(min H_upper-min H_lower)/4',
            'widths':'u=2^-128, a=average positive atoms: mean<=3*a*u, CVaR<=80*a*u, calls<=u, J<=(23*a+.01)*u',
            'contrasts':'pair per-world mean/call differences, shared baseline CVaR bounds; identical full conditional PMFs imply exact empirical difference zero'},
        'statistics':{'primary':{'law':'independent','left':'selected_direct','right':'selected_adam','metric':'J'},
            'contrasts':contrasts,'bootstrap_replicates':4000,'bootstrap_seed':20261226006,'bootstrap_batch':128,
            'bootstrap':'same multinomial whole-world counts for all labels and laws; recompute full mixture CVaR every resample; 95% pointwise percentile approximation conditional on frozen fit/selection',
            'Hoeffding_family':'2 laws x 9 contrasts x 2 metrics(mean,calls)=36 simultaneous coordinates, family error .05, range widths 8 and 12; conservative exact rational log-upper/sqrt-up arithmetic',
            'limitations':'no simultaneous multi-arm J claim, no training-randomness CI, no OOD or market profitability inference'},
        'isolation':'fit/TRAIN/selection contain fit-only E6 and learned law, reject full checkpoint/nominal; full original materialization only after seal; test entropy later',
        'actual_Actor':'original serialized w1/tanh/w2/b2/sigmoid; only representation cached; three uncached probes per world/candidate, all baseline identity words and terminal words checked; original mask and first argmax',
        'rollback':'research staging only, exact whole original gzip from before snapshot, both before/current hashes checked; immutable candidate artifacts and negative results retained; no production adoption',
        'caps':{'CPU_soft':45,'CPU_hard':46,'AS_bytes':1<<30,'wall_seconds':60,'file_bytes':4<<20,'input_files_max':16,'input_total_bytes':8<<20,'source_entry_bytes':262144,'train_augmented_states':200000,'constraint_rows':32768},
        'stage_plan':['compile','20 independent family/anchor fit stages','2 TRAIN validation blocks of16','merge TRAIN PMFs','selection and seal','full materialization','entropy or exact identity exit','32 test blocks of32','aggregate pooled enclosures','32 fixed-global-eta support blocks without Actor/new worlds','merge support','paired statistics','finalize and rollback'],
        'failure_policy':'resource/identity/runtime/source failure means incomplete phase; never substitute zero for missing arm, alter scientific budget/menu, redraw worlds, or relabel partial execution as complete',
        'resource_priority':'official hepta-compute Colab private cpu60 if ready; otherwise fresh readiness evidence and explicitly authorized bounded ROG fallback; no invented Kaggle profile',
        'cost_reporting':'separate compile, solver, exact certificate, Actor validation, selection, test, aggregation and statistics; solver-only time is not end-to-end saving',
        'scope':'research E6 finite tasks; conservative safe envelope is sufficient subset, infeasibility not impossibility of all147 or representation edits; terminal and representation remain fixed',
        'publication_gate':'root publishes protocol and pinned sources to Git and reads back byte-identical before any science; request binds commit, protocol and resource-readiness receipt'
    }
    raw=canonical(protocol);write(destination/'PROTOCOL.json',raw);write(destination/'MODEL.private.json.gz',model)
    memory=io.BytesIO()
    with zipfile.ZipFile(memory,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,content in sorted(source.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,content)
    archive_bytes=memory.getvalue();write(destination/'sources.zip',archive_bytes)
    write(destination/'source_entry.py',source['stage_entry.py'])
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        assert {name:pin(archive.read(name)) for name in archive.namelist()}==protocol['sources']
    receipt={'schema':'hepta-safe-margin-preparation-v6','protocol':pin(raw),'sources_zip':pin(archive_bytes),
        'model':MODEL,'source_entry':pin(source['stage_entry.py']),'source_count':len(source),
        'worlds_generated':0,'scientific_fits':0,'selection_or_test_read':False,
        'host_prepare_source':pin(Path(__file__).read_bytes()),'prepared_directory':str(destination.resolve())}
    write(destination/'PREPARATION_RECEIPT.json',canonical(receipt))
    print(json.dumps(receipt))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('destination',type=Path);parser.add_argument('--model',type=Path,required=True)
    args=parser.parse_args();prepare(args.destination,args.model)
