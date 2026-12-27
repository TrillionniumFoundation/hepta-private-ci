"""Seven fixed identity HEADs and one explicit bounded Range window at a time.

The original PTS, resampling, mask, packing and eight codec calls are reused
unchanged. The old P25/P30 selector and old Range-recovery seed are not used.
"""
from hashlib import sha256
import re
import time
from urllib.error import HTTPError
from urllib.request import Request,ProxyHandler,HTTPSHandler,build_opener
from fresh_io import canonical
from range_file import NoRedirect,header_return,AvRangeProxy,error
from range_resumable import ResumableRangeCache
from range_window_once import Captures,CodecRecorder,extract_retained
from pp_contract import EPISODES,PARTICIPANTS,PROFILE,WINDOW_RULE,freeze,digest,inventory
from pp_selection import validate_plan


def public_plan(selected,private_pin):
    return {'schema':'ndu.modal4.prospective-public-window-plan.v2',
        'window_rule':WINDOW_RULE,'model_freeze_identity':selected['model_freeze_identity'],
        'metadata_identity':selected['metadata_identity'],'private_plan_commitment':private_pin,
        'selection_identity':selected['identity'],'rows':selected['public_rows'],
        'annotation_or_target_text_in_this_manifest':False,'new_media_or_encoder_calls':0}


def admit_public_plan(value,metadata,model_freeze):
    inventory(metadata);freeze(model_freeze)
    if (value['schema']!='ndu.modal4.prospective-public-window-plan.v2'
            or value['model_freeze_identity']!=model_freeze['identity']
            or value['metadata_identity']!=digest(metadata) or value['window_rule']!=WINDOW_RULE
            or value['annotation_or_target_text_in_this_manifest'] is not False
            or len(value['rows'])!=7):
        raise ValueError('Actual pre-acquisition seven-window public plan')
    for i,r in enumerate(value['rows']):
        raw=dict(r);wid=raw.pop('window_identity')
        if (r['ordinal']!=i or r['episode_id']!=EPISODES[i] or r['participant_id']!=PARTICIPANTS[i]
                or r['source_url']!=metadata['rows'][i]['source_url'] or digest(raw)!=wid):
            raise ValueError('Fixed video, source URL and exact selected window')
    return value


def head_sources(public,metadata,model_freeze,*,output,producer_identity):
    admit_public_plan(public,metadata,model_freeze)
    opener=build_opener(ProxyHandler({}),HTTPSHandler(),NoRedirect())
    heads=[];attempts=[];returned_headers=[];failure=None
    try:
        for i,row in enumerate(public['rows']):
            output.check()
            request={'ordinal':i,'episode_id':EPISODES[i],'method':'HEAD','url':row['source_url'],
                'headers':{'Accept-Encoding':'identity','User-Agent':'hepta-prospective-seven/2'},
                'socket_timeout_seconds':20,'redirects_allowed':False,'body_reads':0}
            output.record('head_intent',request);attempts.append(request)
            response=None;returned=None;error_value=None
            try:
                try:response=opener.open(Request(request['url'],method='HEAD',headers=request['headers']),timeout=20)
                except HTTPError as exc:response=exc
                returned=header_return(response,request)
                record=output.record('head_return',returned)
                returned_headers.append(record)
                h=returned['headers'];length=h['Content-Length'];etag=h['ETag']
                if (returned['status']!=200 or returned['final_url']!=request['url']
                        or len(length)!=1 or not re.fullmatch(r'[1-9][0-9]*',length[0])
                        or not 0<int(length[0])<=32<<30 or len(etag)!=1
                        or not re.fullmatch(r'"[^"\r\n]+"',etag[0]) or etag[0].startswith('W/')
                        or h['Content-Type']!=['video/mp4'] or h['Content-Encoding'] not in ([],['identity'])
                        or h['Transfer-Encoding'] or h['Content-Range'] or h['Location']):
                    raise ValueError('Exact status/URL/size/strong ETag/media headers before any GET')
                source={'episode_id':row['episode_id'],'url':row['source_url'],'bytes':int(length[0]),
                    'etag':etag[0],'publisher_md5':row['publisher_md5'],'selection_index':i,
                    'selection_sha256':digest(public),'HEAD_sha256':record['sha256'],
                    'window_identity':row['window_identity'],'full_media_MD5_verified':False,
                    'complete_media_SHA256_known':False}
                heads.append({'source':source,'original_return':record,'original_headers':returned})
            except BaseException as exc:
                error_value=error(exc);raise
            finally:
                close_error=None
                if response is not None:
                    try:response.close()
                    except BaseException as exc:close_error=error(exc)
                output.record('head_terminal',{'request':request,'header_returned':returned is not None,
                    'error':error_value,'close_error':close_error,'body_reads':0,'automatic_retry':False})
                if close_error is not None and error_value is None:raise OSError(str(close_error))
        result={'schema':'ndu.modal4.prospective-seven-head-result.v2','complete':True,
            'public_plan_identity':digest(public),'model_freeze_identity':model_freeze['identity'],
            'producer_identity':producer_identity,'heads':tuple(heads),'attempted':7,'returned':7,
            'network_body_reads':0,'replacements_or_retries':0}
        output.json('RESULT.json',result)
        return result
    except BaseException as exc:failure=error(exc);raise
    finally:
        output.json('HEAD_PREFIX.json',{'attempts':attempts,'returned_headers':returned_headers,
            'accepted':heads,'error':failure,'network_body_reads':0,
            'unknown_remote_effect_for_unreturned_request':len(attempts)>len(returned_headers)})


def run_window(index,selected,public,heads,metadata,model_freeze,*,av,np,codec,output,producer_identity):
    if type(index) is not int or index not in range(7):raise ValueError('One frozen video ordinal0..6')
    validate_plan(selected,metadata,model_freeze);admit_public_plan(public,metadata,model_freeze)
    if (heads['schema']!='ndu.modal4.prospective-seven-head-result.v2' or heads['complete'] is not True
            or heads['public_plan_identity']!=digest(public) or heads['model_freeze_identity']!=model_freeze['identity']
            or len(heads['heads'])!=7 or heads['attempted']!=7 or heads['returned']!=7
            or public['selection_identity']!=selected['identity']):
        raise ValueError('Previously completed fixed seven-source HEAD phase')
    row=selected['private_rows'][index];source=heads['heads'][index]['source'];public_row=public['rows'][index]
    if (row['id']!=EPISODES[index] or row['source_url']!=source['url']
            or source['episode_id']!=row['id'] or source['selection_index']!=index
            or source['window_identity']!=public_row['window_identity']
            or source['selection_sha256']!=digest(public)
            or digest(row)!=public_row['private_selected_row_commitment']):
        raise ValueError('Exact private row/public commitment/HEAD source')
    keep=Captures(output);cache=None;proxy=None;returned=None;failure=None
    recorded_codec=CodecRecorder(codec,keep)
    try:
        keep.capture('fixed_private_selected_window',row)
        output.json('private/SELECTED_WINDOW.json',row)
        cache=ResumableRangeCache(source,output,seed=None)
        proxy=AvRangeProxy(av,cache)
        virtual='range-pinned:'+row['id']
        keep.capture('extract_request',{'virtual_path':virtual,'row':row,'source':source})
        returned=extract_retained(virtual,row,proxy,np,recorded_codec,output.check,keep)
        observed,targets,trace=returned
        if (len(observed)!=4 or len(targets)!=4 or any(type(v) is not bytes for v in (*observed,*targets))
                or proxy.open_attempts!=2 or proxy.open_returns!=2
                or recorded_codec.attempts!=8 or len(recorded_codec.returns)!=8):
            raise ValueError('Original complete video/audio extraction and eight codec returns')
        for actual,mode,raw in zip(recorded_codec.returns,list(range(4))*2,targets+observed):
            if actual['mode']!=mode or actual['raw_sha256']!=sha256(raw).hexdigest() or actual['value'][0] is not True:
                raise ValueError('Original returned payload and decoder binding')
        inputs=[output.put('public/observed/%d.raw'%m,raw) for m,raw in enumerate(observed)]
        target_records=[output.put('private/targets/%d.raw'%m,raw) for m,raw in enumerate(targets)]
        private={'row':row,'source':source,'targets':target_records,'trace':trace,'partial_source':cache.state()}
        private_record=output.put('private/TARGET_RETURN.json',canonical(private))
        public_manifest={'schema':'ndu.modal4.prospective-observed-window.v2','ordinal':index,
            'episode_id':EPISODES[index],'participant_id':PARTICIPANTS[index],
            'source_asset_identity':digest(source),'window_identity':public_row['window_identity'],
            'public_producer_identity':digest(producer_identity),'inputs':inputs,
            'private_target_commitment':{k:private_record[k] for k in ('bytes','sha256')},
            'selection_identity':selected['identity'],'public_plan_identity':digest(public),
            'model_freeze_identity':model_freeze['identity'],'producer_identity':producer_identity,
            'original_extraction_and_codec_source_commit':'2d8e6e5cf45015a10f863017a2c2326cb463ebae',
            'annotations_or_target_paths_in_manifest':False,'new_encoder_calls':0,
            'transport_scope':'exact HTTPS ranges/strong ETag; whole media SHA and publisher MD5 unverified'}
        public_record=output.json('public/OBSERVED_MANIFEST.json',public_manifest)
        result={'schema':'ndu.modal4.prospective-window-result.v2','complete':True,'ordinal':index,
            'episode_id':EPISODES[index],'source':source,'producer_identity':producer_identity,
            'model_freeze_identity':model_freeze['identity'],'public_manifest':public_record,
            'private_descriptor':private_record,'actual_media_windows_extracted':1,
            'container_opens_attempted':2,'container_opens_returned':2,
            'codec_decode_attempted':8,'codec_decode_returned':8,'cache':cache.state(),
            'new_encoder_calls':0,'new_window_selector_calls':0,'reselection':False,
            'operator_private_preparation':True,'generator_target_accesses':0}
        output.json('RESULT.json',result)
        return result
    except BaseException as exc:failure=exc;raise
    finally:
        if proxy is not None:
            try:proxy.close_all()
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note('Additional virtual close failure: '+repr(exc))
        prefix={'capture_index':keep.index,'source':source,'cache':None if cache is None else cache.state(),
            'container_opens_attempted':None if proxy is None else proxy.open_attempts,
            'container_opens_returned':None if proxy is None else proxy.open_returns,
            'codec_decode_attempted':recorded_codec.attempts,'codec_decode_returned':len(recorded_codec.returns),
            'extract_returned':returned is not None,'partial_decoder_counts_unknown':returned is None,
            'error':None if failure is None else error(failure),'new_encoder_calls':0}
        try:output.json('ACTUAL_PREFIX.json',prefix)
        except BaseException as exc:
            if failure is None:failure=exc
            else:failure.add_note('Additional prefix retention failure: '+repr(exc))
        if failure is not None:raise failure
