"""Frozen source, actual success and accepted-owner originals; no old replay."""
import hashlib
import io
import zipfile
from pathlib import PurePosixPath
from inert_json import parse_json
from reader_io import require, same, pin, canonical, safe_name
import iwr_contract as R


def source_zip(raw, before, after, check):
    require(pin(raw)==R.PRODUCER_ZIP, 'Exact complete frozen iterative source archive')
    members={}; expanded=0
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(not z.comment and len(z.infolist())==783, 'All 783 frozen source members')
        for info in z.infolist():
            check(); name=safe_name(info.filename)
            require(name not in members and not info.is_dir() and not info.flag_bits&1
                    and info.file_size<=16<<20, 'Unique complete bounded frozen source member')
            expanded+=info.file_size
            require(expanded<=32<<20, 'Whole frozen source expanded-byte cap')
            body=z.read(info); members[name]=body
    mfraw=members['SOURCE_MANIFEST.json']; mf=parse_json(mfraw)
    require(pin(mfraw)=={'bytes':188011,'sha256':R.PRODUCER_SOURCE}
            and set(members)==set(mf['files'])|{'SOURCE_MANIFEST.json'}, 'Frozen manifest complete namespace')
    require(all(pin(members[n])==p for n,p in mf['files'].items()), 'Every original producer source byte')
    inventories={}; complete_maps={}
    for name,body in members.items():
        if (name=='SOURCE_MANIFEST.json' or name.endswith('/SOURCE_MANIFEST.json')) and 'provenance/' not in name:
            doc=parse_json(body)
            if type(doc) is not dict or type(doc.get('files')) is not dict: continue
            prefix=name[:-len('SOURCE_MANIFEST.json')]
            require(all(prefix+n in members and pin(members[prefix+n])==p for n,p in doc['files'].items()),
                    'Every nested source closure matches the containing frozen package')
            inventories[pin(body)['sha256']]={'source_manifest_sha256':pin(body)['sha256'],
                'members':len(doc['files']),'bytes':len(body)+sum(v['bytes'] for v in doc['files'].values())}
            complete_maps[pin(body)['sha256']]=doc['files']
    require(before['own']==after['own']==inventories[R.PRODUCER_SOURCE]
            and before['inherited']['own']==inventories[R.PARENT_SOURCE], 'Whole iterative/parent inventories')
    replay=before['inherited']['replay_provider']
    rm='dependencies/accepted_parent/dependencies/replay_v6/'
    fm=parse_json(members[rm+'provenance/V5_SOURCE_MANIFEST.original.json'])
    require(replay['forward_source']==pin(members[rm+'provenance/V5_SOURCE_MANIFEST.original.json'])
            and replay['forward_source']['sha256']==R.FORWARD_SOURCE
            and replay['replay_source']==pin(members[rm+'SOURCE_MANIFEST.json'])
            and replay['replay_source']['sha256']==R.REPLAY_SOURCE
            and replay['reference_inventory']==replay['actual_inventory']==after['replay']==inventories[R.REPLAY_SOURCE]
            and same(after['forward'],fm['files']) and replay['forward_source_namespace_replaced'] is False
            and replay['scientific_calls']==0, 'Old actual F and distinct new replay source preserved through close')
    checked=[]
    def walk(value):
        if type(value) is dict:
            if set(value)=={'source_manifest_sha256','members','bytes'}:
                require(value['source_manifest_sha256'] in inventories and value==inventories[value['source_manifest_sha256']],
                        'Every nested inventory is one of the exact complete frozen closures')
                checked.append(value['source_manifest_sha256'])
            elif set(value)=={'manifest_sha256','members','bytes','files'}:
                key=value['manifest_sha256']; require(key in inventories,
                    'Complete nested source inventory uses an admitted manifest')
                inv=inventories[key]
                require(value['members']==inv['members'] and value['bytes']==inv['bytes']
                    and same(value['files'],complete_maps[key]),
                    'Every hard-GC/nested full source map matches all original source bytes')
                checked.append(key)
            for v in value.values(): walk(v)
        elif type(value) in (tuple,list):
            for v in value: walk(v)
    walk(before); walk(after)
    projection=before['inherited']['same_point_and_provider']
    require(projection['projection_actual_manifest']==replay['forward_source'], 'Same actual F source in both admission routes')
    return members,{'complete_members':783,'source_sha256':R.PRODUCER_SOURCE,
        'nested_inventory_occurrences':len(checked),'forward_and_replay_distinct':True,
        'source_modules_imported':0}


def descriptor(value, expected):
    require(type(expected) is dict and set(expected)=={'path','bytes','sha256'}
            and pin(value)=={k:expected[k] for k in ('bytes','sha256')}, 'Whole original descriptor bytes')


def verify(ret, binding, source_members, owner_bytes):
    from iwr_environment import verify as saved_environment
    template=parse_json(source_members['templates/BINDING.template.json'])
    require(set(binding)==set(template) and binding['schema']==template['schema']
        and binding['profile']==template['profile'] and same(binding['resources'],template['resources'])
        and binding['key']==R.PRODUCER_KEY and binding['output_root']==R.PRODUCER_ROOT+'/first_iterative_v1',
        'All original input and resource fields, with only actual descriptors filled by root')
    environment=saved_environment(ret,binding,source_members)
    original={}
    for seq in ret.series('iw.accepted_origin.original'):
        v=ret.value(seq); name=v['name']
        require(name not in original and type(v['raw']) is bytes, 'Complete unique accepted origin original')
        require(v['raw']==source_members['provenance/accepted_origin/'+name], 'Accepted history remains original frozen bytes')
        original[name]=parse_json(v['raw'])
    expected={n.removeprefix('provenance/accepted_origin/') for n in source_members if n.startswith('provenance/accepted_origin/')}
    require(set(original)==expected, 'All frozen accepted history originals, not selected successful fields')
    result=original['RESULT.original.json']; old=original['BINDING.original.json']; project=original['PROJECT_RESULT.original.json']
    require(result['passed'] is True and result['source_manifest_sha256']==R.PARENT_SOURCE
            and result['decision']['decision']=='ACCEPT_IMPLEMENTED_WORD_ENDPOINT'
            and result['selected_W_words']==result['trial_W_words']==R.START_W
            and result['external_adoption'] is False and result['installed_model_or_checkpoint_mutated'] is False,
            'Actual previously accepted local owner; no external adoption')
    saved=original['READER_RESULT.json']
    require(saved['passed_before_archive'] is True and saved['producer_completed_successfully'] is True
            and saved['all_saved_graphs_checked'] is True and saved['endpoint_decision']=='ACCEPT_IMPLEMENTED_WORD_ENDPOINT'
            and saved['original_result']==pin(source_members['provenance/accepted_origin/RESULT.original.json']),
            'Original independent accepted-owner reader result retained')
    for k in ('baseline','provider_root','replay_provider_root'):
        require(same(binding[k],old[k]), 'No substituted original '+k)
    require(binding['numeric_inputs']=={k:v for k,v in old['stage_input'].items() if k not in ('project_result','trial_W','tickets')}
            and binding['accepted_W']==old['stage_input']['trial_W']
            and binding['accepted_tickets']==old['stage_input']['tickets'], 'Original input/checkpoint/exports/owner bindings')
    w=ret.one('iw.accepted_W.original'); descriptor(w['raw'],binding['accepted_W'])
    require(w['descriptor']==binding['accepted_W'] and w['raw']==owner_bytes and pin(owner_bytes)==R.START_W,
            'All actual accepted W words, not digest-only ownership')
    require(same(binding['preparation'],parse_json(source_members['dependencies/accepted_parent/provenance/V4_PREPARATION_BINDING.original.json'])), 'Actual historical environment preparation bytes remain unchanged')
    tickets=[]
    for row,seq in enumerate(ret.series('iw.accepted_cached_ticket.original',2)):
        v=ret.value(seq); descriptor(v['raw'],binding['accepted_tickets'][row]); t=parse_json(v['raw'])
        require(v['descriptor']==binding['accepted_tickets'][row] and t['row']==row and t['trial_W_words']==R.START_W,
                'Both original accepted projections share the starting W')
        tickets.append(t)
    require(project['status']=='CANDIDATE' and project['trial_W_file']==binding['accepted_W']
            and project['ticket_files']==binding['accepted_tickets'], 'Original proposal to accepted new owner relation')
    baseline=ret.one('sw.baseline.joined'); point=baseline['point']
    from iwr_common import baseline as saved_baseline
    require(same(saved_baseline(ret,binding),point), 'All six prior selected entries remain bound to their original INDEX')
    for label,key in (('sw.baseline.RESULT.original','result'),('sw.baseline.INDEX.original','index'),('sw.baseline.BINDING.original','binding')):
        v=ret.one(label); require(v['source']==binding['baseline'][key], 'Original baseline descriptor')
        descriptor(v['raw'],v['source'])
        if key=='result': require(same(parse_json(v['raw']),point), 'Complete saved baseline RESULT')
        if key=='binding': require(same(parse_json(v['raw']),baseline['binding']), 'Complete baseline binding')
    chosen={}
    for seq in ret.series('sw.baseline.original_selected_return',6):
        v=ret.value(seq); chosen.setdefault(v['original_entry']['label'],[]).append(v['value'])
        require(v['original_record_identity']['run_identity']==point['run_identity'], 'Selected originals belong to actual baseline')
    require({k:len(v) for k,v in chosen.items()}=={'encoder_gc.fixed_profile':1,'encoder_gc.native_actual_binding':1,
        'encoder_gc.actual_same_point_objective':1,'encoder_gc.complete_same_point_return':1,'gc.J.row':2}, 'Exact six selected baseline originals')
    require(same(chosen['encoder_gc.fixed_profile'][0],baseline['fixed'])
            and same(chosen['encoder_gc.native_actual_binding'][0],baseline['native'])
            and same(chosen['encoder_gc.actual_same_point_objective'][0],point['objective'])
            and same(tuple(v['fees'] for v in chosen['gc.J.row']),baseline['fees']), 'Original complete fixed owner/fees/objective')
    caches={}; F=[]
    for row,seq in enumerate(ret.series('sw.cache.original_F_admission',2)):
        v=ret.value(seq); require(v['row']==row and v['original_ticket']['source_manifest_sha256']==R.FORWARD_SOURCE,
                               'Two original actual F sources')
        F.append(v)
    for seq in ret.series('sw.cache.original_mode',8):
        v=ret.value(seq); key=(v['row'],v['mode'])
        require(key not in caches and key in {(i,m) for i in range(2) for m in range(4)}, 'All original fixed tower modes')
        caches[key]=v['value']
    refs=ret.one('iw.original_F_W_not_the_new_owner')
    require(refs['actual_start_owner']==R.START_W and refs['same_fixed_towers'] is True
            and refs['old_F_graph_or_old_embedding_bar_reused'] is False, 'Fixed tower cache is not an old live graph')
    root=ret.one('iw.root_review.original'); descriptor(root['raw'],binding['root_review']); review=parse_json(root['raw'])
    require(root['descriptor']==binding['root_review'] and review['source_manifest_sha256']==R.PRODUCER_SOURCE
            and review['input_identity']==ret.identity and review['global_first_run_assertion'] is None
            and all(review.get(k) is True for k in R.PRODUCER_REVIEW_FLAGS)
            and review.get('new_targets_authorized') is False and review.get('external_model_adoption_authorized') is False,
            'Complete original producer root review, independent of this reader review')
    actual=ret.series('iw.root_review.actual_original')
    require(len(actual)==len(review['actual_origin_records']), 'Every actual producer review reference retained')
    for seq,d in zip(actual,review['actual_origin_records']):
        v=ret.value(seq); require(v['descriptor']==d, 'Root original descriptor order'); descriptor(v['raw'],d)
    external=ret.one('iw.frozen_external_objective_contract')
    for n,p in external['source_words'].items():
        require(pin(source_members['dependencies/accepted_parent/dependencies/same_point/dependencies/hard_gc/'+n])==p,
                'Fixed utility/fee/psi implementation words')
    binary=ret.one('iw.actual_native_binary'); descriptor(binary['raw'],binding['numeric_inputs']['native_binary'])
    require(binary['descriptor']==binding['numeric_inputs']['native_binary']
            and same(baseline['native']['actual_binding'],binding['numeric_inputs']['native_binding']), 'One original qualified native worker')
    return {'baseline':baseline,'point':point,'caches':caches,'F':tuple(F),'tickets':tuple(tickets),
        'accepted_result':result,'external':external,'environment':environment,
        'old_large_archives_replayed':False}
