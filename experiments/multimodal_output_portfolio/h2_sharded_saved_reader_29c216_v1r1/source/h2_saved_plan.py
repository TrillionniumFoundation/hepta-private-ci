"""Deterministic partitioning from original descriptors, before any graph scan."""
from pathlib import Path
import re
import h2_saved_contract as C
import h2_saved_io as io
from h2_saved_admission import index as read_index
from h2_saved_inventory import walk_files, Progress


def groups(kind, rows):
    limits=C.SHARD_LIMITS[kind];tasks=[];begin=0;totals=dict.fromkeys(limits,0)
    def emit(end):
        nonlocal begin,totals
        tasks.append({'id':kind+'_%05d'%len(tasks),'kind':kind,'begin':begin,'end':end,
            'declared':dict(totals),'oversized_single':any(totals[k]>limits[k] for k in limits)})
        io.require(len(tasks)<=C.MAX_TASKS,'predeclared maximum task count');begin=end;totals=dict.fromkeys(limits,0)
    for n,row in enumerate(rows):
        io.require(set(row)==set(limits) and all(type(v) is int and v>=0 for v in row.values()),'nonnegative scheduling costs')
        if n>begin and any(totals[k]+row[k]>limits[k] for k in limits):emit(n)
        for k in limits:totals[k]+=row[k]
        if any(totals[k]>limits[k] for k in limits):
            io.require(kind=='graph' and n==begin,'only a single original indivisible graph can exceed a target')
            emit(n+1)
    if len(rows)>begin:emit(len(rows))
    return tasks


def graph_cost(e,root):
    value=io.read_json(root/'entries'/e['name'],C.BLOB_CAP,e)
    io.require(value['sequence']==e['sequence'] and value['label']==e['label'] and value['phase']==e['phase']
        and value['run_identity']==C.RUN_ID,'planning actual complete entry original')
    g=value['graph'];parts=g['parts'];s=g['stats']
    io.require(type(g['node_count']) is int and 0<=g['node_count']<=1000000
        and type(s['visits']) is int and 0<=s['visits']<=16000000
        and type(parts) is list and len(parts)<=512,'unchanged original graph limits for scheduling')
    nbytes=0
    for p in parts:
        io.require(type(p['node_bytes']) is int and 0<=p['node_bytes']<=4<<20,'bounded node fragment declaration')
        nbytes+=p['node_bytes']
    word_bytes=s['independent_array_word_bytes']+s['independent_immutable_byte_bytes']
    io.require(type(word_bytes) is int and word_bytes>=0,'complete declared raw word count')
    return {'files':1,'nodes':g['node_count'],'visits':s['visits'],'node_bytes':nbytes,'word_bytes':word_bytes}


def snapshot_tree(root, index, journal, checkpoint, progress):
    """Every evidence filename, stat identity and all small side-file bytes."""
    root=Path(root);expected={'evidence/INDEX.json':C.INDEX_PIN}
    for digest,p in index['blobs'].items():
        checkpoint()
        io.require(type(digest) is str and re.fullmatch('[0-9a-f]{64}',digest) is not None
            and digest==p['sha256'] and type(p['bytes']) is int and 0<=p['bytes']<=C.BLOB_CAP,
            'registered bounded raw CAS')
        expected['evidence/blobs/'+digest+'.zlib']=p['compressed']
    for e in index['entries']:
        checkpoint();expected['evidence/entries/'+e['name']]={k:e[k] for k in ('bytes','sha256')}
    for p in index['comparisons']:
        checkpoint()
        io.require(re.fullmatch(r'comparisons/[0-9]{6}\.json',p['name']) is not None,'original comparison name')
        name='evidence/'+p['name'];io.require(name not in expected,'unique comparison inventory')
        expected[name]={k:p[k] for k in ('bytes','sha256')}
    seen=set();count=total=side_total=0;side={}
    for path,name,stat in walk_files(root,checkpoint,file_cap=C.MAX_FILES,byte_cap=C.TREE_CAP,
                                    metrics=progress['traversal']):
        checkpoint()
        count+=1;total+=stat[2];io.require(count<=C.MAX_FILES and total<=C.TREE_CAP,'complete original tree caps')
        if name.startswith('evidence/'):
            io.require(name in expected and stat[2]==expected[name]['bytes'],'no extra/omitted/wrong-size evidence file')
            wanted=expected[name];seen.add(name)
        else:
            wanted=io.stream_pin(path,C.FILE_CAP,checkpoint);side[name]=wanted;side_total+=stat[2]
            io.require(side_total<=128<<20,'bounded original mathematical side files')
        journal.put({'name':name,'stat':stat,'pin':wanted})
        progress['inventory_records']=journal.count
    io.require(seen==set(expected) and len(expected)==C.ACTUAL_COUNTS['files_before_index']+1,
        'every original evidence file is indexed once')
    io.require(sum(p['bytes'] for n,p in expected.items() if n!='evidence/INDEX.json')
        ==C.ACTUAL_COUNTS['disk_bytes_before_index'],'exact original compressed/entry/comparison byte sum')
    return {'files':count,'bytes':total,'evidence_files':len(expected),'side':side,
        'traversal':progress['traversal']}


def make_plan(binding, source_sha, output, journal, checkpoint, *, inventory, progress_state):
    progress=Progress(progress_state,journal,checkpoint)
    progress.mark('index','begin')
    root=Path(binding['math_root']);ix=read_index(root);evidence=root/'evidence'
    progress.mark('index','end')
    # One small saved metadata graph supplies fixed observed-coordinate indexes.
    # It is also covered again by its normal graph shard; no model is imported.
    from h2_saved_cas import Evidence
    progress.mark('fixed_probe','begin')
    choices=[e for e in ix['entries'] if e['label']=='H2.fixed_probe_definition']
    io.require(len(choices)==1,'one original fixed public probe definition')
    ev=Evidence(evidence,ix,checkpoint);g=None
    try:
        _,g=ev.graph(choices[0]);validation=g.validate();probe=g.materialize()
        io.require(validation['passed'] is True and type(probe['positions']) is tuple
            and len(probe['positions'])==2,'actual saved two-row coordinate metadata')
        fixed_probe={'entry':choices[0],'validation':validation,'original':io.pack(probe)}
    finally:
        if g is not None:g.close()
        ev.close()
    progress.mark('fixed_probe','end')
    progress.mark('cas_declarations','begin')
    blob_names=sorted(ix['blobs']);cas=[];raw_total=0
    for name in blob_names:
        checkpoint()
        p=ix['blobs'][name];raw_total+=p['bytes']
        cas.append({'files':1,'raw_bytes':p['bytes'],'compressed_bytes':p['compressed']['bytes']})
    io.require(raw_total==C.ACTUAL_COUNTS['raw_unique_bytes'],'whole raw declaration sum')
    progress.mark('cas_declarations','end')
    progress.mark('graph_headers','begin')
    graph=[]
    for e in ix['entries']:
        checkpoint();graph.append(graph_cost(e,evidence))
        progress_state['graph_headers_completed']=len(graph)
    progress.mark('graph_headers','end')
    progress.mark('partition','begin')
    comparisons=[{'files':1,'bytes':p['bytes']} for p in ix['comparisons']]
    tasks=groups('cas',cas)+groups('graph',graph)+groups('comparison',comparisons)
    io.require(len(tasks)<=C.MAX_TASKS,'complete finite fixed task plan')
    progress.mark('partition','end')
    progress.mark('inventory','begin')
    # The runner owns this open stream. On any failure it changes its callback
    # to budget.close before closing, preserving the primary failure unchanged.
    tree=snapshot_tree(root,ix,inventory,checkpoint,progress_state)
    progress.mark('inventory','end')
    progress.mark('inventory_seal','begin')
    inventory_pin=inventory.close()
    progress.mark('inventory_seal','end')
    plan={'schema':'ndu.H2.deterministic-saved-task-plan.v1','reader_source_manifest_sha256':source_sha,
        'binding':binding,'index':C.INDEX_PIN,'counts':ix['counts'],'input_files':inventory_pin,'tree':tree,
        'shard_limits':C.SHARD_LIMITS,'resources':C.RESOURCE,'tasks':tasks,
        'fixed_probe':fixed_probe,'preplanning_small_graph_reads':1,
        'graph_declarations_are_only_scheduling_hints':True,'all_graphs_still_fully_validated':True,
        'single_original_graph_never_split_or_truncated':True,'automatic_retry':False,
        'inventory_policy':C.INVENTORY_POLICY,'planning_progress':progress_state,
        'model_native_fd_ce_or_target_evaluations':0}
    body=io.encoded(plan);journal.reserve(len(body))
    p=io.write(Path(output)/'PLAN.json',body,C.PLAN_CAP)
    journal.put({'kind':'complete_fixed_partition','plan':p,'tasks':len(tasks),
        'by_kind':{k:sum(t['kind']==k for t in tasks) for k in C.SHARD_LIMITS},'tree':tree})
    return plan,p


def read_plan(path,sha,binding,source_sha):
    raw=io.read(path,C.PLAN_CAP);io.require(io.pin(raw)['sha256']==sha,'complete actual fixed PLAN bytes')
    plan=io.decode(raw,C.PLAN_CAP)
    io.require(plan['schema']=='ndu.H2.deterministic-saved-task-plan.v1'
        and plan['reader_source_manifest_sha256']==source_sha and io.exact(plan['binding'],binding)
        and io.exact(plan['index'],C.INDEX_PIN) and io.exact(plan['shard_limits'],C.SHARD_LIMITS)
        and io.exact(plan['resources'],C.RESOURCE)
        and io.exact(plan['inventory_policy'],C.INVENTORY_POLICY),'unchanged source/partition/limits binding')
    io.require(type(plan['tasks']) is list and 0<len(plan['tasks'])<=C.MAX_TASKS,'finite complete plan')
    ends={k:0 for k in C.SHARD_LIMITS};counts={k:0 for k in ends}
    for t in plan['tasks']:
        kind=t['kind'];io.require(kind in ends and t['id']==kind+'_%05d'%counts[kind]
            and type(t['begin']) is int and type(t['end']) is int and t['begin']==ends[kind] and t['end']>t['begin'],
            'no task overlaps, gaps or reordered IDs')
        ends[kind]=t['end'];counts[kind]+=1
    ix=read_index(binding['math_root'])
    io.require(ends=={'cas':len(ix['blobs']),'graph':len(ix['entries']),'comparison':len(ix['comparisons'])},
        'full original index partition coverage')
    return plan,ix
