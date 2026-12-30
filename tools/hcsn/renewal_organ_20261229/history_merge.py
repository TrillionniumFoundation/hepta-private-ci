"""Recheck historical Git objects, staged static summaries and selected prior receipts.

No code from any candidate blob or repository module is loaded or executed.
Run with python3 -I -B, independently of project dependencies.
"""
import argparse
import ast
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys
import warnings

QUEUE='8366cfa2f89796c76138de663987989c722b312e29c2adf6e52a6d06860af1e1'
INDEX='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed'
SCRIPT='36e4a0deba798e1c77e2769afc96f1c4e2e0e62f70556d479310b45a281ec9b4'
INVENTORY='61a4894b000b115f607d6baa7ba1449a72de6fcc38948e5a5806b851bc45ab5c'
SYS='b35457af0e12795a562b39a7c3eec4d9e78e1ba1904b55f3f1f2817834b33f94'
FRAGMENT='9c68f5d4a27d2b8ae10f4b124dc8e00eafd0654f87ee927d73d867871ac7c051'
BUILD='23ffee5f2206d3c72856b2226faa0d1769946d9d'
ROLE='d7b79218cb4b24d44b64735fd7fc08d460d3d90c'
AUX=re.compile(r'(?:^|/)(?:test[^/]*|qualify[^/]*|verify[^/]*|.*(?:_test|_tests))\.py$|/tests?/',re.I)
OID=re.compile('[0-9a-f]{40}')
SIZES=('0.1B','0.5B','1B')
N=8702


def check(ok,detail):
    if not ok:
        raise ValueError(detail)


def sha(b):
    return sha256(b).hexdigest()


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(',',':')).encode()


def read(p,expected=None):
    b=p.read_bytes()
    if expected is not None:
        check(sha(b)==expected,'digest '+p.name)
    return json.loads(b)


def blob(cache,oid):
    check(OID.fullmatch(oid),'Git identifier')
    p=cache/oid
    check(not p.is_symlink() and p.is_file(),'missing object '+oid)
    b=p.read_bytes()
    check(sha1(b'blob %d\0'%len(b)+b).hexdigest()==oid,'Git mismatch '+oid)
    return b


def inventory(d,queue,index,system):
    baseline=read(d/'history_inventory.json',INVENTORY)
    s=baseline['summary']
    check(s['python_queue']['sha256']==QUEUE and s['non_system_canonical_jsonl_sha256']==INDEX,'index pins')
    q={b:(p,t) for p,b,_,t in queue}
    seen=set()
    classes=Counter()
    remaining=Counter()
    active=Counter()
    targets=Counter()
    py_tags={}
    py_tips=set()
    source_tips={}
    h=sha256()
    with index.open('rb') as f:
        for line in f:
            h.update(line)
            b,cat,origin,tags,refs=json.loads(line)
            check(b not in seen and b not in system,'aliased physical object')
            seen.add(b)
            classes[cat]+=1
            if cat=='python':
                path,tip=q[b]
                check(any(p==path and tip in heads for p,heads in refs),'unmatched Python locator')
                py_tags[b]=set(tags)
                py_tips.update(t for p,heads in refs if p.endswith('.py') for t in heads)
            else:
                remaining[cat]+=1
                if b in (BUILD,ROLE):
                    source_tips[b]=[t for p,heads in refs for t in heads]
                if cat=='machine_records':
                    loc=set(tags)
                    for tag in loc:
                        active[tag]+=1
                    tier=next((name for name,subset in (
                        ('device_or_cell_or_edit',{'device','cell','edit'}),
                        ('pft_or_theta_or_hia',{'pft','theta','hia'}),
                        ('modality',{'modality'})) if loc & subset),'unmarked')
                    targets[tier]+=1
    check(h.hexdigest()==INDEX,'index')
    classes['system']=len(system)
    check(classes==s['physical_categories'] and len(system)+len(seen)==44762,'category reconciliation')
    check(set(py_tags)==set(q) and set(q).isdisjoint(system),'Python coverage')
    check(set(source_tips)=={BUILD,ROLE},'historical receipt sources')
    return py_tags,dict(main=baseline['source']['main_commit'],tips=baseline['source']['tips'],
        historical=44762,python_path_tips=len(py_tips),system=len(system),python=len(q),
        combined_source_objects=len(q)+len(system),outside_source_lists=sum(remaining.values()),
        by_primary_category_outside=remaining,overlapping_machine_record_topics=active,
        ordered_machine_record_priority=targets,extra_record_tips=source_tips)


def systems(d,cache,index):
    r=read(d/'results/system_sources.json',SYS)
    check(sha((d/'system_sources_index.json').read_bytes())==r['index_sha256'] and
          sha((d/'system_sources.py').read_bytes())==r['script_sha256'],'system scanner')
    known=set(read(d/'results/tip_audit.json')['heads'])
    sizes,lines,counts=Counter(),Counter(),Counter()
    hia,raw={},sha256()
    for oid,refs in sorted(index.items()):
        exts={Path(path).suffix for path,tip,instances in refs}
        check(len(exts)==1 and all(tip in known and 0<n<=len(known)for path,tip,n in refs),'system reachability')
        ext=exts.pop()
        b=blob(cache,oid)
        raw.update(bytes.fromhex(oid)+sha256(b).digest())
        counts[ext]+=1
        sizes[ext]+=len(b)
        lines[ext]+=len(b.splitlines())
        if ext in ('.hepta','.hia','.hiaasm'):
            hia[oid]=sha(b)
    check(counts==r['counts'] and sizes==r['sizes'] and lines==r['lines'],'system byte and line totals')
    check(len(index)==r['unique']==695 and sum(map(len,index.values()))==r['path_objects'],'system cardinality')
    check(set(hia)==set(r['hia']) and r['compile_only'] and not r['production_admission'],'compile-only report')
    default={k for k,v in r['hia'].items() if 'object'in v and not v.get('test_exports')}
    custom={k for k,v in r['hia'].items() if 'object'in v and v.get('test_exports')}
    recovered=set(r['resolved'])
    check(recovered==set(hia)-default-custom and all('object'in v for v in r['resolved'].values()),'HIA resolution')
    check(len(default)==r['default_objects'] and len(custom)==r['test_objects'] and
          sum('core'in v for v in r['hia'].values())==r['parsed'],'HIA prior totals')
    q38=sha((d/'hia_q38.hepta').read_bytes())
    check(sorted(k for k,v in hia.items() if v==q38)==sorted(r['exact_q38']),'Q38 identity')
    return r,hia,dict(verified=len(index),bytes=sum(sizes.values()),lines=sum(lines.values()),counts=counts,
        path_object_pairs=r['path_objects'],sorted_raw_binding=raw.hexdigest(),prior_compiler_report=SYS,
        prior_parse=r['parsed'],hia_sources=len(hia),default=len(default),test_exports=len(custom),
        alternate_recipes=len(recovered),q38_matches=r['exact_q38'],compiled_or_run_here=False)


def recount(tree):
    # Same traversal boundary as history_python.py, with a separate stack implementation.
    structurals=Counter()
    pending=[tree]
    while pending:
        v=pending.pop()
        if isinstance(v,(ast.FunctionDef,ast.AsyncFunctionDef)):
            structurals['function_defs']+=1
            pending.extend(v.body)
        elif isinstance(v,ast.ClassDef):
            structurals['class_defs']+=1
            pending.extend(v.body)
        elif isinstance(v,ast.Lambda):
            structurals['lambda_defs']+=1
            pending.append(v.body)
        elif isinstance(v,ast.AnnAssign) and v.value is None:
            continue
        else:
            if isinstance(v,ast.Call):
                structurals['call_sites']+=1
            pending.extend(ast.iter_child_nodes(v))
    return structurals


def merge(d,cache,stage_dir,queue,py_tags):
    paths=[d/'history_python_1200.json']+list(stage_dir.glob('stage_*.json'))
    stages=sorted(((read(p),p) for p in paths),key=lambda pair:pair[0]['first_row'])
    check(sha((d/'history_python.py').read_bytes())==SCRIPT,'Python scanner')
    cursor=1
    overall=Counter()
    no_tags=Counter()
    all_tags=Counter()
    aux_tags=Counter()
    co=Counter()
    edges=[]
    fails=[]
    parts=[]
    bindings=sha256()
    for stage,path in stages:
        begin,end=stage['first_row'],stage['last_row']
        check(stage['schema']==1 and stage['queue_sha256']==QUEUE and stage['queue_size']==N and
              stage['script_sha256']==SCRIPT and stage['controls']==7,'stage source '+path.name)
        check(begin==cursor and begin<=end<=N and stage['rows']==end-begin+1,'gap or overlap')
        rows=queue[begin-1:end]
        check(sha(pack(rows))==stage['slice_canonical_sha256'] and len(set(t for _,_,_,t in rows))==
              stage['representative_tips'],'slice')
        vocab=stage['tag_names_zero_based']
        check(vocab==sorted(set(vocab)),'vocabulary')
        errors=stage['ast_errors_rank_class_line']
        emap={j:(kind,line) for j,kind,line in errors}
        first=stage['first_witness_rank_tag_line']
        witness=dict(first)
        check(len(emap)==len(errors) and len(witness)==len(first) and not set(witness)&set(emap) and
              set(witness)|set(emap)==set(range(begin,end+1)),'per-row accounting')
        raw=sha256()
        count=Counter()
        tags=Counter()
        atags=Counter()
        pairs=Counter()
        edge_map=dict(stage['local_edges_rank_caller_call_callee'])
        check(set(edge_map)<=set(witness),'call edge witnesses')
        for i,(filename,oid,_,tip) in enumerate(rows,begin):
            b=blob(cache,oid)
            entry=bytes.fromhex(oid)+sha256(b).digest()
            raw.update(entry)
            bindings.update(entry)
            count['git_verified']+=1
            count['bytes']+=len(b)
            try:
                txt=b.decode('utf-8-sig')
                with warnings.catch_warnings(record=True) as notices:
                    warnings.simplefilter('always')
                    tree=ast.parse(txt,filename='<candidate>')
                    count['parser_warnings']+=len(notices)
                count.update(recount(tree))
            except (SyntaxError,ValueError,UnicodeError,RecursionError) as exc:
                check(emap.get(i)==(type(exc).__name__,getattr(exc,'lineno',None)),'exception mismatch '+str(i))
                continue
            check(i in witness,'newly parseable candidate')
            count['ast_reviewed']+=1
            max_line=len(txt.splitlines())
            cues=witness[i]
            check(len(cues)==len(dict(cues)) and all(0<=j<len(vocab) and 1<=ln<=max_line
                  for j,ln in cues),'invalid tag reference')
            labels={vocab[j] for j,ln in cues}
            tags.update(labels)
            if not py_tags[oid]:
                no_tags.update(labels)
            if AUX.search(filename):
                count['test_qualification_path']+=1
                atags.update(labels)
            for k in stage['cooccurring_in_same_blob']:
                pairs[k]+=int(set(k.split(' & '))<=labels)
            if i in edge_map:
                defs={n.lineno for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
                calls={n.lineno for n in ast.walk(tree) if isinstance(n,ast.Call)}
                check(all(a in defs and b in calls and c in defs for a,b,c in edge_map[i]),'call locations')
        check(raw.hexdigest()==stage['raw_binding_sha256'],'raw binding')
        totals=stage['totals']
        for k in ('bytes','git_verified','ast_reviewed','function_defs','class_defs','lambda_defs',
                  'call_sites','parser_warnings','test_qualification_path'):
            check(count[k]==totals.get(k,0),'independent recount '+k)
        check(tags==stage['objects_by_tag'] and atags==stage['aux_path_objects_by_tag']
              and pairs==stage['cooccurring_in_same_blob'],'stage tags')
        check(totals['local_distinct_edges']<=totals['local_matched_call_sites']<=totals['call_sites'],'edge bounds')
        overall.update(totals)
        all_tags.update(tags)
        aux_tags.update(atags)
        co.update(pairs)
        edges.extend(stage['local_edges_rank_caller_call_callee'])
        fails.extend(errors)
        parts.append(dict(first=begin,last=end,stage_sha256=sha(path.read_bytes()),parser=stage['python'],
                          raw_binding=raw.hexdigest(),errors=len(errors)))
        cursor=end+1
    check(cursor==N+1 and overall['git_verified']==N==overall['ast_reviewed']+len(fails),'unfinished queue')
    return dict(parts=parts,totals=overall,tags=all_tags,auxiliary=aux_tags,cooccurrence=co,
        no_path_marker_tags=no_tags,local_edges=edges,exceptions=fails,
        whole_queue_raw_binding_sha256=bindings.hexdigest(),
        representative_paths=len(set(v[0]for v in queue)),representative_tips=len(set(v[3]for v in queue)))


def exceptions(d,cache,q,errors):
    def get(i):
        return blob(cache,q[i-1][1])
    er={i:(name,line) for i,name,line in errors}
    check(er[3792]==('IndentationError',1) and er[5608]==('SyntaxError',85),'known failures')
    fragment=read(d/'results/history_fragment.json',FRAGMENT)
    check(fragment['golden_exact'] and fragment['ast_equal'] and not fragment['executed']
          and fragment['reconstructed']==sha(get(3848)),'fragment reference')
    for j in (3713,3792,3793,3899,3848):
        p,oid,_,t=q[j-1]
        check(fragment['sources'].get(p)==oid and fragment['tip']==t,'fragment path')
    lines=get(5608).splitlines(True)
    check(lines[84].endswith(b']))))\n'),'syntax failure context')
    lines[84]=lines[84][:-2]+b'\n'
    candidate=b''.join(lines)
    def bodies(b):
        return {n.name:ast.dump(n)for n in ast.walk(ast.parse(b.decode('utf8')))if isinstance(n,ast.FunctionDef)}
    left,right=bodies(candidate),bodies(get(5446))
    check(q[5607][3]==q[5445][3] and set(left)==set(right),'comparison source')
    return dict(fragment_rank=3792,prior_fragment_reconstruction=FRAGMENT,reference_rank=3848,
        failed_rank=5608,shadow_sha256=sha(candidate),shadow_comparator_rank=5446,
        same_function_ast=sorted(k for k in left if left[k]==right[k]),
        different_function_ast=sorted(k for k in left if left[k]!=right[k]),
        other_exceptions=[i for i in er if i not in (3792,5608)],original_errors_preserved=True)


def historical_receipts(cache,system,r,hia):
    v=json.loads(blob(cache,BUILD))
    build=v['build']
    source=r['resolved']['6644726f48163cc49ebfb03c1ae8c57620cfc6b5']
    check(build['object_sha256']==source['object'] and v['core_sha256']==source['core']
          and build['status']=='native_emitted_not_executed','closure build')
    u=json.loads(blob(cache,ROLE))
    matches={}
    for name in ('conditional_retry','ordered_counts','role_vectors'):
        (k,)=[k for k in hia if any(p.endswith('hcsn_rolehia_20261229/'+name+'.hepta') for p,t,n in system[k])]
        saved=u['hia'][name]
        check(saved['source_sha256']==hia[k] and saved['core_sha256']==r['hia'][k]['core'],'HIA receipt source')
        matches[name]=dict(git=k,same_source_and_core=True,
            same_named_implementation_digest=saved['implementation_sha256']==r['hia'][k]['compiler'])
    by=u['replay']['by_size']
    check(set(by)==set(SIZES),'replay sizes')
    check(all(z['inputs_sha256']==u['input_origin']['input_sha256'] and
              len(z['choices'])==z['events']==u['input_origin']['events'] for z in by.values()),'input identity')
    values=[v['choices'] for v in by.values()]
    role_changes={key:{s:row['roles'][s]['changed_words'] for s in ('ActionProposal','Decision','Router')}
                  for key,row in u['replay']['comparison'].items()}
    return dict(build_oid=BUILD,closure_matched_object=source['object'],prior_status=build['status'],
        role_oid=ROLE,roles=matches,measured_ordered_outcomes=u['input_origin']['observed_ordered_outcomes'],
        events=u['input_origin']['events'],unique_choice_sequences=len(set(map(tuple,values))),
        nonzero_choices=[sum(v!=0 for v in a)for a in values],role_changes=role_changes,
        archive_offers=[by[x]['conditional']['archive_offers'] for x in SIZES])


def terminal_contrast(pred,correct):
    n=len(pred['patched'])
    check(all(len(v)==n for v in pred.values()) and pred['reset']==pred['old_terminal'] and
          pred['patched']==pred['literal']==pred['skip23'],'terminal arrays')
    check(correct['patched']==correct['literal']==correct['skip23'] and correct['reset']==correct['old_terminal'],
          'terminal scores')
    patterns=Counter()
    for values in zip(*(pred[k]for k in ('patched','reset','no_boundary','no_ready'))):
        patterns[''.join(str(values.index(x)) for x in values)]+=1
    # Four arms P,R,B,N. One N-only improvement forces the truth on the 0111 row.
    check(set(patterns)=={'0000','0110','0020','0120','0111'} and
          patterns['0111']==correct['no_ready']-correct['patched']==1,'terminal grouping')
    A,B,C,D=(patterns[s]for s in ('0000','0110','0020','0120'))
    hp,hr,hb=(correct[k]for k in ('patched','reset','no_boundary'))
    feasible=set()
    # Correctness counts per equality class. Spare rows can always have an unrelated truth.
    for x in range(A+1):
        for c in range(C+1):
            for z in range(D+1):
                y=hp-x-c-z
                if not 0<=y<=B:
                    continue
                q,t=hr-1-x-c,hb-1-x
                shared=min(B-y,q,t)
                if shared<0:
                    continue
                other=min(C-c,t-shared)
                if z+(q-shared)+(t-shared-other)<=D:
                    feasible.add((1+q,1+t))
    check(feasible,'inconsistent terminal aggregates')
    pairs={}
    for j,name in enumerate(('reset','no_boundary')):
        delta=hp-correct[name]
        lo,hi=min(v[j]for v in feasible),max(v[j]for v in feasible)
        pairs[name]=dict(net=delta,loss_bounds=[lo,hi],win_bounds=[lo+delta,hi+delta])
    return dict(correct=correct,pattern_counts=patterns,feasible_loss_pairs=len(feasible),
        differences={k:sum(a!=b for a,b in zip(v,pred['patched']))for k,v in pred.items()},
        aggregate_feasible_intervals=pairs,labels_read=False)


def measures(d):
    refs={}
    def result(s):
        path=d/'results'/(s+'.json')
        b=path.read_bytes()
        refs[s]=sha(b)
        return json.loads(b)
    t=result('terminal')
    p=result('terminal_predictions')
    check(t['predictions_sha256']==refs['terminal_predictions'] and t['n']==len(p['patched']),'terminal labels')
    contrast=terminal_contrast(p,t['correct'])
    sizes={}
    for s in SIZES:
        tr=result('terminal-'+s)
        ed=result('edit-'+s)
        dense=result('dense-'+s)
        check(tr['preset_manifest_sha256']==ed['parent_sha256']==dense['manifest_sha256'],'scale parent')
        check(tr['prediction_sha256']==sha(bytes(p['patched'])) and tr['correct']==t['correct']['patched'],
              'terminal scale predictions')
        scores=ed['scores']
        check(scores['child']['pred_sha256']==scores['bypass']['pred_sha256'] and ed['vs_bypass']['changed']==0,
              'spatial bypass')
        check(scores['child']['correct']-scores['parent']['correct']==ed['vs_parent']['won']-ed['vs_parent']['lost'],
              'spatial gains')
        sizes[s]=dict(terminal_correct=tr['correct'],active=tr['active'],terminal_tensors=tr['tensors_read'],
            digits_n=scores['parent']['n'],correct={k:v['correct'] for k,v in scores.items()},
            bypass_differences=ed['vs_bypass']['changed'])
    image=result('transfer')
    scores=image['scores']
    check(scores['child_dense']['pred_sha256']==scores['spatial_control']['pred_sha256'] and
          image['different_from_spatial_control']==0,'image transfer')
    transfers={}
    for name in ('snips','clinc'):
        o=result('transfer_'+name)
        result('seal_'+name)
        check(o['seal']==refs['seal_'+name],'sealed transfer')
        for group,v in o['groups'].items():
            if not group.endswith('no_archive_overlap'):
                continue
            arm=v['adapted'] if 'adapted' in v else v['v3']
            row={k:sum(a[k]for a in arm['classes'].values())for k in ('n','initial','edited','wins','losses','net')}
            check(all(arm[k]==u for k,u in row.items()) and row['net']==row['wins']-row['losses']==
                  row['edited']-row['initial'],'class rollup')
            transfers[name+'_'+group]=row
    f=result('feedback_bound')
    check(sha((d/'weights/feedback_split_weights.json').read_bytes())==f['split_weights_sha256'],'split weights')
    feedback={}
    for k in ('primary','grow_pre'):
        m=f['64']['arms'][k]
        check(m['online']['net']==m['online']['wins']-m['online']['losses']==
              m['online']['edited']-m['online']['initial'] and
              m['old_loss']==sum(row[f['step_columns'].index('old_loss')]for row in m['steps']),'feedback stages')
        feedback[k]=dict(old_loss=m['old_loss'],pre_to_post_loss=m['pre_to_post_loss'],
            online=m['online'],guards=m['final_guards'])
    return dict(receipt_sha256=refs,terminal=contrast,scales=sizes,
        transfer_image=dict(n=image['n'],distinct_from_spatial=image['different_from_spatial_control'],
            correct={k:v['correct'] for k,v in scores.items()}),previous_version_transfer=transfers,
        exploratory_feedback=feedback,retrained_or_inferred_here=False)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('queue',type=Path)
    ap.add_argument('cache',type=Path)
    ap.add_argument('index_jsonl',type=Path)
    ap.add_argument('output',type=Path)
    ap.add_argument('--base',type=Path,default=Path(__file__).resolve().parent)
    ap.add_argument('--stages',type=Path)
    a=ap.parse_args()
    d=a.base
    q=read(a.queue,QUEUE)
    check(len(q)==N==len({v[1]for v in q}),'queue')
    system=read(d/'system_sources_index.json')
    tags,scope=inventory(d,q,a.index_jsonl,system)
    r,hia,system_report=systems(d,a.cache,system)
    upstream=historical_receipts(a.cache,system,r,hia)
    scores=measures(d)
    py=merge(d,a.cache,a.stages or d/'results',q,tags)
    issues=exceptions(d,a.cache,q,py['exceptions'])
    scope['combined_verified_bytes']=system_report['bytes']+py['totals']['bytes']
    out=dict(schema=1,python=sys.version.split()[0],script=sha(Path(__file__).read_bytes()),
        queue=QUEUE,index=INDEX,stage_scanner=SCRIPT,history_inventory=INVENTORY,scope=scope,
        python_sources=py,system_sources=system_report,syntax_context=issues,prior_historical_receipts=upstream,
        current_project_receipts=scores,executed_historical_code=False,connected_to_device=False)
    a.output.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
    print(json.dumps(dict(verified=scope['combined_source_objects'],bytes=scope['combined_verified_bytes'],
          ast=py['totals']['ast_reviewed'],errors=py['exceptions'],other=scope['outside_source_lists'])))


if __name__=='__main__':
    main()
