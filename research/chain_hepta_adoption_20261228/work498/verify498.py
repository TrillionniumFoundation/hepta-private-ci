"""Replay only the projected, aggregate metadata with the standard library."""
from hashlib import sha256, sha1
from decimal import Decimal
import json
from pathlib import Path
import struct

def require(ok, label):
    if not ok:
        raise ValueError(label)

def digest(b):
    return sha256(b).hexdigest()

def gitdir(rows):
    leaves = {}
    for p, (_, oid, _) in rows.items():
        name, sep, tail = p.partition('/')
        if sep:
            leaves.setdefault(name, {})[tail]=rows[p]
        else:
            leaves[name]=oid
    entries={}
    items=[]
    for name in sorted(leaves,key=lambda k:k+('/' if isinstance(leaves[k],dict) else '')):
        node=leaves[name]
        if isinstance(node,dict):
            mode,oid='40000',gitdir(node)[0]
        else:
            mode,oid='100644',node
        entries[name]=oid
        items.append((mode+' '+name).encode()+b'\0'+bytes.fromhex(oid))
    raw=b''.join(items)
    return sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),entries

def ratio(a,b):
    return format(Decimal(100)*a/b,'.6f')

def saved(a,b):
    return dict(v1=a,v2=b,saved=a-b,saved_pct=ratio(a-b,a))

def verify(d):
    m=d['materials']
    a,b,c=m['v1'],m['v2'],m['additional']
    base=d['baseline']
    require([len(a),len(b),len(c)]==[32,19,3], 'source counts')
    old,entries=gitdir(a)
    require(entries==base['legacy_git_objects'], 'legacy directory')
    bundle=digest(''.join(v[2]+'  '+k+'\n' for k,v in sorted(a.items())).encode())
    require(bundle==base['scoped_bundle_sha256'] and a['PUBLICATION_GROUPS.json'][2]==base['publication_manifest_sha256'], 'legacy manifest')
    h,r=d['historic'],d['compact']
    require(a['actual_rog_v1/results/AGGREGATE.json'][2]==r['original_aggregate_sha256'], 'historical aggregate')
    require(b['SOURCE_FREEZE.json'][2]==r['source_freeze_sha256']=='335a9a4f2c6459071ba9e6a665cd8f8c1514044163c878f2166e5f2ae6833fdd','pinned source freeze')
    require(d['same_training_functions']==['write_json','save_tensors','metrics','predictions'] and d['normalized_save_calls']==1,'static training arm comparison')
    require(d['shared_serializer']=={'compact_archive':1,'save_reconstructions':1},'shared serializer')
    require(d['training_entry']==dict(arm_ast_equal_except_connected_snapshot_call=True,help_exit_code=0,training_steps=0),'training entry')
    require(h['outer_exit']==1 and h['child_exits']==dict(train=0,qualify_hcsn_state=0,qualify_mlp=0),'V1 outcomes')
    exe=d['execution']
    require(exe['tests']==8 and exe['state']=='succeeded' and exe['source_files_including_freeze']==d['freeze_n']+1==19,'V2 run')
    require(all(exe[k]==0 for k in ('exit_code','failures','errors','skipped','training_steps','qualification_reruns','model_forward_calls')),'V2 counts')
    t=d['elapsed']
    require(t['threads']<=2 and 0<r['elapsed_seconds']<t['elapsed_seconds']<t['timeout_seconds']==120,'elapsed times')
    require(all(r[k]==0 for k in ('training_steps','model_forward_calls','full_image_evaluations','qualification_reruns')),'compaction only')

    # This uses a public ordering rule and scalar domain size. No images or labels.
    test=sorted(range(10000),key=lambda i:(digest(f'hepta-fashion-subset-v1:2951:official_test:{i}'.encode()),i))[:256]
    ids=struct.pack('<256I',*test)
    require([len(ids),digest(ids)]==h['test_indices'] and digest(ids[:32])==d['index_prefix_sha256'],'prefix and full ordered indices')
    require(h['subset'][1]==r['subset_sha256'],'same input')
    names=['hcsn_state','mlp']
    require([x['kind'] for x in r['arms']]==names and set(h['arms'])==set(names), 'two arms')
    require(len({row['train'] for row in h['arms'].values()})==1,'training index digest')
    retained={'fashion_subset.zip':h['subset']}
    expected_fields={'normal','zero_state','swapped_state','test_original_pixels'}
    values,files,backings=[],[],[]
    per_arm={}
    for x in r['arms']:
        key=x['kind']
        src=h['arms'][key]
        require([s for s,_ in src['validation']]==[0,50,100] and
                min(src['validation'],key=lambda v:(v[1],v[0]))[0]==src['step']==100 and src['gates']==10,'historical selection and qualification')
        require(src['test']['images']==256 and src['test']['pixels']==256*28*28,'historical denominator')
        retained[key+'.pt']=src['checkpoint']
        retained[key+'.reload_reference.pt']=src['reload_reference']
        require(src['private_reconstructions']==[x['original']['bytes'],x['original']['sha256']], 'matching V1 snapshot')
        require(x['all_four_tensors_bitwise_equal'] and set(x['tensor_value_sha256'])==expected_fields,'reported equality')
        values.extend(x['tensor_value_sha256'].values())
        wire=[x[k]['bytes'] for k in ('original','compact')]
        require(x['original']['sha256']!=x['compact']['sha256'] and wire[0]>128*1024>wire[1], 'distinct serializations and cap')
        storage=[]
        for phase,n in [('original',256),('compact',8)]:
            fields=x[phase+'_storage_bytes']
            require(fields=={k:n*28*28*4 for k in expected_fields},'backing geometry')
            storage.append(sum(fields.values()))
        require(all(u>v for u,v in zip(wire,storage)), 'serialized sizes')
        files.append(wire)
        backings.append(storage)
        per_arm[key]=dict(snapshot_B=saved(*wire),overhead_B=[u-v for u,v in zip(wire,storage)],
                          margin_B=128*1024-wire[1],historical_test_mse=src['test']['mse'],selected_step=src['step'])
    require(len(set(values))==7 and len({row['tensor_value_sha256']['test_original_pixels'] for row in r['arms']})==1,'only the original-pixel field repeats')
    require(retained==d['retained'] and len(retained)==5,'five retained members')
    require(d['synthetic']==dict(compact_storage_bytes=backings[0][1],original_storage_bytes=backings[0][0],tensor_bytes_unchanged=True),'synthetic control')
    a1,a2=d['archives']
    require(a1==h['archive'] and a1[1]==base['original_private_archive_sha256'] and a2[1]!=a1[1],'private ZIP pins')
    cap=r['unchanged_cap_bytes']
    require(a1[0]>cap==4*1024**2>a2[0], 'ZIP cap')
    require(d['manifest']==dict(original_private_zip_bytes=a1[0],compact_private_zip_bytes=a2[0],unchanged_cap_bytes=cap,
             compact_zip_sha256=a2[1],each_compact_pt_bytes=files[0][1],each_tensor_storage_bytes=8*28*28*4,
             actual_eight_tensor_bytes_pixels_and_indices_unchanged=True,other_zip_members_byte_identical=5,original_outer_exit_code=h['outer_exit']),'publication summary')
    require(files[0][1]==files[1][1],'equal new file sizes')
    fixed=sum(x[0] for x in retained.values())
    snaps=list(map(sum,zip(*files)))
    raw=[fixed+x for x in snaps]
    return dict(source=dict(blobs=len(a)+len(b)+len(c),v1_tree_if_regular=old,v2_tree_if_regular=gitdir(b)[0],
                            historical_bundle=bundle,freeze_inputs=d['freeze_n'],execution_inputs=d['freeze_n']+1),
                v1_outer_exit=h['outer_exit'],v2=exe,ordered_test_indices=[len(test),8],arms=per_arm,
                reported_tensor_pairs=len(values),distinct_value_digests=len(set(values)),backings_B=saved(*map(sum,zip(*backings))),
                snapshot_files_B=saved(*snaps),retained_members_B=fixed,retained_model_checkpoints_B=sum(h['arms'][k]['checkpoint'][0] for k in names),
                uncompressed_members_B=saved(*raw),zip_B=saved(a1[0],a2[0]),zip_margin_B=[cap-a1[0],cap-a2[0]],
                private_zip_read_locally=False,additional_model_evaluations=0)
if __name__=='__main__':
    data=json.loads(Path(__file__).with_name('projection498.json').read_text())
    print(json.dumps(verify(data),sort_keys=True,indent=2))
