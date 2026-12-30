"""Read only JSON/JSONL objects in a content-addressed HCSN manifest.

No model code, shell commands, embedded instructions, paths in results or
pickles are evaluated. Output is aggregate only. Input is a JSON array
of [repo relative path, Git blob SHA1, byte size], and a flat cache named
by SHA1. A partial audit must be requested explicitly.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha1,sha256
from pathlib import Path, PurePosixPath
import argparse
import json
import math
import re

HEAD='b5b4cf1'
PIN='ab46a79c50116b4cc3654343c5b046a8baa2b99d2e87d7b869b672b13877e4c9'
HEX40=re.compile('[0-9a-f]{40}')
HEX64=re.compile('[0-9a-f]{64}')
FLAGS=('completed','passed','all_phases_succeeded','qualification_passed','integrity_passed',
       'review_passed','scientific_training_started','source_unchanged_after','timed_out',
       'cancelled','all_blockers_closed','all_scientific_blockers_closed','production_qualified',
       'production_activation','adopted','full_investment_gate','full_cost_adoption')
POS={'success','succeeded','completed','complete','passed','fulfilled'}
NEG={'failed','error','failure','startup_failed','cancelled','timed_out','rejected'}
SOURCE_KEYS={'source_sha256','snapshot_sha256','scientific_source_sha256','own_source_sha256'}
def require(value,what):
    if not value:
        raise ValueError(what)

def digest(raw):
    return sha256(raw).hexdigest()

def shape(v):
    if v is True:return 'true'
    if v is False:return 'false'
    if v is None:return 'null'
    return 'non_boolean'

def num(v):
    return type(v) in (int,float)

def close(a,b):
    return num(a) and num(b) and math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-12)

def walk(x):
    if type(x) is dict:
        yield x
        for v in x.values():
            yield from walk(v)
    elif type(x) is list:
        for v in x:
            yield from walk(v)

def strict(raw):
    def pairs(p):
        obj=dict(p)
        require(len(obj)==len(p),'duplicate_key')
        return obj
    def finite(v):
        x=float(v)
        require(math.isfinite(x),'nonfinite')
        return x
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=finite,parse_float=finite)

def manifest(p):
    raw=p.read_bytes()
    rows=sorted(strict(raw))
    normalized=json.dumps(rows,separators=(',',':'),ensure_ascii=False).encode('utf8')
    require(digest(normalized)==PIN,'expected frozen manifest')
    require(len(rows)==2625 and len({k for k,s,n in rows})==len(rows),'manifest coverage')
    groups={}
    paths=Counter()
    for path,s,n in rows:
        suffix=PurePosixPath(path).suffix.lower()
        if suffix not in ('.json','.jsonl'):continue
        require(HEX40.fullmatch(s) and type(n) is int and n>=0,'manifest entry')
        count=groups.setdefault(s,[suffix,n,0])
        require(count[:2]==[suffix,n],'ambiguous manifest entry')
        count[2]+=1
        paths[suffix]+=1
    return groups,dict(all_paths=len(rows),json_family_paths=sum(paths.values()),
        paths_by_format=dict(paths),unique_by_format=dict(Counter(v[0] for v in groups.values())),
        unique_blobs=len(groups),duplicate_path_excess=sum(paths.values())-len(groups),
        duplicate_blob_groups=sum(n>1 for _,_,n in groups.values()),
        largest_path_multiplicity=max(n for _,_,n in groups.values()),
        expected_unique_bytes=sum(z for _,z,_ in groups.values()))

def load(groups,cache,summary,partial):
    stats=Counter()
    docs={}
    canonicals=Counter()
    all_hashes=set()
    git_to_raw={}
    invalid=Counter()
    for s,(fmt,size,multiplicity) in groups.items():
        loc=cache/s
        if not loc.is_file() or loc.is_symlink():
            stats['missing_or_not_regular']+=1
            continue
        b=loc.read_bytes()
        if len(b)!=size or sha1(b'blob '+str(size).encode()+b'\0'+b).hexdigest()!=s:
            stats['size_or_digest_mismatch']+=1
            continue
        stats['verified_paths']+=multiplicity
        stats['verified_bytes']+=size
        stats['verified_blobs']+=1
        identity=digest(b)
        all_hashes.add(identity)
        git_to_raw[s]=identity
        try:
            text=b.decode('utf-8-sig')
            if fmt=='.jsonl':
                lines=text.splitlines()
                stats['jsonl_blank_lines']+=sum(not t.strip() for t in lines)
                values=[strict(t) for t in lines if t.strip()]
                stats['jsonl_records']+=len(values)
                stats['jsonl_files']+=1
            else:
                values=[strict(text)]
                stats['json_files']+=1
        except json.JSONDecodeError as exc:
            invalid['syntax_at_start' if exc.pos==0 else
                    'syntax_at_end' if exc.pos==len(exc.doc) else 'syntax_inside']+=1
            continue
        except UnicodeError:
            invalid['encoding']+=1
            continue
        except (ValueError,RecursionError) as exc:
            kind=str(exc)
            invalid[kind if kind in ('duplicate_key','nonfinite') else 'syntax_or_depth']+=1
            continue
        stats['parsed_blobs']+=1
        docs[identity]=values
        for item in values:
            canonical=json.dumps(item,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
            canonicals[digest(canonical)]+=1
            stats['records']+=1
            stats['root_'+('object' if type(item) is dict else
                           'array' if type(item) is list else 'scalar')]+=1
    complete=stats['verified_blobs']==len(groups)
    print('verified',stats['verified_blobs'],'of',len(groups),'strict parsed',stats['parsed_blobs'],
          'invalid',dict(invalid),flush=True)
    if not partial:
        require(complete,'not all JSON blobs verified, retry when cache fills or use --partial')
    summary.update(complete_byte_coverage=complete,
                    complete_strict_parse=stats['parsed_blobs']==len(groups),
                    missing_blobs=stats['missing_or_not_regular'],
                    invalid_blob_count=stats['size_or_digest_mismatch'],
                    parse_errors=dict(invalid),counts=dict(stats),
                    canonical_record_excess=sum(n-1 for n in canonicals.values()),
                    canonical_record_groups_repeated=sum(n>1 for n in canonicals.values()),
                    inventory_digest=digest('\n'.join(sorted(all_hashes)).encode()))
    return docs,all_hashes,git_to_raw

def structural(docs,all_hashes):
    roots=Counter()
    flags=defaultdict(Counter)
    bool_seen=defaultdict(set)
    cohorts=defaultdict(list)
    direct=Counter()
    sha_values=Counter()
    links=set()
    commits=set()
    schema_counts=Counter()
    coverage=Counter()
    for identity,values in docs.items():
        for r in values:
            if type(r) is not dict:continue
            roots['objects']+=1
            if type(r.get('schema')) is str:
                roots['schema_string']+=1
                schema_counts[r['schema']]+=1
            ec=r.get('exit_code')
            if 'exit_code' in r:
                roots['exit_zero' if type(ec) is int and ec==0 else
                      'exit_nonzero' if type(ec) is int else 'exit_not_integer']+=1
            raw_status=r.get('status')
            status=raw_status.lower().strip() if type(raw_status) is str else ''
            if 'status' in r:
                roots['status_positive' if status in POS else 'status_negative' if status in NEG
                      else 'status_other']+=1
            for key in FLAGS:
                if key in r:
                    flags[key][shape(r[key])]+=1
            q=r.get('qualification')
            if type(q) is dict and 'passed' in q:
                flags['qualification.passed'][shape(q['passed'])]+=1
            if type(r.get('results')) is dict:
                for k in ('completed','qualification_passed'):
                    if k in r['results']:
                        flags['results.'+k][shape(r['results'][k])]+=1
            for k in ('error','errors','failures'):
                if k in r and bool(r[k]):
                    roots['nonempty_'+k+'_field']+=1
            for key in ('request_id','job_id'):
                v=r.get(key)
                if type(v) in (int,str) and v:
                    cohorts[(key,v)].append((status,r.get('passed')))
            if status in ('passed','failed') and type(r.get('passed')) is bool:
                direct['literal_status_pass_pairs']+=1
                direct['literal_status_pass_opposites']+=int((status=='passed')!=r['passed'])
            if type(ec) is int and type(r.get('passed')) is bool:
                direct['exit_and_pass_pairs']+=1
                direct['exit_zero_but_pass_false']+=int(ec==0 and not r['passed'])
                direct['exit_nonzero_but_pass_true']+=int(ec!=0 and r['passed'])
            if 'check_count' in r and type(r['check_count']) is int and type(r.get('checks')) is list:
                direct['check_count_pairs']+=1
                direct['check_count_mismatches']+=int(r['check_count']!=len(r['checks']))
            if all(type(r.get(k)) is int for k in ('records','passed_records','failed_records')):
                direct['record_sum_pairs']+=1
                direct['record_sum_mismatches']+=int(r['records']!=r['passed_records']+r['failed_records'])
            if type(q) is dict and type(q.get('passed')) is bool:
                for k,sub in (('root',r),('results',r.get('results'))):
                    if type(sub) is dict and type(sub.get('qualification_passed')) is bool:
                        direct[k+'_qualification_pairs']+=1
                        direct[k+'_qualification_mismatches']+=int(sub['qualification_passed']!=q['passed'])
            if r.get('passed') is True and r.get('all_blockers_closed') is False:
                direct['pass_true_and_blockers_not_closed']+=1
            if r.get('passed') is True and r.get('production_activation') is False:
                direct['pass_true_and_production_inactive']+=1
            if r.get('integrity_passed') is True and any(r.get(k) is False for k in
                    ('original_gradient_gate_passed','original_gate_passed','followup_gate_passed')):
                direct['integrity_true_and_science_gate_false']+=1
            if r.get('completed') is True and r.get('passed') is False:
                direct['completed_true_and_pass_false']+=1
            if any(type(v) is str and HEX40.fullmatch(v) for k,v in r.items()
                   if k in ('source_commit','base_commit','head_commit')):
                roots['has_commit_identifier']+=1
                commits.update(v for k,v in r.items()
                               if k in ('source_commit','base_commit','head_commit') and
                               type(v) is str and HEX40.fullmatch(v))
            if any((type(r.get(k)) is str and HEX64.fullmatch(r[k])) or
                   (type(r.get(k)) is dict and any(type(v) is str and HEX64.fullmatch(v)
                                                   for v in r[k].values())) for k in SOURCE_KEYS):
                roots['has_source_or_snapshot_digest']+=1
        # Each link is a literal SHA256 field, never a guessed local path.
        for item in values:
            for node in walk(item):
                for k,v in node.items():
                    if k in FLAGS and type(v) is bool:
                        bool_seen[(k,v)].add(identity)
                    if k!='sha256' and not k.endswith('_sha256'):continue
                    if type(v) is not str or not HEX64.fullmatch(v):continue
                    sha_values[v]+=1
                    if v in all_hashes and v!=identity:
                        links.add((identity,v))
    for (kind,_),rows in cohorts.items():
        coverage[kind+'_distinct']+=1
        if len(rows)>1:
            coverage[kind+'_repeated']+=1
            coverage[kind+'_positive_and_negative_status']+=int(
                any(k in POS for k,v in rows) and any(k in NEG for k,v in rows))
            coverage[kind+'_true_and_false_pass']+=int(
                any(v is True for k,v in rows) and any(v is False for k,v in rows))
    cross={k:dict(any_true=len(bool_seen[k,True]),any_false=len(bool_seen[k,False]),
                  both=len(bool_seen[k,True]&bool_seen[k,False])) for k in FLAGS}
    return dict(roots=dict(roots),root_flags=dict(flags),blob_flags_any_depth=cross,
                semantic_pairs=dict(direct),repeated_ids=dict(coverage),
                distinct_schema_labels=len(schema_counts),distinct_commit_identifiers=len(commits),
                sha256_references=dict(occurrences=sum(sha_values.values()),distinct=len(sha_values),
                    resolved_to_json=len(set(sha_values)&all_hashes),
                    unresolved_in_json_only=len(set(sha_values)-all_hashes),
                    cross_blob_edges=len(links),referencing_blobs=len({a for a,b in links}),
                    referenced_blobs=len({b for a,b in links})))

def named_links(index,docs,by_git):
    # Compare literal paths against manifest keys, never open any path from a record.
    indexed={p:(s,z,by_git[s]) for p,s,z in strict(index.read_bytes())
             if s in by_git and PurePosixPath(p).suffix.lower() in ('.json','.jsonl')}
    counts=defaultdict(Counter)
    by_raw=set(by_git.values())
    pair_counts=Counter()
    sources=set()
    targets=set()
    disagreeing=set()
    discrepancies=set()
    declared_revision=Counter()
    for owner,values in docs.items():
        for item in values:
            for v in walk(item):
                name=v.get('path')
                if type(name) is not str or name not in indexed:continue
                git,size,sha=indexed[name]
                matches={}
                for field,want in (('sha256',sha),('git_blob',git),('blob_sha',git),
                                   ('size',size),('bytes',size)):
                    if field not in v:continue
                    actual=v[field]
                    if type(actual)!=type(want):
                        counts[field]['nonmatching_type']+=1
                        continue
                    matches[field]=(actual==want)
                    counts[field]['equal' if actual==want else 'different']+=1
                if not matches:continue
                sources.add(owner)
                targets.add(name)
                pair_counts['path_occurrences']+=1
                if not all(matches.values()):
                    pair_counts['any_difference']+=1
                    disagreeing.add(owner)
                    discrepancies.add(name)
                    has_commit=item.get('commit') if type(item) is dict else None
                    declared_revision['other_commit_in_root' if type(has_commit) is str and
                            HEX40.fullmatch(has_commit) and not has_commit.startswith(HEAD)
                            else 'not_bound_to_other_root_commit']+=1
                    if matches.get('sha256') is False:
                        pair_counts['other_available_json_sha256']+=int(v['sha256'] in by_raw)
                    if matches.get('sha256') is False and matches.get('bytes') is False:
                        pair_counts['both_sha256_and_bytes_differ']+=1
                    if matches.get('sha256') is False and matches.get('git_blob') is False:
                        pair_counts['both_sha256_and_git_blob_differ']+=1
    return dict(fields=dict(counts),path_occurrences=dict(pair_counts),
        referenced_paths=len(targets),referencing_blobs=len(sources),
        paths_with_discrepancy=len(discrepancies),blobs_with_discrepancy=len(disagreeing),
        root_commit_context=dict(declared_revision),
        scope='literal path against current JSON snapshot, no historical revision lookup')

def one_candidate(objects,keys):
    hits=[obj for obj in objects.values() if set(keys)<=obj.keys()]
    require(len(hits)==1,'not a unique structural witness')
    return hits[0]

def finite_difference(objects):
    # The summary is selected by record structure. Only its byte-digest
    # references are used to resolve the original and follow-up measurements.
    receipt=one_candidate(objects,['original_result_sha256','followup_result_sha256',
                                  'worst_cell_operands_recomputed','integrity_passed'])
    keys=('original_result_sha256','followup_result_sha256')
    require(all(receipt[k] in objects for k in keys),'missing retained measurements')
    old,new=(objects[receipt[k]] for k in keys)
    prior=one_candidate(objects,['original_gradient_gate_passed','unstable_records','inputs',
                                 'integrity_passed'])
    require(receipt[keys[0]] in prior['inputs'].values(),'original cross-link')
    require(receipt['integrity_passed'] is True and prior['integrity_passed'] is True,'integrity flags')
    require(all(old['protocol'][k]==new['protocol'][k] for k in
                ('meshes','profiles','primal_absolute_tolerance','whole_array_scaled_fd_tolerance')),
            'protocol control')
    def cell(v):
        return (v['profile'],v['dx'],v['dt'])
    require({cell(v):v['config'] for v in old['cases']}==
            {cell(v):v['config'] for v in new['cases']},'same six cases')
    def score(doc,saved,followup):
        spec=doc['protocol']
        threshold=spec['whole_array_scaled_fd_tolerance']
        require(threshold>0,'gradient tolerance')
        cases={cell(v) for v in doc['cases']}
        coords={r['parameter'] for r in doc['records']}
        steps=spec['fd_steps']
        expected={(k,c,h) for k in cases for c in coords for h in steps}
        seen=set()
        errors=[]
        stable_error=[]
        passing_coords=set()
        failures=set()
        nscalar=0
        stable=0
        switched_and_failed=0
        by_step={h:Counter() for h in steps}
        for r in doc['records']:
            h=r['step']
            cid=(cell(r),r['parameter'],h)
            require(cid in expected and cid not in seen and h>0,'coverage')
            seen.add(cid)
            changes=r['branch_changes_plus_minus']
            require(len(changes)==2 and all(set(v)=={'left','right'} and
                        all(type(n) is int and n>=0 for n in v.values()) for v in changes),
                    'branch change counters')
            fixed=not any(any(v.values()) for v in changes)
            require(r['stable'] is fixed,'stability flag')
            if followup:
                w=r['witness']
                require(math.prod(r['shape'])==r['scalar_checks'] and
                    len(w['location'])==len(r['shape']) and
                    all(0<=i<j for i,j in zip(w['location'],r['shape'])),'shape and coordinates')
                fd=(w['plus']-w['minus'])/(2*h)
                tangent=w['tangent']
                require(fd==w['central_difference'] and max(abs(fd),abs(tangent))<=1,
                        'central quotient and unit-scale witness')
                error=abs(fd-tangent)
                require(error==w['maximum_scaled_error'],'saved error witness')
            else:
                error=r['maximum_scaled_error']
            require(num(error) and error>=0 and math.isfinite(error),'numeric error')
            passes=(error<=threshold)
            require(r['passed'] is passes,'record classification')
            errors.append(error)
            nscalar+=r['scalar_checks']
            stable+=int(fixed)
            by_step[h]['records']+=1
            by_step[h]['passed']+=int(passes)
            by_step[h]['failed']+=int(not passes)
            by_step[h]['branch_change']+=int(not fixed)
            if fixed:
                stable_error.append(error)
                if passes:passing_coords.add(r['parameter'])
            if not passes:
                failures.add(cid)
                switched_and_failed+=int(not fixed)
        require(seen==expected and len(seen)==saved['records'] and
                stable==saved['stable_records'] and nscalar==saved['scalar_checks'] and
                len(failures)==saved['failed_records'] and len(seen)-len(failures)==saved['passed_records'],
                'summary totals')
        primal=max(v['primal_maximum_absolute_error'] for v in doc['cases'])
        require(primal<=spec['primal_absolute_tolerance'],'primal parity')
        maximum_key='maximum_witness_scaled_error' if followup else 'maximum_scaled_error'
        require(close(max(errors),saved[maximum_key]),'maximum error link')
        require(doc['passed'] is (not failures) and
                saved['followup_gate_passed' if followup else 'original_gradient_gate_passed']
                    is (not failures),'overall gate')
        return (dict(cases=len(cases),coordinates=len(coords),coordinates_with_stable_pass=len(passing_coords),
              records=len(seen),scalar_positions=nscalar,witness_operands_recomputed=len(seen) if followup else 0,
              per_step=[dict(step=h,**by_step[h]) for h in sorted(by_step,reverse=True)],
              stable_count=stable,failed=len(failures),failed_with_branch_change=switched_and_failed,
              maximum_scaled_error=max(errors),stable_maximum_error=max(stable_error),tolerance=threshold,
              worst_over_tolerance=max(errors)/threshold,primal_max_error=primal,
              primal_tolerance=spec['primal_absolute_tolerance'],gate_passed=not failures),
              {(k,c) for k,c,h in failures})
    left,bad1=score(old,prior,False)
    right,bad2=score(new,receipt,True)
    require(receipt['original_gate_passed']==left['gate_passed'] and
            receipt['worst_cell_operands_recomputed']==right['witness_operands_recomputed'],
            'follow-up linkage')
    return dict(byte_links_checked=3,integrity_flags_true=2,unchanged_cases_and_tolerances=True,
                original=left,followup=right,
                failed_case_coordinate_pairs=dict(original=len(bad1),followup=len(bad2),
                      shared=len(bad1&bad2),new=len(bad2-bad1)),
                worst_ratio_original_over_followup=left['maximum_scaled_error']/right['maximum_scaled_error'],
                scope='stored maxima and followup witnesses, no full-array or model reconstruction')

def costs(objects):
    x=one_candidate(objects,['actual_timed_actor_cpu_with_preparation','full_investment_gate',
                             'r19_recorded_cpu_lower_bound','nonoverlapping_r19_measured_phases'])
    v=x['actual_timed_actor_cpu_with_preparation']
    cpu=math.fsum(p['cpu_seconds'] for p in x['nonoverlapping_r19_measured_phases'])
    prior=x['r18_historical_recorded_investment_cpu_seconds']
    saving=v['baseline']-v['r19']
    require(close(cpu,x['r19_recorded_cpu_lower_bound']) and
            close(prior+cpu,x['prior_plus_r19_recorded_cpu_lower_bound']) and
            close(saving,x['actual_six_group_baseline_minus_r19_cpu_savings']) and
            close(saving-prior,x['savings_minus_historical_investment_only']),'CPU arithmetic')
    return dict(nonoverlap_phase_count=len(x['nonoverlapping_r19_measured_phases']),
        actor_cpu_seconds={k:v[k] for k in ('baseline','r18','r19')},
        baseline_minus_r19_cpu=saving,baseline_relative_reduction=saving/v['baseline'],
        r19_minus_r18_cpu=v['r19']-v['r18'],r19_relative_to_r18=v['r19']/v['r18']-1,
        prior_investment_cpu=prior,savings_minus_prior_only=saving-prior,
        current_recorded_cpu_lower_bound=cpu,recorded_total_lower_bound=prior+cpu,
        full_investment_gate=x['full_investment_gate'],
        scope='reported CPU, no energy or billing claim, actor time not added to phase total')

def controls(objects):
    # Exercise negative cases on private in-memory copies. No mutation is
    # persisted; changes to nested content test arithmetic independently
    # of the earlier byte-identity checks.
    def expect_fail(call,label):
        try:
            call()
        except ValueError as exc:
            require(str(exc)==label,'unexpected negative control failure')
        else:
            raise ValueError('control escaped')
    expect_fail(lambda:strict('{"x":1,"x":2}'),'duplicate_key')
    expect_fail(lambda:strict('{"x":NaN}'),'nonfinite')
    receipt=one_candidate(objects,['followup_result_sha256','worst_cell_operands_recomputed'])
    key=receipt['followup_result_sha256']
    less=objects.copy()
    del less[key]
    expect_fail(lambda:finite_difference(less),'missing retained measurements')
    local=objects.copy()
    local[key]=deepcopy(objects[key])
    local[key]['records'][0]['witness']['plus']+=1
    expect_fail(lambda:finite_difference(local),'central quotient and unit-scale witness')
    local[key]=deepcopy(objects[key])
    local[key]['records'][0]['passed']=not local[key]['records'][0]['passed']
    expect_fail(lambda:finite_difference(local),'record classification')
    local=objects.copy()
    expense=one_candidate(objects,['actual_timed_actor_cpu_with_preparation','r19_recorded_cpu_lower_bound'])
    k=next(k for k,v in objects.items() if v is expense)
    local[k]=deepcopy(expense)
    local[k]['nonoverlapping_r19_measured_phases'][0]['cpu_seconds']+=1
    expect_fail(lambda:costs(local),'CPU arithmetic')
    return dict(rejected=6,cases=['duplicate_key','nonfinite','missing_link',
                                  'changed_operand','inverted_pass','changed_phase_cpu'])

def main(manifest_file,cache,out,partial):
    groups,summary=manifest(manifest_file)
    docs,all_hashes,by_git=load(groups,cache,summary,partial)
    objects={h:vals[0] for h,vals in docs.items() if len(vals)==1 and type(vals[0]) is dict}
    report=dict(scope='JSON/JSONL only, no source execution, no per-document data or names',
                head_prefix=HEAD,manifest_sha256=PIN,script_sha256=digest(Path(__file__).read_bytes()),
                coverage=summary,structure=structural(docs,all_hashes),
                named_links=named_links(manifest_file,docs,by_git))
    if summary['complete_byte_coverage']:
        report.update(finite_difference=finite_difference(objects),costs=costs(objects),
                      in_memory_controls=controls(objects))
    with out.open('x') as handle:
        json.dump(report,handle,indent=2,allow_nan=False,sort_keys=True)
        handle.write('\n')
    print('report ready')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('manifest',type=Path)
    ap.add_argument('cache',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--partial',action='store_true')
    options=ap.parse_args()
    main(options.manifest,options.cache,options.out,options.partial)
