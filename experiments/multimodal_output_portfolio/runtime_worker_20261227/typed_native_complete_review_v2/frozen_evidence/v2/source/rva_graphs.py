"""Original ACK reader followed by full inert graph reconstruction only."""
import collections
from pathlib import Path
import rva_common as c
import rva_typed as typed
import n4_return_reader as reader

def read_all(science,index,old_readback,registry,module_pins,journal_pin,close_pin,result0):
    ix=reader._index(science/'records')
    c.check('full1433 ACK snapshot',ix['bytes']==journal_pin['bytes'] and ix['sha256']==journal_pin['sha256'] and ix['frame_count']==1433 and len(ix['captures'])==1111 and len(ix['events'])==322 and ix['durability_checkpoint']['sha256']==close_pin['sha256'])
    oldrows={v['name']:v for v in old_readback['capture_rows']}
    c.check('producer all1111 names',set(oldrows)==set(ix['captures']) and old_readback['passed'] and old_readback['error'] is None and old_readback['actual_returns_read']==610)
    calls={int(k):{'meta':v} for k,v in index['calls'].items()};native=[];snaps=[];graphs=[];requests=set();returns=set();snapshot_count=0;complete=None
    rr=reader.RecordReader(ix['path'])
    try:
        for name in sorted(ix['captures'],key=lambda n:ix['captures'][n]['frame_sequence']):
            c.gate();cap=reader._expand_capture(ix['captures'][name],ix,rr);mf=cap['manifest'];vis=typed.count_capture_nodes(cap)
            stack=[cap['value']];class_count=0
            while stack:
                x=stack.pop()
                if type(x) is int:
                    if abs(x).bit_length()>4096:raise ValueError('Original graph integer bound')
                elif type(x) is list:stack.extend(x)
                elif type(x) is dict:
                    if 'class' in x:
                        cls=x['class']
                        if cls not in registry['classes'] or (registry['classes'][cls] is not None and [k for k,_ in x['fields']]!=registry['classes'][cls]):raise ValueError('Original class fields differ: '+cls)
                        class_count+=1
                    if set(x)=={'module','source_file','sha256'}:
                        c.check('original inert module source',x['source_file'] in module_pins and x['sha256']==module_pins[x['source_file']]['sha256'])
                    stack.extend(x.values())
            value=typed.decode_capture(cap);old=oldrows[name]
            row0={'name':name,'frame_sequence':mf['frame_sequence'],'frame_sha256':mf['frame']['sha256'],'graph':mf['graph'],'arrays':len(cap['array_bytes']),'bytes_values':len(cap['byte_values'])}
            c.check('producer exact complete readback '+name,row0==old)
            graphs.append({**row0,**vis,'class_descriptors':class_count,'manifest_sha256':mf['frame']['manifest_sha256']})
            if name.startswith('call_'):
                parts=name.split('_');cid=int(parts[1]);kind=parts[2];c.check('call capture in final IDs',cid in calls);row=calls[cid];meta=mf['computation_returned'];expected=row['meta']
                c.check('full call metadata '+name,meta['id']==cid and all(meta[k]==expected[k] for k in ('operation','phase','case','parent')))
                if kind=='return':
                    c.check('return before assertion/durable identity '+name,meta['role']=='actual_return_before_any_assert' and mf['frame_sequence']==expected['frame_sequence'] and expected['capture']==name and expected['recorded'] and expected['durable'] and cid not in returns)
                    returns.add(cid);row['return']=value;row['return_frame']=mf['frame_sequence']
                else:
                    c.check('original request role '+name,kind=='request' and meta['role']=='before_actual_call' and meta['call_intent'] and meta['request']==name and meta['durable_before_call_required'] is False and cid not in requests)
                    requests.add(cid);row['request']=value;row['request_frame']=mf['frame_sequence']
            else:
                c.check('exact original snapshot name',name.startswith('snapshot_'));snapshot_count+=1;snaps.append((name,mf['frame_sequence'],value))
                if name.endswith('_native_numeric_original'):native.append((name,mf['frame_sequence'],value))
                if name.endswith('_worker_complete_result'):c.check('unique full result snapshot',complete is None);complete=value
            del cap,value
        events=[c.parse(rr.raw(loc,loc['sha256'])) for loc in ix['events']]
    finally:rr.close()
    c.check('all captures and call IDs complete',len(graphs)==1111 and returns==set(index['actual_returned_ids']) and len(requests)==290 and snapshot_count==211 and len(native)==167)
    c.check('all non-tick requests retained',requests=={cid for cid,v in calls.items() if v['meta']['operation']!='q_step'})
    for cid,row in calls.items():
        if cid in requests:c.check('request precedes full return '+str(cid),row['request_frame']<row['return_frame'])
        parent=row['meta']['parent']
        if parent is not None:c.check('nested actual return precedes parent '+str(cid),parent in calls and row['return_frame']<calls[parent]['return_frame'])
    c.check('complete original result snapshot exact',c.canonical(complete)==c.canonical(result0['body']['result']))
    c.check('events exact types/sequence',[e['event_sequence'] for e in events]==list(range(1,323)) and collections.Counter(e['tag'] for e in events)=={'call_intent':320,'final_actual_counts':1,'complete_return_index':1})
    fin=events[-1]['data'];c.check('final original return event IDs',fin['actual_returned_ids']==fin['recorded_ids']==fin['durable_ids']==index['actual_returned_ids'] and fin['calls']==index['calls'])
    c.jsonout('COMPLETE_TYPED_READBACK.json',{'passed':True,'captures':graphs,'calls':610,'requests':290,'snapshots':211,'events':322,'frames':1433,'ACK_groups':64,'complete_result_capture':next(x for x in graphs if x['name'].endswith('_worker_complete_result')),'unique_NPY_buffers':len(typed.ARRAY_CACHE),'unique_NPY_bytes':typed.ARRAY_BYTES,'source_classes_remain_inert':True})
    return calls,snaps,events,native
