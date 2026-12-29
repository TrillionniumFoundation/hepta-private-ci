"""Offline cross-checks of archived results, without executing any external code."""
import argparse
import ast
from fractions import Fraction as F
from hashlib import sha256
import io
from math import factorial,isclose,isfinite,prod,sqrt
from pathlib import Path
import struct
from statistics import fmean
import tarfile
import zipfile

from verify_index import HERE,check,load,read_manifest,read_raw,validate_rows,write,xz


def same(x,y,atol=1.e-12):
    check(isclose(x,y,abs_tol=atol,rel_tol=0.),'numerical mismatch')


def bind(folder):
    rows = read_manifest()
    validate_rows(rows)
    check(sha256((HERE/'objects.tsv').read_bytes()).hexdigest()==load(
          (HERE/'coverage.json').read_bytes())['table_sha256'],'manifest')
    def raw(prefix):
        refs = [r for r in rows if r['blob'].startswith(prefix)]
        check(len(refs)==1,'unique object')
        r = refs[0]
        data = read_raw(folder,r['blob'],r['bytes'])
        check(data is not None and sha256(data).hexdigest()==r['sha256'],'source file')
        return data
    return raw


def dot(a,b):
    return sum((x*y for x,y in zip(a,b,strict=True)),F(0))


def inverse3(matrix):
    # Three-variable basis of the archived linear readout problem.
    block = [row+[F(i==j) for j in range(3)] for i,row in enumerate(matrix)]
    for i in range(3):
        k = next(j for j in range(i,3) if block[j][i])
        block[i],block[k] = block[k],block[i]
        block[i] = [x/block[i][i] for x in block[i]]
        for j in range(3):
            if i!=j:
                block[j] = [a-block[j][i]*b for a,b in zip(block[j],block[i])]
    return [r[3:] for r in block]


def multi(raw):
    summary = raw('6db3b8cd3481')
    j = load(summary)
    problems = {}
    with tarfile.open(fileobj=io.BytesIO(xz(raw('109a7ff3239e'))),mode='r:') as t:
        summary_seen = 0
        for item in t:
            if not item.isfile():continue
            if item.name.endswith('summary.json'):
                check(item.size==len(summary) and t.extractfile(item).read()==summary,'archive summary')
                summary_seen += 1
            if 'attempt003/' in item.name and item.name.endswith('/linear_problem.json'):
                key = item.name.split('/')[-2]
                check(key not in problems and item.size<=8192,'linear system')
                problems[key] = load(t.extractfile(item).read())
    check(summary_seen==1 and len(problems)==5 and j['unseen_initial_count']==321,'QVI archive')
    runs,passes,committed = 0,0,0
    out = []
    for key,n in zip(('one','two','three','five','nine'),(1,2,3,5,9)):
        arms = j['anchor_sets'][key]['arms']
        runs += len(arms)
        for method in arms.values():
            passes += int(method['full_validation_pass'])
            committed += int(method['transaction']['committed'])
        native = arms['READOUT_NATIVE_BOUNDED_LS']
        problem = problems[key]
        m = [list(map(F,row)) for row in problem['matrix']]
        target = list(map(F,problem['target']))
        check(len(m)==len(target)==n and all(len(row)==3 for row in m),'system dimensions')
        budget = F(problem['budget'])
        tolerance = F(problem['tolerance'])
        check(budget==F(.1) and tolerance==F(1e-10),'linear scope')
        delta = list(map(F,native['delta'][1:]))
        residual = max(abs(dot(row,delta)-rhs) for row,rhs in zip(m,target))
        check(max(map(abs,delta))<=budget,'readout box')
        item = dict(anchors=n,fit_max=native['fit_49_max'],held_max=native['held_49_max'],
                    linear_residual=float(residual),status=native['native_status'])
        if n<=2:
            check(residual<=tolerance and native['fit_pass'] and
                  native['native_status']=='FitFeasibleNeedsFullValidation','fit')
        else:
            check(residual>tolerance and not native['fit_pass'] and
                  native['native_status']=='NoEditInfeasible','rejection')
            cert = j['capacity']['results'][key]
            inv = inverse3(m[:3])
            for i,row in enumerate(inv):
                check([dot(row,c) for c in zip(*m[:3])]==[F(i==j) for j in range(3)],'inverse')
            sol = [dot(row,target[:3]) for row in inv]
            check(list(map(float,sol))==cert['unique_basis_solution'],'basis')
            # Each row r of the inverse bounds ||M d-t||_inf below by
            # (|r t|-budget)/||r||_1 whenever |d_j|<=budget.
            lower = max((abs(v)-budget)/sum(map(abs,row)) for row,v in zip(inv,sol))
            check(lower>tolerance,'box obstruction')
            item.update(exact_basis_max=float(max(map(abs,sol))),box_residual_lower=float(lower))
            if n>=5:
                w = list(map(F,cert['exact_left_null_witness']))
                check(len(w)==n and all(not dot(w,col) for col in zip(*m)),'left null')
                bound = abs(dot(w,target))/sum(map(abs,w))
                check(bound==F(cert['exact_lower_fraction']) and bound>tolerance,'left null lower')
                item['unbounded_residual_lower'] = float(bound)
        out.append(item)
    check(runs==30 and passes==j['full_validation_pass_count']==0 and
          committed==j['final_committed_candidates']==0,'QVI validation')
    return dict(problems=out,arms_by_anchors=runs,full_passes=passes,committed=committed,
                held_initials=321,outputs_per_initial=49)


def single(raw):
    with zipfile.ZipFile(io.BytesIO(raw('3de31cf7ffce'))) as z:
        keys = [i for i in z.infolist() if i.filename.endswith('ablation_attempt002/results.json')]
        check(len(keys)==1 and keys[0].file_size<1000000,'single anchor input')
        j = load(z.read(keys[0]))
    check(j['points']==21 and j['features_per_point']==49 and len(j['arms'])==8,'panel')
    base = j['arms']['KEEP']['panels']
    for v in j['arms'].values():
        check(len(v['panels'])==len(base)==21,'coverage')
        gaps = []
        for row,b in zip(v['panels'],base):
            check(b['initial']==row['initial'] and len(row['receiver_features'])==49,'anchors')
            gap = max(abs(a-x) for a,x in zip(row['receiver_features'],b['receiver_features'],strict=True))
            same(gap,row['max_feature_change'])
            gaps.append(gap)
        same(max(gaps),v['grid_max_feature_change'])
    direct = j['arms']['DIRECT']
    check(direct['original_gates_pass'] and not direct['every_grid_point_retained'],'single scope')
    return dict(arms=8,grid=21,features=49,direct_anchor=direct['anchor_max_feature_change'],
                direct_grid=direct['grid_max_feature_change'],cost_delta=direct['delta'][0],
                offset_delta=direct['delta'][1])


def matched(raw):
    j = load(raw('60ec33d946d4'))
    check(j['independent_recording_sources']==8 and j['recorded_windows']==32 and
          j['new_training_runs']==j['new_confirmations']==0,'matched scope')
    out = []
    for k,v in j['same_radius'].items():
        d = list(v['paired_source_delta'].values())
        check(len(d)==8,'paired sources')
        lp,grad = v['lp'],v['gradient']
        for arm in (lp,grad):
            check(arm['actual_l1_displacement']<=float(k)+1.e-10 and
                  not arm['registered_adopt'],'radius or adoption')
            same((arm['correct_windows']-.3*arm['purchase_count'])/32,arm['source_macro_utility'])
        same(fmean(d),grad['source_macro_utility']-lp['source_macro_utility'])
        same(fmean(d),v['gradient_minus_lp_source_macro'])
        signs = [sum(x>0 for x in d),sum(x==0 for x in d),sum(x<0 for x in d)]
        check(signs==v['gradient_win_tie_loss_sources'],'paired signs')
        out.append(dict(radius=float(k),lp=lp['source_macro_utility'],gradient=grad['source_macro_utility'],
                        differing=len(v['differing_purchase_decisions']),gradient_signs=signs))
    j = load(raw('b847a23992de'))
    trials = list(j['per_seed'].values())
    check(len(trials)==3,'seeds')
    faster,better,separate = 0,0,0
    for t in trials:
        direct = t['arms']['direct']
        same(direct['selected_dev_mse'],t['shared_head_mse'])
        same(direct['selected_preservation_mse'],t['shared_head_preservation_mse'])
        for k in ('joint_bp','profile_bp'):
            other = t['arms'][k]
            faster += int(direct['cold_seconds']<other['cold_seconds'])
            better += int(direct['selected_dev_mse']<other['selected_dev_mse'])
            separate += int(direct['shared_head_cold_hit_bounds_seconds'][1]<
                            other['shared_head_cold_hit_bounds_seconds'][0])
    for k,v in j['all_seed_endpoints'].items():
        same(max(t['arms'][k]['cold_seconds'] for t in trials),v['max_complete_cold_seconds'])
        same(max(t['arms'][k]['selected_dev_mse'] for t in trials),v['worst_selected_dev_mse'])
    return dict(same_radius=out,three_seed_two_bp_pairs=6,direct_faster_complete=faster,
                direct_smaller_dev_mse=better,direct_first_hit_strictly_earlier=separate,
                endpoints=j['all_seed_endpoints'])


def coordinates(raw):
    j = load(raw('b0b12302bbe1'))['comparison']
    check(sum(b['changed_words'] for b in j['blocks'].values())==j['numeric_changed_words']
          ==j['changed_binary64_words']==166,'word differences')
    check(sum(F(b['squared_exact']) for b in j['blocks'].values())==
          F(j['body76_delta']['squared_exact'])+F(j['readout90_delta']['squared_exact'])==
          F(j['whole166_delta']['squared_exact']),'block norm')
    z = load(raw('c2aebfc7c78c'))
    norms = z['norms']
    heads = []
    for prefix in ('effective','fixed_coordinate'):
        w,b,h = [F(norms[prefix+'_'+s]['squared_fraction']) for s in ('weight80','bias10','head90')]
        check(w+b==h,'head norm')
        heads.append(h)
    check(heads[1]/heads[0]==F(norms['squared_norm_ratio_new_over_old']['fraction']),'ratio')
    check(z['coefficient_identity']==dict(bias_terms_checked=10,nonzero_exact_residuals=0,
          weight_terms_checked=80) and z['counts']['forward']==0,'identity scope')
    j = load(raw('eee89c2a586c'))
    check(not j['fresh_blind_claim'],'WSP reuse')
    losses = []
    for model in j['models'].values():
        scores = model['scores']
        base = scores['zero_edit']
        for key,v in scores.items():
            if key=='zero_edit':continue
            check(v['rows']==base['rows']==3498 and v['logit_mse']<base['logit_mse'] and
                  v['cross_entropy']>base['cross_entropy'] and
                  v['probability_brier_per_row']>base['probability_brier_per_row'] and
                  v['correct']<base['correct'],'WSP objective')
            losses.append(base['correct']-v['correct'])
    check(len(losses)==12,'WSP arms')
    return dict(changed_words=166,head_norms=[sqrt(v) for v in heads],stored_identity_residuals=0,
                wsp_regressions=len(losses),correct_drop=[min(losses),max(losses)],examples=3498)


def saved_metric(archive,key,size):
    item = archive.getinfo(key+'.npy')
    check(item.file_size<=40000,'array length')
    data = archive.read(item)
    check(data[:8]==b'\x93NUMPY\x01\x00','NPY version')
    at = int.from_bytes(data[8:10],'little')+10
    expected = "{'descr': '<f8', 'fortran_order': False, 'shape': "+str(size)+", }"
    check(data[10:at].decode('ascii').strip()==expected,'NPY numeric layout')
    return struct.unpack('<%dd'%prod(size),data[at:])


def checkpoints(archive,summary):
    shared = {
        'encoder.0.weight':(32,128),'encoder.0.bias':(32,),
        'encoder.2.weight':(16,32),'encoder.2.bias':(16,),
        'text_head.weight':(10,16),'text_head.bias':(10,),
        'image_head.weight':(64,16),'image_head.bias':(64,)}
    body = {'body/U_0':(4,1),'body/bias_0':(4,),'body/U_1':(4,4),'body/bias_1':(4,)}
    records = {(r['seed'],r['arm']):r['parameter_changes']['last_update']
               for r in summary['checkpoint_selection_and_parameter_changes']}
    num,slots = 0,0
    changes = []
    for seed in (1103,2207,3301):
        reference = {}
        for arm in ('plain_mlp','phase_fixed','phase_trainable'):
            shapes = shared if arm=='plain_mlp' else shared|body
            for e in range(5):
                key = f'training_outputs/models/seed_{seed}/{arm}/epoch_{e}.npz'
                with zipfile.ZipFile(io.BytesIO(archive.read(key))) as block:
                    check(len(block.infolist())==len(shapes) and
                          set(block.namelist())=={k+'.npy' for k in shapes},'tensor roster')
                    state = {k:saved_metric(block,k,shape) for k,shape in shapes.items()}
                check(all(isfinite(x) for v in state.values() for x in v),'finite coefficients')
                num += 1
                slots += sum(map(len,state.values()))
                if e==0:
                    for k,v in state.items():
                        check(reference.setdefault(k,v)==v,'paired initial numerical state')
                if arm!='plain_mlp':
                    check(all(x==0. for x in state['body/U_0']),'inactive input map')
                if arm=='phase_fixed':
                    check(all(state[k]==reference[k] for k in body),'fixed body')
                if e==4:
                    moved = 0
                    squares = 0.
                    for k,v in state.items():
                        d = [x-y for x,y in zip(v,reference[k])]
                        if k in shared:
                            same(sqrt(sum(x*x for x in d)),records[seed,arm][k])
                        else:
                            moved += sum(x!=0. for x in d)
                            squares += sum(x*x for x in d)
                    same(sqrt(squares),records[seed,arm]['body_l2'])
                    if arm=='phase_trainable':changes.append(moved)
    check(num==45 and slots==266970 and changes==[24,24,24],'parameter exposure')
    return dict(model_states=num,stored_values_with_repeats=slots,
                shared_scalars=5914,phase_body_scalars=28,fixed_zero_input_scalars=4,
                trained_body_coordinates_changed_per_seed=changes)


def ndu(raw):
    j = load(raw('76a2d65b6112'))
    packed = raw('a3290bc5a5a4')
    check(sha256(packed).hexdigest()==load(raw('69a75652b3e4'))['archive_sha256'],'training result archive')
    check(j['original_archive_sha256']==load(raw('28c958d2'))['archive_sha256'],'training input reference')
    check(sha256(raw('cf3e2aaee7aa')).hexdigest()==j['output_sha256']['paired_test_metrics.npz'],'metric data')
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        check(len(z.infolist())==133 and len(set(z.namelist()))==133,'archive count')
        outer = load(z.read('FILE_MANIFEST.json'))['files']
        inner = z.read('training_outputs/FILE_MANIFEST.json')
        check(sha256(inner).hexdigest()==j['result_manifest_sha256'],'inner manifest')
        check(set(outer)==set(z.namelist())-{'FILE_MANIFEST.json'},'coverage')
        for base,entries in [('',outer),('training_outputs/',load(inner))]:
            for name,pin in entries.items():
                data = z.read(base+name)
                check(len(data)==pin['bytes'] and sha256(data).hexdigest()==pin['sha256'],'archive entry')
        inspected = checkpoints(z,j)
    names = ('plain_mlp','phase_fixed','phase_trainable')
    seeds = (1103,2207,3301)
    key = 'expected_joint_quality'
    with zipfile.ZipFile(io.BytesIO(raw('cf3e2aaee7aa'))) as z:
        q,p,m,a = [saved_metric(z,k,(3,3,360)) for k in
                   (key,'expected_correct_label_probability','weighted_pixel_mse','argmax_accuracy')]
        saved = saved_metric(z,key+'_paired_seed_average',(3,360))
    residual = max(abs(u-v*(1.-w)) for u,v,w in zip(q,p,m))
    check(residual<=1.e-13,'joint quality identity')
    metrics = {(r['seed'],r['arm']):r for r in j['selected_metrics']}
    for i,s in enumerate(seeds):
        for k,arm in enumerate(names):
            pos = (i*3+k)*360
            for array,metric in [(q,key),(p,'expected_correct_label_probability'),
                    (m,'weighted_pixel_mse'),(a,'argmax_accuracy')]:
                same(fmean(array[pos:pos+360]),metrics[s,arm][metric])
    pairs = {(r['left'],r['right']):r for r in j['paired_comparisons']
             if r['seed']=='pooled' and r['metric']==key}
    effects = []
    for k,(a,b) in enumerate([(2,1),(2,0),(1,0)]):
        row = pairs[names[a],names[b]]
        d = [fmean(q[(i*3+a)*360+t]-q[(i*3+b)*360+t] for i in range(3)) for t in range(360)]
        for idx,item in enumerate(d):same(item,saved[k*360+idx])
        same(fmean(d),row['mean'])
        check(sum(v>0 for v in d)==row['positive_count'] and
              sum(v<0 for v in d)==row['negative_count'],'image pair counts')
        effects.append(dict(left=names[a],right=names[b],mean=fmean(d),
                            wins=row['positive_count'],losses=row['negative_count']))
    return dict(rows=len(q),distinct_images=360,quality_identity_max=residual,effects=effects,checkpoints=inspected)


def retained(raw):
    counts,files,size,ids = [],0,0,set()
    for key in ('d39dcb3f28f0','eafb2ab05816','fd2a114491d9','74f816de255a','32f7d62db573'):
        j = load(raw(key))
        check(len(j['files'])==j['file_count'] and sum(item['bytes'] for item in j['files'])==
              j['total_bytes'],'retention manifest')
        counts.append(j['file_count'])
        files += j['file_count']
        size += j['total_bytes']
        ids.update(item['oid'] for item in j['files'])
    check(load(raw('7636f1db2c94'))['cell_adoption'] is False,'source adoption')
    return dict(entries_per_list=counts,entries=files,listed_bytes=size,listed_objects=len(ids),
                overlapping_inventory=len(ids & {r['blob'] for r in read_manifest()}))


def archives(raw):
    rows = read_manifest()
    matches = 0
    total = 0
    receipts = []
    for prefix in ('5aff017fd594','fa168f84b4ad','02e30f4e393b'):
        j = load(raw(prefix))
        offset = 0
        groups = set()
        for i,p in enumerate(j['parts'],1):
            matches_in_index = [r for r in rows if r['family']=='ndu_vectorized'
                                and r['part']==i and r['bytes']==p['bytes']]
            # The path hash binds the full path. The archive groups use the base path.
            # Resolve equal-length parts by the unique last part in their own bundle.
            endings = [r for r in rows if r['family']=='ndu_vectorized'
                       and r['part']==len(j['parts']) and r['bytes']==j['parts'][-1]['bytes']]
            check(len(endings)==1,'split group')
            selected = [r for r in matches_in_index if r['bundle']==endings[0]['bundle']]
            check(len(selected)==1 and p['offset']==offset,'split order')
            row = selected[0]
            groups.add(row['bundle'])
            check(row['format']=='zip' and row['bundle']!='-','split form')
            offset += p['bytes']
            if row['origin']!='missing':
                check(row['sha256']==p['sha256'],'split receipt digest')
                matches += 1
            total += 1
        check(len(groups)==1 and offset==j['archive_bytes'],'split bytes')
        receipts.append(offset)
    torch = load(raw('24f6c2b99908'))['outer']
    items = [r for r in rows if r['family']=='ndu_torch' and r['bytes']==torch['bytes']]
    check(len(items)==1,'torch result')
    if items[0]['origin']!='missing':
        check(items[0]['sha256']==torch['sha256'],'torch receipt')
        matches += 1
    total += 1
    col = load(raw('c208e2c5e79b'))['archive_verification']
    meta = load(raw('fa168f84b4ad'))
    summary = load(raw('65eeb54a3a5f'))
    for k,r in [('outer',meta),('scientific_inner',summary)]:
        check(col[k]['sha256']==r['archive_sha256'] and col[k]['bytes']==r['archive_bytes'],'VJP scope')
    check(summary['execution_ordinal']==2 and summary['independent_numeric_passed'] and
          summary['finite_difference_directions']*4==summary['finite_difference_objectives_recomputed'],
          'VJP records')
    return dict(split_sizes=receipts,historical_receipts=total,matched_content=matches,
                recorded_vjp_logical_cases=summary['logical_cases'],
                recorded_vjp_directions=summary['finite_difference_directions'],
                outer_vjp_bytes=col['outer']['bytes'],inner_vjp_bytes=col['scientific_inner']['bytes'])


def methods(raw):
    symbols = {
        'a99c464bc56f': ['ContentValueCell','AddressedContentModel','route_content','query_loss'],
        '19b0dfaf5652': ['BoundaryPopulation','ContinuousSpikingNetwork'],
        'afb86bca0d40': ['PopulationStep','Population'],
        'fb72ee7bd0c2': ['compile_policy','CompiledPolicy'],
        'c387cb9bbe52': ['DifferentiableRenewalCell','generator_from_physical'],
        '7533a9152bf5': ['BoundarySolution','FixedUpperModel'],
        '3e178bf9f2ee': ['synthetic_uniformization_action','require_execution_admission'],
        '76dc572cfdac': ['Session','Generations'],
        '1e4943cf5185': ['PhaseBridge','joint_terminal','initial_from_hidden'],
        'f7e2fb3f5cdd': ['ArrayAdjoint','BatchedPhaseVJP'],
        'c212e80938c1': ['InitialPhaseFunction','PhaseInitial'],
        '4aed4532ba0b': ['check']}
    for key in ('f9e31793437e','3cf040a9984a','2a1fffcc5ba8'):
        symbols[key] = ['FrozenSourceMigration','_SourceMigration']
    for key,required in symbols.items():
        tree = ast.parse(raw(key),filename='<source>')
        names = {n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
        check(set(required)<=names,'declarations')
    source_tree = ast.parse(raw('1e4943cf5185'),filename='<bridge>')
    patterns = ('TRAINABLE_BODY = ("bias_0", "U_1", "bias_1")',
                'external_inputs = np.zeros((steps, 1))',
                'self.network.run(external_inputs, body, initial_from_hidden(h))')
    nodes = {ast.dump(item) for item in ast.walk(source_tree) if isinstance(item,(ast.Assign,ast.Call))}
    for pattern in patterns:
        node = ast.parse(pattern).body[0]
        check(ast.dump(node if isinstance(node,ast.Assign) else node.value) in nodes,'initial bridge')
    for k in ('721377374','21462c4c7','8cf6e14ab'):
        check(load(raw(k))['numerical_execution_allowed'] is False,'N256 scope')
    check(raw('b1087feb4d').split(b'#[cfg(test)]')[0].strip()==raw('4ac8c43df4').strip(),
          'native propagation variants')
    check(load(raw('18f3a9a4033f'))['tests']==8,'fixed wall historical tests')
    # Recompute the algebra of the recorded RK4 sufficient condition independently.
    norm = 2*(F(9,4)-F(1,16)-F(10,9))
    slope = 2/norm
    field = F(1,3)+slope+F(313,100)
    alpha = F(51,1000)*F(22,5)
    rho = sum(F(9,40)**k/factorial(k) for k in (1,2,3,4))
    check(norm==F(155,72) and slope==F(144,155) and field<F(22,5)
          and alpha<F(9,40) and rho<F(13,50)<1,'RK4 profile arithmetic')
    return dict(python_sources=len(symbols),declarations=sum(map(len,symbols.values())),
                n256_nonexecuting_requests=3,scalar_checks_recorded=8,
                field_bound=str(field),alpha_bound=str(alpha),rk4_rho_bound=str(rho),
                simple_inverse_lipschitz_bound=str(1/(1-F(13,50))))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('objects',type=Path)
    p.add_argument('--write',action='store_true')
    args = p.parse_args()
    source = bind(args.objects)
    results = {fn.__name__:fn(source) for fn in (single,multi,matched,coordinates,ndu,retained,archives,methods)}
    if args.write:
        write(HERE/'findings.json',results)
    else:
        check(load((HERE/'findings.json').read_bytes())==results,'aggregate record')
    print('Verified archived comparisons, exact feasibility checks and paired scores')
