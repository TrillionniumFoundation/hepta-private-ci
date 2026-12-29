"""Private operator selection from exact old CSV words, once after model freeze.

No caller may use this in the encoder, generator, critic, or post-test model
selection. Failure to find one of the seven fixed videos does not substitute
another video. This module performs no IO on import.
"""
import csv
import io
from fractions import Fraction as F
from hashlib import sha256
from fresh_private_window import PINS,FIELDS,timestamp
from pp_contract import inventory,freeze,digest,EPISODES,PARTICIPANTS,WEIGHTS,SPLITS,WINDOW_RULE,EXPOSURE


def select(metadata,model_freeze,annotation_raws):
    rows=inventory(metadata);freeze(model_freeze)
    if type(annotation_raws) is not dict or set(annotation_raws)!=set(PINS):
        raise ValueError('Exactly the two historically retained whole annotation CSV inputs')
    candidates={video:[] for video in EPISODES};counts={}
    for split,raw in annotation_raws.items():
        if type(raw) is not bytes or (len(raw),sha256(raw).hexdigest())!=PINS[split]:
            raise ValueError('Original complete CSV identity')
        reader=csv.DictReader(io.StringIO(raw.decode('utf8','strict'),newline=''))
        if reader.fieldnames is None or tuple(reader.fieldnames[-len(FIELDS):])!=FIELDS:
            raise ValueError('Original annotation column order')
        counts[split]=0
        for line,row in enumerate(reader,2):
            counts[split]+=1;video=row.get('video_id')
            if video in candidates:candidates[video].append((split,line,row))
    private=[];public=[]
    for ordinal,item in enumerate(rows):
        choices=[];expected_split=SPLITS[item['public_split']]
        for split,line,row in candidates[item['episode_id']]:
            if split!=expected_split or row['participant_id']!=item['participant_id']:
                raise ValueError('Frozen video/participant/split and annotation disagree')
            a,b=timestamp(row['start_timestamp']),timestamp(row['stop_timestamp'])
            text=row['narration'];raw=text.encode('utf8','strict')
            if b-a<F(6,5) or not 1<=len(raw)<=63 or any(c in text for c in '\r\n\0'):continue
            start=(a+b-1)/2;end=start+1
            if not (0<=a<start<end<b<=F(item['duration_word']) and min(start-a,b-end)>=F(1,10)):continue
            choices.append((a,row['narration_id'],line,row,start,end,raw))
        if not choices:raise ValueError('No legal window in fixed video; no replacement: '+item['episode_id'])
        _,narration_id,line,row,start,end,raw=min(choices,key=lambda x:(x[0],x[1]))
        selected={'id':item['episode_id'],'participant_id':item['participant_id'],
            'experimental_split':'prospective_frozen_method','source_group':item['participant_id'],
            'resolution':item['resolution_word'],'candidate_index':ordinal,
            'annotation':dict(row),'annotation_source_line':line,'annotation_source_split':expected_split,
            'window_start_seconds_exact':str(start),'window_end_seconds_exact':str(end),
            'target_utf8_hex':raw.hex(),'target_utf8_bytes':len(raw),'target_tokens_with_one_eos':list(raw)+[256],
            'source_url':item['source_url'],'publisher_md5':item['publisher_md5'],
            'video_query_offsets_seconds':('1/8','3/8','5/8','7/8'),
            'image_query_offset_seconds':'1/2','window_seconds':'1',
            'target_or_annotation_visible_to_generator':False}
        private.append(selected)
        visible={'ordinal':ordinal,'episode_id':item['episode_id'],'participant_id':item['participant_id'],
            'source_asset_id':item['source_asset_id'],'source_url':item['source_url'],
            'publisher_md5':item['publisher_md5'],'public_split':item['public_split'],
            'window_start_seconds_exact':str(start),'window_end_seconds_exact':str(end),
            'private_selected_row_commitment':digest(selected),'context_weight':str(WEIGHTS[ordinal]),
            'window_rule':WINDOW_RULE,'model_freeze_identity':model_freeze['identity']}
        visible['window_identity']=digest(visible);public.append(visible)
    result={'schema':'ndu.modal4.prospective-selected-private-windows.v2','window_rule':WINDOW_RULE,
        'model_freeze_identity':model_freeze['identity'],'metadata_identity':digest(metadata),
        'private_rows':tuple(private),'public_rows':tuple(public),'whole_CSV_rows_processed':counts,
        'operator_whole_CSV_reads':2,'target_quality_model_or_score_calls':0,'replacement':False,
        'exposure':EXPOSURE,'seven_videos_are_two_participant_clusters':True}
    result['identity']=digest(result)
    return result


def validate_plan(value,metadata,model_freeze):
    inventory(metadata);freeze(model_freeze)
    copied=dict(value);identity=copied.pop('identity',None)
    if (digest(copied)!=identity or value['schema']!='ndu.modal4.prospective-selected-private-windows.v2'
            or value['model_freeze_identity']!=model_freeze['identity']
            or value['metadata_identity']!=digest(metadata) or value['window_rule']!=WINDOW_RULE
            or len(value['private_rows'])!=7 or len(value['public_rows'])!=7
            or value['operator_whole_CSV_reads']!=2 or value['target_quality_model_or_score_calls']!=0
            or value['replacement'] is not False):
        raise ValueError('Whole original seven-window selector return')
    for i,(private,public) in enumerate(zip(value['private_rows'],value['public_rows'])):
        v=dict(public);wid=v.pop('window_identity',None)
        if (private['id']!=EPISODES[i] or private['participant_id']!=PARTICIPANTS[i]
                or private['candidate_index']!=i or public['episode_id']!=EPISODES[i]
                or public['context_weight']!=str(WEIGHTS[i])
                or digest(private)!=public['private_selected_row_commitment'] or digest(v)!=wid):
            raise ValueError('Original selected row and its public commitment')
    return value
