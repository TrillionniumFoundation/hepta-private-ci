"""Independent byte, exact row-normalization and exported Q48-head audit.

No alpha compilation, Bayes recursion, E6 Actor or training is performed here.
Q48 head dot evaluations are new verification work and are counted explicitly.
"""
import gzip
import hashlib
import json
import resource
import struct
import time
import zipfile
from fractions import Fraction as F
from pathlib import Path


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def ceil_div(n,d):
    return -((-n)//d)


def interval(x):
    return (x.numerator*Q//x.denominator,ceil_div(x.numerator*Q,x.denominator))


def main():
    start=time.process_time()
    base=Path(__file__).resolve().parent
    data=Path('/tmp/wsp-alpha33-collected-7b12-v2/artifacts')
    protocol_raw=(base/'PROTOCOL.json').read_bytes()
    protocol=json.loads(protocol_raw)
    result=json.loads((data/'RESULT.json').read_bytes())
    collection=json.loads((base/'cloud_attempt/COLLECT_RESULT.private.json').read_bytes())['result']
    assert collection['state']=='COLLECTED' and collection['receipts']['release']['phase']=='released'
    assert collection['receipts']['observation']['submit_attempts']==1
    assert collection['intent']['source_sha256']==pin((base/'SOURCE.py').read_bytes())['sha256']
    assert result['completed'] is True and result['protocol']==pin(protocol_raw)
    assert (data/'SUMMARY.json').read_bytes()==(data/'RESULT.json').read_bytes()
    expected=set(protocol['artifacts'])|{'hepta-input-attestation.json','hepta-process-resources.json'}
    assert set(collection['artifact_manifest'])==expected|{'stdout','stderr'}
    for name,item in collection['artifact_manifest'].items():
        filename=name+'.log' if name in ('stdout','stderr') else name
        assert pin((data/filename).read_bytes())==dict(bytes=item['size'],sha256=item['sha256'])
    for name,item in protocol['source_files'].items():
        assert pin((base/name).read_bytes())==item
    archive=Path('/tmp/wsp-alpha-value-input-7b12-v2/ALPHA_INPUT.private.zip').read_bytes()
    assert pin(archive)==protocol['input_archive']
    with zipfile.ZipFile(Path('/tmp/wsp-alpha-value-input-7b12-v2/ALPHA_INPUT.private.zip')) as stream:
        manifest=json.loads(stream.read('MANIFEST.json'))
        assert pin(stream.read('MANIFEST.json'))==protocol['input_manifest']
        assert set(stream.namelist())==set(manifest['files'])|{'MANIFEST.json'}
        for name,item in manifest['files'].items():
            assert pin(stream.read(name))==item
        metadata=json.loads(stream.read('INPUT_METADATA.private.json'))
        model=json.loads(gzip.decompress(stream.read('model.json.gz')))
        world=json.loads(gzip.decompress(stream.read('world.json.gz')))
    attestation=json.loads((data/'hepta-input-attestation.json').read_bytes())
    resources=json.loads((data/'hepta-process-resources.json').read_bytes())
    assert attestation['all_file_bytes_verified_before_child'] is True
    assert attestation['all_file_bytes_unchanged_after_child'] is True
    assert attestation['files']==collection['intent']['private_input_files']
    assert attestation['router_binding']['task_id']==protocol['request_id']
    assert resources['code_sha256']==collection['intent']['source_sha256']
    assert resources['profile']==collection['intent']['colab_private_input_protocol']['process_profile']
    row_audit={}
    for label,tables in [('transition',[t['matrix'] for t in model['core']['tables']]),('confusion',[model['confusion']])]:
        corrections=[]
        for table in tables:
            for values in table:
                row=list(map(F,values));total=sum(row,F(0))
                assert total>0 and all(v>=0 for v in row)
                normalized=[v/total for v in row]
                correction=sum((abs(x-y) for x,y in zip(row,normalized)),F(0))
                assert sum(normalized,F(0))==1 and correction==abs(total-1)
                corrections.append(correction)
        maximum=max(corrections)
        assert all(F(entry['kernel_maximum_row_l1_change'][label])==maximum for entry in result['roots'])
        row_audit[label]=dict(rows=len(corrections),changed_rows=sum(bool(x) for x in corrections),
            maximum_exact_l1_correction=str(maximum),maximum_display=float(maximum),
            raw_rows_nonnegative=True,normalized_rows_exactly_stochastic=True)
    root_summaries=[]
    total_vectors=total_pairs=total_dots=total_terms=action_checks=certified=0
    max_vector_width=max_action_width=0
    for number,entry in enumerate(result['roots']):
        head=json.loads((data/entry['artifact']['file']).read_bytes())
        assert pin((data/entry['artifact']['file']).read_bytes())=={k:entry['artifact'][k] for k in ('bytes','sha256')}
        assert head['completed'] is True and head['all_vectors_exported'] is True
        assert head['dimensions']==33 and head['endpoints']==2 and head['scale']==Q
        assert head['root_index']==metadata['roots'][number]['state']
        assert head['root_fee']==metadata['roots'][number]['fee']
        vectors=[]
        for part_number,part in enumerate(head['parts']):
            assert part['file']=='ROOT%d_PART%d.q48le'%(number,part_number)
            raw=(data/part['file']).read_bytes()
            assert pin(raw)=={k:part[k] for k in ('bytes','sha256')}
            assert part['first_vector']==len(vectors)
            assert struct.unpack('<8sIHH',raw[:16])==(b'HPTA48V2',part['vectors'],33,2)
            assert len(raw)==16+528*part['vectors'] and 0<=part['vectors']<=5900
            for row in struct.iter_unpack('<66q',raw[16:]):
                pairs=list(zip(row[::2],row[1::2]))
                assert all(-24*Q<=a<=b<=Q and b-a in (0,1) for a,b in pairs)
                assert all(F(float(v)/Q)==F(v,Q) for pair in pairs for v in pair)
                vectors.append(pairs)
        assert len(head['parts'])==3 and len(vectors)==head['total_vectors']==entry['vectors']
        assert 33*len(vectors)==head['exact_fraction_statistics']['coefficients']
        cursor=0;root_node=None;previous=None
        for node in head['nodes']:
            token=(node['state'],F(node['fee']),node['depth'])
            assert previous is None or previous<token
            previous=token
            for action,group in sorted(node['actions'].items(),key=lambda x:int(x[0])):
                assert group['first_vector']==cursor and group['vectors']>0
                cursor+=group['vectors']
            if token==(head['root_index'],F(head['root_fee']),2):root_node=node
        assert cursor==len(vectors) and root_node is not None
        legal={str(i) for i,enabled in enumerate(world['masks'][head['root_index']]) if enabled}
        assert set(root_node['actions'])==legal
        beliefs=[[(Q*int(i==j),Q*int(i==j)) for j in range(33)] for i in range(33)]
        beliefs.append([interval(F(1,33))]*33)
        beliefs.append([tuple(pair) for pair in head['root_belief_Q48']])
        assert len(head['qualification'])==35
        root_certified=0;root_maximum_width=0;root_dots=0
        for index,(belief,reference) in enumerate(zip(beliefs,head['qualification'])):
            assert reference['belief']==index and set(reference['values'])==legal
            assert all(0<=a<=b<=Q and b-a in (0,1) for a,b in belief)
            assert sum(a for a,b in belief)<=Q<=sum(b for a,b in belief)
            values={}
            for action,group in root_node['actions'].items():
                dot_bounds=[]
                lo=group['first_vector'];hi=lo+group['vectors']
                for vector in vectors[lo:hi]:
                    lower=upper=0
                    for coeff,mass in zip(vector,belief):
                        corners=[x*y for x in coeff for y in mass]
                        lower+=min(corners)//Q
                        upper+=ceil_div(max(corners),Q)
                    assert 0<=upper-lower<924
                    max_vector_width=max(max_vector_width,upper-lower)
                    dot_bounds.append((lower,upper))
                    total_terms+=33;total_dots+=1;root_dots+=1
                bounds=(max(v[0] for v in dot_bounds),max(v[1] for v in dot_bounds))
                reference_pair=reference['values'][action]['Q48']
                assert bounds[0]<=reference_pair[0]<=reference_pair[1]<=bounds[1]
                assert reference_pair[1]-reference_pair[0] in (0,1)
                values[int(action)]=bounds
                root_maximum_width=max(root_maximum_width,bounds[1]-bounds[0])
                max_action_width=max(max_action_width,bounds[1]-bounds[0])
                action_checks+=1
            chosen=reference['action']
            robust=all(values[chosen][0]>bounds[1] if action<chosen else values[chosen][0]>=bounds[1]
                for action,bounds in values.items() if action!=chosen)
            root_certified+=robust;certified+=robust
        root_summaries.append(dict(root=number,complete_vectors=len(vectors),nodes=len(head['nodes']),
            root_action_groups={a:g['vectors'] for a,g in root_node['actions'].items()},
            root_Q48_dot_evaluations=root_dots,reference_action_enclosures=35*len(legal),
            certified_actions=root_certified,abstentions=35-root_certified,
            maximum_action_interval_Q48_units=root_maximum_width))
        total_vectors+=len(vectors);total_pairs+=33*len(vectors)
    assert total_vectors==result['counts']['compiled_vectors']==1029
    assert total_pairs==result['counts']['exact_coefficient_Q48_enclosure_checks']==33957
    assert action_checks==result['counts']['exact_action_value_equalities']==490
    output=dict(schema='hepta-alpha33-independent-collection-audit-v1',completed=True,
        source=pin(Path(__file__).read_bytes()),scientific_result=pin((data/'RESULT.json').read_bytes()),
        protocol=pin(protocol_raw),all18_official_files_verified=True,
        all9_fixed_coefficient_parts_verified=True,all6_empty_parts_present=True,
        source_and_input_closure_verified=True,official_one_submit_and_release_verified=True,
        root_results=root_summaries,kernel_row_correction=row_audit,
        maximum_vector_interval_Q48_units=max_vector_width,
        maximum_root_legal_action_interval_Q48_units=max_action_width,
        maximum_action_interval_exact_width=str(F(max_action_width,Q)),
        maximum_action_interval_display=float(F(max_action_width,Q)),
        exact_reference_Q48_intervals_enclosed=action_checks,
        exact_action_certifications=certified,conservative_abstentions=105-certified,
        counters=dict(complete_exported_vectors=total_vectors,complete_endpoint_pairs=total_pairs,
            new_Q48_head_dot_evaluations=total_dots,new_four_corner_products=4*total_terms,
            new_E6_Actor_calls=0,new_Bayes_recursions=0,new_alpha_compilations=0,
            new_native_calls=0,new_worlds=0,new_training_gradients=0),
        CPU_seconds=time.process_time()-start,
        scope='all frozen 105 root beliefs and all490 legal root actions; not all177 quality or whole control-tree native evaluation')
    body=(json.dumps(output,sort_keys=True,indent=2)+'\n').encode()
    with (base/'INDEPENDENT_COLLECTION_AUDIT.json').open('xb') as stream:stream.write(body)
    print(json.dumps(output,sort_keys=True))


Q=1<<48
if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_CPU,(60,90))
    main()
