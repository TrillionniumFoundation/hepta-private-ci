"""Read-only support statistics and source audit; no candidate or dense state executes."""
import argparse
import ast
from collections import Counter
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
CAP = 262_144
BANDS = [(0,0),(1,6),(7,12),(13,18),(19,31),(32,46),(47,62)]


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def fraction(a, b):
    q = Fraction(int(a),int(b))
    return dict(numerator=q.numerator,denominator=q.denominator,decimal=float(q))


def summarize(sizes, d=62, k=27):
    n = len(sizes)
    hist = Counter(sizes)
    first,second = sum(sizes),sum(s*s for s in sizes)
    result = dict(rows=n,histogram={str(s):hist[s] for s in range(d+1)},sum_support=first,
                  sum_squared_support=second,dense_gram_terms=n*d*d,dense_rhs_terms=n*d*k)
    if n:
        ordered = sorted(sizes)
        result.update(min_support=ordered[0],max_support=ordered[-1],mean=fraction(first,n),
            second_moment=fraction(second,n),variance=fraction(n*second-first*first,n*n),
            mean_density=fraction(first,n*d),gram_nonzero_fraction=fraction(second,n*d*d),
            rhs_nonzero_fraction=fraction(first,n*d*k),
            combined_nonzero_fraction=fraction(second+first,n*d*(d+k)),
            quantiles_inverted_cdf={str(q):ordered[(q.numerator*n+q.denominator-1)//q.denominator-1]
                for q in [Fraction(1,20),Fraction(1,4),Fraction(1,2),Fraction(3,4),Fraction(19,20),Fraction(99,100)]})
    return result


class NormalizeReference(ast.NodeTransformer):
    def visit_Attribute(self, node):
        node = self.generic_visit(node)
        if isinstance(node.value,ast.Name) and node.value.id == 'reference':
            return ast.copy_location(ast.Name(id=node.attr,ctx=node.ctx),node)
        return node


def source_audit(base):
    ref = ast.parse((base/'r17_fast/inherited/residual_guard.py').read_text())
    new = ast.parse((base/'r18_sparse/sparse_state.py').read_text())
    old_class = next(n for n in ref.body if isinstance(n,ast.ClassDef) and n.name == 'IntegerRidgeState')
    new_class = next(n for n in new.body if isinstance(n,ast.ClassDef) and n.name == 'SparseIntegerRidgeState')
    old_methods = {n.name:n for n in old_class.body if isinstance(n,ast.FunctionDef)}
    new_methods = {n.name:n for n in new_class.body if isinstance(n,ast.FunctionDef)}
    require(set(new_methods) == {'_increments','add','remove'}, 'unexpected overridden method')
    results = {}
    for name,count in [('add',5),('remove',2)]:
        dumps = []
        for method in [old_methods[name],new_methods[name]]:
            tree = ast.Module(body=copy.deepcopy(method.body[:count]),type_ignores=[])
            dumps.append(ast.dump(NormalizeReference().visit(tree),include_attributes=False))
        require(dumps[0] == dumps[1], 'validation prefix differs: '+name)
        results[name] = dict(statements=count,identical=True,normalized_ast_sha256=sha(dumps[0].encode()))
    assignment = next(n for n in new.body if isinstance(n,ast.Assign)
                      and any(isinstance(t,ast.Name) and t.id == 'PAIR_LIMIT' for t in n.targets))
    require(ast.literal_eval(assignment.value) == CAP, 'pair cap changed')
    return dict(validation_prefixes=results,overrides=sorted(new_methods),
                constructor_moments_witness_inherited=True,candidate_executed=False)


def flushes(sizes):
    blocks,pairs,rhs = [],0,0
    for s in sizes:
        term=s*s
        if pairs+term > CAP:
            blocks.append((pairs,rhs));pairs,rhs=0,0
        if term:
            pairs+=term;rhs+=s
    if pairs:
        blocks.append((pairs,rhs))
    require(all(0 < p <= CAP and 0 < h <= p for p,h in blocks), 'pair/rhs block bound')
    require(sum(p for p,h in blocks) == sum(s*s for s in sizes), 'pair partition')
    require(sum(h for p,h in blocks) == sum(sizes), 'rhs partition')
    return blocks


def stream_summary(stream, sizes, groups, width):
    a=62*(62+27)
    result={str(sign):dict(events=0,rows=0,pairs=0,rhs=0,flushes=0,max_flushes_per_event=0,
                          max_pairs_per_block=0,max_rhs_per_block=0,max_batch_rows=0,
                          max_batch_support=0) for sign in [1,-1]}
    sequence=hashlib.sha256();seen_add=set();seen_remove=set();boundaries=[];alive=set()
    for event,(sign,ids,boundary) in enumerate(stream(width)):
        ids=[int(v) for v in ids]
        require(len(ids)==len(set(ids)) and 0<len(ids)<=width, 'stream batch shape')
        target=seen_add if sign==1 else seen_remove
        require(not(target & set(ids)), 'row reused in same stream phase')
        require(not(alive & set(ids)) if sign==1 else set(ids)<=alive, 'live stream membership')
        target.update(ids)
        if sign==1:alive.update(ids)
        else:alive.difference_update(ids)
        row_sizes=[sizes[i] for i in ids];blocks=flushes(row_sizes);item=result[str(sign)]
        item['events']+=1;item['rows']+=len(ids);item['pairs']+=sum(s*s for s in row_sizes)
        item['rhs']+=sum(row_sizes);item['flushes']+=len(blocks)
        item['max_flushes_per_event']=max(item['max_flushes_per_event'],len(blocks))
        item['max_pairs_per_block']=max(item['max_pairs_per_block'],max((p for p,h in blocks),default=0))
        item['max_rhs_per_block']=max(item['max_rhs_per_block'],max((h for p,h in blocks),default=0))
        item['max_batch_rows']=max(item['max_batch_rows'],len(ids))
        item['max_batch_support']=max(item['max_batch_support'],sum(row_sizes))
        sequence.update(canonical([int(sign),ids,bool(boundary)])+b'\n')
        if boundary and width==65536:
            group=None if sign==1 else int(groups[ids[0]])
            require(sign==1 or all(int(groups[i])==group for i in ids), 'source boundary split')
            boundaries.append(dict(event_index=event,sign=int(sign),removed_original_source_group=group,
                active=summarize([sizes[i] for i in sorted(alive)])))
    require(seen_add==seen_remove==set(range(len(sizes))) and not alive, 'stream coverage')
    for item in result.values():
        c,f=item['events'],item['flushes']
        item['explicit_dense_array_entries']=dict(local_delta_initialization=c*a,
            histogram_length=f*a,local_histogram_accumulation=f*a,state_commit=c*a,
            total=2*(c+f)*a,not_hardware_store_or_time_counts=True)
    return dict(batch_rows=width,sequence_sha256=sequence.hexdigest(),phases=result,
                insertion_and_removal_each_cover_all_original_rows=True),boundaries


def main():
    if not __debug__:
        raise RuntimeError('descriptive review must not run under Python -O')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace',type=Path,default=HERE.parent)
    parser.add_argument('--output',type=Path,default=HERE/'statistics.json')
    args=parser.parse_args();base=args.workspace.resolve()
    require(not args.output.exists(), 'create-only statistics output')
    source_freeze=json.loads((HERE/'SOURCE_MANIFEST.json').read_bytes())
    for name,digest in source_freeze['files'].items():
        require(sha((HERE/name).read_bytes())==digest,'review source identity: '+name)
    inputs=json.loads((HERE/'INPUTS.json').read_bytes())
    for name,item in inputs.items():
        raw=(base/name).read_bytes()
        require(len(raw)==item['bytes'] and sha(raw)==item['sha256'], 'input identity: '+name)
    audit=source_audit(base)
    fast=base/'r17_fast';sys.path.insert(0,str(fast))
    from references import import_checked, load_references
    runner=import_checked('r18_sparse_review_frozen_runner',fast/'run.py')
    data,inherited,canonical_source,_=runner.defaults()
    _,_,xi,labels,baseline,restoration=load_references(inherited,data,canonical_source)
    import numpy as np
    sizes=[int(v) for v in xi.sum(axis=1,dtype=np.int64)]
    independent=[sum(int(v) for v in row) for row in xi]
    require(sizes==independent and xi.shape==(15607,62),'independent support reconstruction')
    groups=baseline['owners'];unique=sorted(int(v) for v in np.unique(groups))
    require(len(unique)==87,'original source-group count')
    total=summarize(sizes)
    old=json.loads((base/'r17_direct/support_counts.json').read_bytes())
    for new,previous in [('rows','rows'),('sum_support','sum_support'),('sum_squared_support','sum_squared_support'),
                        ('dense_gram_terms','dense_gram_terms_per_full_insert'),('dense_rhs_terms','dense_rhs_terms_per_full_insert'),
                        ('min_support','support_min'),('max_support','support_max')]:
        require(total[new]==old[previous],'prior descriptive total: '+previous)
    bands=[dict(support_min=lo,support_max=hi,summary=summarize([s for s in sizes if lo<=s<=hi]))
           for lo,hi in BANDS]
    group_summaries=[dict(original_source_group=g,summary=summarize([s for i,s in enumerate(sizes) if int(groups[i])==g]))
                     for g in unique]
    streams=[];boundaries=[]
    for width in [1,8,64,256,65536]:
        record,frontiers=stream_summary(baseline['stream'],sizes,groups,width)
        streams.append(record)
        if frontiers:boundaries=frontiers
    require(len(boundaries)==88 and boundaries[0]['active']==total
            and boundaries[-1]['active']['rows']==0,'all original source frontiers')
    w=int(np.dtype(np.intp).itemsize)
    n,d,k=65536,128,64;h=n*d;a=d*(d+k)
    numeric_bound=16*n*d+3*h*w+24*n+8*a+8*max(d*d,d*k)+3*CAP*w+2*d*w
    result=dict(schema='r18-sparse-independent-descriptive-review-v1',passed=True,
        source_sha256=sha(Path(__file__).read_bytes()),source_freeze_sha256=sha((HERE/'SOURCE_MANIFEST.json').read_bytes()),
        input_manifest_sha256=sha((HERE/'INPUTS.json').read_bytes()),source_audit=audit,
        data_sha256=inputs['r17_fast/inputs/cases.npz']['sha256'],source_restoration=restoration,
        support_u16le_sequence_sha256=sha(np.asarray(sizes,dtype='<u2').tobytes()),
        global_support=total,density_bands=bands,original_source_groups=group_summaries,
        streams=streams,full_source_boundaries=boundaries,
        payload_bytes=dict(original_dense_owned_rows=8*len(sizes)*62,sparse_owned_supports=w*sum(sizes),
                           excludes_array_headers_dict_keys_labels_and_allocator=True),
        profile_numeric_bounds=dict(max_batch_rows=n,max_width=d,max_outputs=k,
            gram_flat_max=d*d-1,rhs_flat_max=d*k-1,max_batch_nonzeros=h,
            max_batch_pair_contributions=n*d*d,max_bin_count=n,max_live_gram=2_000_000,
            visible_numeric_add_bound_bytes=numeric_bound,
            formula='16nd+3Hw+24n+8A+8*max(d^2,dk)+3Lw+2dw; H<=nd,A=d(d+k),L=262144',
            excludes_existing_state_objects_ids_numpy_workspace_and_caller_inputs=True),
        environment=dict(python=platform.python_version(),numpy=np.__version__,intp_bytes=w,
                         bincount_dtype=str(np.bincount(np.array([0],dtype=np.intp)).dtype)),
        new_samples=0,state_kernels_executed=0,solvers_executed=0,witnesses_executed=0,
        native_or_cloud_jobs_launched=0,performance_claim=False,source_owner_created=False)
    with args.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(dict(passed=True,rows=len(sizes),total=total,streams=streams,
                         visible_numeric_profile_bound=numeric_bound),sort_keys=True))


if __name__=='__main__':
    main()
