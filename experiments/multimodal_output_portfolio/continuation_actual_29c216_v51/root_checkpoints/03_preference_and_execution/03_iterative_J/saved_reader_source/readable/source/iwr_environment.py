"""Saved full environment bytes and the one recorded cache transition only.

This checks the producer's captured evidence. It neither scans the live
environment nor claims that historical preparation is a new preparation.
"""
from inert_json import parse_json
from reader_io import require,same,pin,canonical
import iwr_contract as R

SHARED='/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1'
PREFIX='dependencies/accepted_parent/dependencies/replay_v6/'
CURRENT={'bytes':7171974,'sha256':'ba5206a32d4eecf458f472ffd4df06a7564a9b4feaf16e3ebfc8539c02446c97'}


def verify(ret,binding,source):
    before=ret.one('sw.environment.before'); after=ret.one('sw.environment.after')
    require(same(before,after) and before['profile']=='ndu.shared-projection.NDU-only-word-step.v1'
        and before['stage']=='project' and before['forward_source_manifest_sha256']==R.FORWARD_SOURCE
        and before['replay_source_manifest_sha256']==R.REPLAY_SOURCE
        and before['model_asset_bodies_read_by_new_calculation']==0
        and before['old_F_normals_and_model_asset_origin_admitted_separately'] is True
        and before['old_F_or_R_unit_admission_claimed'] is False,
        'Complete environment before/after is unchanged; distinct F and R origins remain explicit')
    kept={}; prep={}
    for seq in ret.series('sw.environment.original_preparation',8):
        v=ret.value(seq); require(set(v)=={'name','raw'} and type(v['raw']) is bytes,
                               'Whole original preparation bytes')
        prep.setdefault(v['name'],[]).append(v['raw'])
    expected={'report_original':'report','inventory_original':'inventory','receipt_original':'receipt'}
    require(set(prep)==set(expected)|{'explicit_reused_preparation_binding_original'},
            'All four historical preparation originals, captured before and after')
    for name,rows in prep.items():
        require(len(rows)==2 and rows[0]==rows[1], 'Preparation original unchanged through new computation')
        if name in expected:
            require(pin(rows[0])=={k:binding['preparation'][expected[name]][k] for k in ('bytes','sha256')},
                    'Complete original preparation source descriptor')
        else:
            require(rows[0]==source['dependencies/accepted_parent/provenance/V4_PREPARATION_BINDING.original.json']
                and same(parse_json(rows[0]),binding['preparation']), 'Unmodified actual V4 preparation binding')
        kept[name]=pin(rows[0])
    normals={}
    for seq in ret.series('sw.environment.original_normal',8):
        v=ret.value(seq); require(set(v)=={'name','raw'} and type(v['raw']) is bytes,
                               'Whole original preparation normal envelope')
        normals.setdefault(v['name'],[]).append(v['raw'])
    require(set(normals)==set(binding['preparation']['normal']), 'All four preparation normals remain present')
    for name,rows in normals.items():
        require(len(rows)==2 and rows[0]==rows[1]
            and pin(rows[0])=={k:binding['preparation']['normal'][name][k] for k in ('bytes','sha256')},
            'Preparation normal bytes are exactly historical descriptors')
        kept['normal:'+name]=pin(rows[0])
    require(same(before['original_preparation'],kept), 'Every environment summary pin joins a whole saved original')
    current=[ret.value(s)['raw'] for s in ret.series('sw.environment.complete_current_inventory',2)]
    require(type(current[0]) is bytes and current[0]==current[1]
        and pin(current[0])==CURRENT==before['current_inventory'], 'Complete current inventory words before/after')
    old=parse_json(prep['inventory_original'][0]); cur=parse_json(current[0])
    require(canonical(old)==prep['inventory_original'][0] and canonical(cur)==current[0]
        and old['schema']==cur['schema']=='ndu.desktop-projection.shared-inventory.v1'
        and old['root']==cur['root']==SHARED and old['full_bytes_read'] is cur['full_bytes_read'] is True
        and old['directory_entries']==len(old['files'])==23147
        and old['total_file_bytes']==1365155505, 'Full canonical historical inventory shape')
    tr=[ret.value(s) for s in ret.series('sw.environment.exact_cache_transition',2)]
    require(same(tr[0],tr[1]) and same({k:v for k,v in tr[0].items()
        if k not in ('differences_original','observation_original')},before['exact_cache_transition']),
        'Same complete recorded transition before/after')
    t=tr[0]
    require(t['differences_original']==source[PREFIX+'provenance/ENVIRONMENT_DIFFERENCES.original.json']
        and t['observation_original']==source[PREFIX+'provenance/ENVIRONMENT_RESULT.original.json'],
        'The one frozen actual cache-difference observation, never a generic exception')
    changes=parse_json(t['differences_original']); rows={x['path']:x for x in old['files']}
    require(len(rows)==23147 and len(changes)==13 and len({x['path'] for x in changes})==13,
            'Exact complete old namespace and thirteen distinct changes')
    removed=[]; removed_bytes=0; dirs=0
    for x in changes:
        name=x['path']; prior=x['original']; now=x['current']
        require(set(x)=={'path','original','current','changed_fields'} and rows.get(name)==prior,
                'Each transition starts from the exact original inventory row')
        if now is None:
            require(name.startswith('wheelhouse/') and name.count('/')==1 and name.endswith('.whl')
                and prior['type']=='regular' and x['changed_fields']==sorted(prior),
                'Only these complete installation-cache wheel rows are removed')
            removed.append(name); removed_bytes+=prior['bytes']; del rows[name]
        else:
            delta=sorted(k for k in set(prior)|set(now) if prior.get(k)!=now.get(k))
            require(name=='wheelhouse' and prior['type']==now['type']=='directory'
                and set(prior)==set(now) and delta==x['changed_fields']==['ctime_ns','mtime_ns'],
                'Only the recorded wheelhouse directory timestamps differ')
            rows[name]=now; dirs+=1
    want=dict(old,files=[rows[n] for n in sorted(rows)],directory_entries=23135,total_file_bytes=1083870556)
    require(len(removed)==12 and dirs==1 and removed_bytes==281284949 and want==cur
        and canonical(want)==current[0] and tuple(removed)==tuple(t['removed_cache_files'])
        and t['removed_cache_bytes']==removed_bytes and t['venv_rows_exact']==23088
        and sum(x=='venv' or x.startswith('venv/') for x in rows)==23088
        and t['all_other_rows_exact'] is True and t['generic_metadata_relaxation'] is False
        and t['old_V5_failure_reclassified'] is False and t['wheel_cache_restored'] is False
        and t['new_preparation_or_forward_claimed'] is False,
        'Every other inventory word remains exact; no failed F/R is admitted')
    contracts=[ret.value(s)['raw'] for s in ret.series('sw.environment.complete_contract',2)]
    require(contracts[0]==contracts[1]==source[PREFIX+'DESKTOP_ENVIRONMENT_CONTRACT.json']
        and pin(contracts[0])==before['contract_original'], 'Complete fixed CPU environment contract')
    contract=parse_json(contracts[0])
    impl=[ret.value(s) for s in ret.series('sw.environment.complete_implementation_sources',2)]
    require(same(impl[0],impl[1]) and set(impl[0])==set(contract['transformers_sources'])
        and {k:pin(v) for k,v in impl[0].items()}==contract['transformers_sources']
        and before['actual_transformer_source_originals']==contract['transformers_sources'],
        'All complete original Transformer implementation bytes retained unchanged')
    n=ret.one('sw.ndu_environment.original'); d=binding['numeric_inputs']['current_environment']
    require(n['source']==d and pin(n['raw'])=={k:d[k] for k in ('bytes','sha256')},
            'Separate full numeric-process environment observation before Torch import')
    n=parse_json(n['raw'])
    require(n['schema']=='ndu.encoder-GC.current-environment.v1' and n['implementation']=='cpython'
        and n['python_version'].startswith('3.12.3 ') and n['numpy_version']=='2.4.6'
        and n['python_executable']['path']==SHARED+'/venv/bin/python'
        and set(n['modules'])=={'numpy','numpy_core'}, 'Fixed observed numeric implementation relation')
    return {'complete_before_after_inventory_words_checked':True,'exact_cache_changes':13,
        'removed_installation_cache_wheels':12,'unchanged_installed_venv_rows':23088,
        'old_preparation_normal_and_archive_reexecuted':False,'live_environment_scans':0}
