"""All typed original returns, without reconstructing executable classes."""
import hashlib
from pathlib import Path
from artifact_wire import parse_json,put,canonical

def verify(source,output,meter,complete_result):
    import n4_return_reader as reader
    import n4_fraction
    from learned_baseline import plain_saved
    registry=parse_json((Path(source)/'TYPED_REGISTRY.json').read_bytes())
    classes=registry['classes'];index=meter.final_index();counts=meter.record()
    if not (index['actual_returned_ids']==index['recorded_ids']==index['durable_ids']):
        raise ValueError('Actual/recorded/durable return IDs must converge')
    if counts['logging_errors'] or counts['open_call_ids'] or counts['pending_return_ids']:
        raise ValueError('No unresolved call or retention failure')
    expected={row['capture']:(int(k),row) for k,row in index['calls'].items()}
    names=sorted(meter.store.names);seen=set();rows=[];matched=False;error=None
    final=[x for x in names if x.endswith('_worker_complete_result')]
    if len(final)!=1:raise ValueError('Unique complete numerical result capture')
    try:
        for name,capture in reader.read_captures(Path(output)/'records',names):
            def walk(x):
                if x is None or type(x) in (str,bool):return
                if type(x) is int:
                    if abs(x).bit_length()>4096:raise ValueError('Recorded integer bound')
                    return
                if type(x) is list:
                    for v in x:walk(v)
                    return
                if type(x) is not dict:raise ValueError('Typed descriptor domain')
                if set(x)==n4_fraction.FIELDS:n4_fraction.decode(x);return
                if 'class' in x:
                    cls=x['class']
                    if cls not in classes or (classes[cls] is not None and [k for k,_ in x['fields']]!=classes[cls]):
                        raise ValueError('Exact qualified typed class/fields')
                for v in x.values():walk(v)
            walk(capture['value']);mf=capture['manifest']
            if name in expected:
                call_id,row=expected[name];meta=mf['computation_returned']
                if (meta['id']!=call_id or meta['role']!='actual_return_before_any_assert'
                    or any(meta[k]!=row[k] for k in ('operation','phase','case','parent'))
                    or mf['frame_sequence']!=row['frame_sequence']):raise ValueError('Original returned call identity')
                seen.add(call_id)
            if name==final[0]:
                if canonical(plain_saved(capture))!=canonical(complete_result):raise ValueError('Complete saved numerical summary differs')
                matched=True
            rows.append({'name':name,'frame_sequence':mf['frame_sequence'],'frame_sha256':mf['frame']['sha256'],
                'graph':mf['graph'],'arrays':len(capture['array_bytes']),'bytes_values':len(capture['byte_values'])})
        if seen!=set(index['actual_returned_ids']) or len(rows)!=meter.store.captures_retained or not matched:
            raise ValueError('Every actual returned value must have one typed readback')
    except BaseException as e:error={'type':type(e).__name__,'message':str(e)};raise
    finally:
        put(Path(output)/'TYPED_READBACK.json',canonical({'passed':error is None and matched,
            'captures_read':len(rows),'actual_returns_read':len(seen),'capture_rows':rows,
            'error':error,'new_model_or_native_calls':0,'registry':hashlib.sha256((Path(source)/'TYPED_REGISTRY.json').read_bytes()).hexdigest()}))
    return {'captures':len(rows),'calls':len(seen),'frames':meter.store.writer.frames_acknowledged}
