"""Post-R operator installation of35 committed originals, not model scoring.

The root operator supplies original bytes only after G/R actual admission.
This code does not fetch a target source, start another job, or select data.
The prior private window operator and source-transfer IO are disclosed.
"""
import base64
from pathlib import Path
from pp_io import external,parse,pin,write,save
from pe_contract import EPISODES,PARTICIPANTS,digest


def install(packet_pin,history_pin,public,freeze,genproof,*,output,guard):
    if genproof.get('independent_full_payload_readback_passed') is not True:
        raise ValueError('Complete independently successful R precedes private packet access')
    out=Path(output);out.mkdir(parents=False,exist_ok=False)
    events=[];accepted={};raw=None;history=None;failed=None
    try:
        history=parse(external(history_pin,2<<20))
        if (history['schema']!='ndu.modal4.n7.operator-transfer-history.v2'
                or history['model_freeze_identity']!=freeze['identity']
                or history['generation_result']!=genproof['generation_result']
                or history['independent_readback_result']!=genproof['independent_readback_result']
                or history['source_return_originals_fully_verified_by_root'] is not True
                or history['accepted_distinct_originals']!={'descriptors':7,'payloads':28}
                or history['source_host']!='desktop' or history['destination_host']!='rog'
                or history['target_sources_acquired_for_transfer_after_R_terminal'] is not True
                or history['scientific_generation_before_target_transfer'] is not True
                or history['global_never_exposed_claim'] is not False
                or history['model_update_or_test_reselection']!=0):
            raise ValueError('Explicit actual root operator release; historical exposure is not erased')
        attempts=history['source_attempt_history']
        if (type(attempts) is not list or not 35<=len(attempts)<=1024
                or len(history['accepted_source_originals'])!=35):
            raise ValueError('Bounded complete source attempt history and35 accepted distinct originals')
        attempt_by_id={}
        for number,a in enumerate(attempts,1):
            if a['id']!=number or a['status'] not in ('RETURNED','FAILED','UNKNOWN'):
                raise ValueError('Actual transport failures/unknowns remain explicit')
            attempt_by_id[number]=a
        expected={}
        for item in history['accepted_source_originals']:
            key=(item['index'],item['mode'])
            if (key in expected or key[0] not in range(7) or key[1] not in range(-1,4)
                    or item['episode_id']!=EPISODES[key[0]]):
                raise ValueError('One accepted original for each fixed video/descriptor/modality')
            a=attempt_by_id[item['accepted_attempt_id']]
            if (a['status']!='RETURNED' or (a['index'],a['mode'])!=key or a['source']!=item['source']
                    or a['tool_return_original']!=item['tool_return_original']):
                raise ValueError('Each accepted distinct original points to its actual retained complete source return')
            expected[key]=item['source']
        if set(expected)!={(i,m) for i in range(7) for m in range(-1,4)}:
            raise ValueError('No partial or substituted target cohort')
        events.append({'operation':'operator_packet_read','pin':packet_pin})
        raw=external(packet_pin,4<<20);packet=parse(raw)
        if (packet['schema']!='ndu.modal4.n7.operator-private-packet.v2'
                or packet['model_freeze_identity']!=freeze['identity']
                or packet['independent_readback_result']!=genproof['independent_readback_result']
                or packet['operator_history']!=history_pin or len(packet['files'])!=35):
            raise ValueError('Exact authorized private packet, without alternate content')
        rows=[{'episode_id':e,'files_root':str(out/('row%02d'%i))} for i,e in enumerate(EPISODES)]
        bodies={}
        for item in packet['files']:
            guard();key=(item['index'],item['mode'])
            if key in bodies or key not in expected or item['source']!=expected[key]:
                raise ValueError('Every packet original is the actual accepted source return')
            body=base64.b64decode(item['data_base64'],validate=True)
            if pin(body)!={k:expected[key][k] for k in ('bytes','sha256')}:
                raise ValueError('All original source bytes and SHA, no reconstruction')
            bodies[key]=body
        if set(bodies)!=set(expected):raise ValueError('All35 complete private packet originals')
        for i,row in enumerate(rows):
            descriptor_raw=bodies[i,-1];descriptor=parse(descriptor_raw)
            if (pin(descriptor_raw)!=public['rows'][i]['private_descriptor_commitment']
                    or set(descriptor)!={'row','source','targets','trace','partial_source'}
                    or descriptor['row']['id']!=EPISODES[i]
                    or descriptor['row']['participant_id']!=PARTICIPANTS[i]
                    or descriptor['source']['window_identity']!=public['rows'][i]['window_identity']
                    or digest(descriptor['source'])!=public['rows'][i]['source_asset_identity']):
                raise ValueError('Private descriptor matches the pre-generation committed public window')
            members=descriptor['targets']
            if len(members)!=4:raise ValueError('Four original target member descriptors')
            for m,member in enumerate(members):
                if (set(member)!={'name','bytes','sha256'} or member['name']!='private/targets/%d.raw'%m
                        or pin(bodies[i,m])!={k:member[k] for k in ('bytes','sha256')}):
                    raise ValueError('Original member name and exact bytes; destination mapping is separate')
            row['source_payload_members']=members
            target_root=Path(row['files_root']);target_root.mkdir();(target_root/'targets').mkdir()
            for m in range(-1,4):
                guard();destination=target_root/('TARGET_RETURN.original.json' if m==-1 else 'targets/%d.raw'%m)
                events.append({'operation':'create_only_before_write','index':i,'mode':m,'destination':str(destination)})
                rec=write(destination,bodies[i,m]);accepted[i,m]=rec
                events.append({'operation':'create_only_full_readback_return','index':i,'mode':m,'record':rec})
            row['descriptor']=accepted[i,-1];row['payloads']=[accepted[i,m] for m in range(4)]
        release={'schema':'ndu.modal4.n7.target-release-binding.v2',
            'model_freeze_identity':freeze['identity'],'target_rows':rows,
            'source_operator_history':history_pin,
            'generation_result':genproof['generation_result'],
            'independent_readback_result':genproof['independent_readback_result']}
        result={'schema':'ndu.modal4.n7.target-install-result.v2','passed':True,
            'model_freeze_identity':freeze['identity'],'generation_result':genproof['generation_result'],
            'independent_readback_result':genproof['independent_readback_result'],
            'accepted_distinct_originals':{'descriptors':7,'payloads':28},
            'operator_history':history,'operator_packet':packet_pin,
            'destination_full_readbacks':35,'local_packet_originals_validated':35,
            'scientific_decode_score_model_calls':0,'release_binding':release,
            'scope':'Post-R transfer/install; original window-operator exposure and source attempts remain separate.'}
        save(out/'INSTALL_RESULT.json',result)
        return result
    except BaseException as exc:
        failed={'type':type(exc).__name__,'message':str(exc)}
        raise
    finally:
        save(out/'INSTALL_PREFIX.json',{'failed':failed,'events':events,
            'accepted_destinations':[{'index':i,'mode':m,'record':v} for (i,m),v in accepted.items()],
            'operator_history_read':history is not None,'packet_read_returned':raw is not None,
            'no_automatic_retry':True,'source_attempt_history_not_collapsed_to_unique_count':True})
