"""Same fixed task boundaries and inert semantics; explicit saved-read lineage."""
from pathlib import Path
import h2_saved_contract as C
import h2_saved_io as io
import recovery_contract as R
from recovery_stream import verify_blob


def run_task(kind,task,plan,index,journal,checkpoint):
    io.require(task['id'] in R.FRESH_IDS and task['kind']==kind,
        'only the 130 explicitly declared new saved-data consumers')
    root=Path(plan['binding']['math_root'])/'evidence'
    count=raw_bytes=compressed_bytes=chunks=raw_chunks=0
    if kind=='cas':
        names=sorted(index['blobs'])
        for ordinal in range(task['begin'],task['end']):
            checkpoint();name=names[ordinal];p=index['blobs'][name]
            journal.put({'kind':'cas_request','ordinal':ordinal,'sha256':name,'descriptor':p})
            report,_=verify_blob(root,p,index['blobs'],checkpoint,retain=False)
            journal.put({'kind':'cas_return','ordinal':ordinal,'sha256':name,
                'raw':report['raw'],'compressed':report['compressed']})
            count+=1;raw_bytes+=report['raw']['bytes'];compressed_bytes+=report['compressed']['bytes']
            chunks+=report['compressed_chunks'];raw_chunks+=report['raw_chunks']
        actual={'files':count,'raw_bytes':raw_bytes,'compressed_bytes':compressed_bytes}
        transport={'kind':'whole-pin-stream','cache_bytes_cap':0,'whole_raw_materialized':False,
            'stream_block_bytes':R.STREAM_BYTES,'compressed_chunks':chunks,'raw_chunks':raw_chunks}
    elif kind=='comparison':
        for ordinal in range(task['begin'],task['end']):
            checkpoint();p=index['comparisons'][ordinal]
            journal.put({'kind':'comparison_request','ordinal':ordinal,'descriptor':p})
            raw=io.read(root/p['name'],C.FILE_CAP,p);value=io.decode(raw,C.FILE_CAP)
            journal.put({'kind':'comparison_return','ordinal':ordinal,'descriptor':p,'original':value})
            io.require(value.get('passed') is True and value['typed_readback']['passed'] is True,
                'saved producer successful comparison; no new scientific computation')
            count+=1;compressed_bytes+=len(raw)
        actual={'files':count,'bytes':compressed_bytes}
        transport={'kind':'same-whole-comparison-json','cache_bytes_cap':0}
    elif kind=='graph':
        from recovery_evidence import Evidence
        from h2_saved_project import project
        view=Evidence(root,index,checkpoint);probe=io.unpack(plan['fixed_probe']['original'])
        nodes=visits=node_bytes=word_bytes=0
        try:
            for ordinal in range(task['begin'],task['end']):
                checkpoint();e=index['entries'][ordinal];g=None
                journal.put({'kind':'graph_request','ordinal':ordinal,'entry':e})
                try:
                    saved,g=view.graph(e);checked=g.validate()
                    journal.put({'kind':'graph_validation_return','ordinal':ordinal,'entry':e,'returned':checked})
                    io.require(checked.get('passed') is True,'full unchanged graph/alias/array validator')
                    value=project(e,g,probe)
                    journal.put({'kind':'graph_projection_return','ordinal':ordinal,'entry':e,'value':io.pack(value)})
                    count+=1;nodes+=checked['nodes'];visits+=checked['visits']
                    node_bytes+=sum(p['node_bytes'] for p in saved['graph']['parts'])
                    word_bytes+=checked['array_bytes']+checked['byte_value_bytes']
                except BaseException as exc:
                    journal.put({'kind':'graph_failed_prefix','ordinal':ordinal,'entry':e,
                        'error':{'type':type(exc).__name__,'message':str(exc)}})
                    raise
                finally:
                    if g is not None:g.close()
            actual={'files':count,'nodes':nodes,'visits':visits,'node_bytes':node_bytes,'word_bytes':word_bytes}
            transport={'kind':'unchanged-inert-graph-with-streamed-raw','cache_bytes_cap':R.GRAPH_CACHE_BYTES,
                'hits':view.raw_hits,'full_identity_misses':view.raw_misses,'raw_bytes_read':view.decompressed_bytes,
                'cache_cap_is_not_graph_live_memory_cap':True}
        finally:view.close()
    else:raise ValueError('Only original cas/graph/comparison kinds')
    io.require(io.exact(actual,task['declared']),'complete new read equals unchanged planned slice')
    return {'task':task,'actual':actual,'complete_slice':True,'transport':transport,
        'lineage':R.lineage(task['id']),'original_job_restarted':False,
        'new_model_native_codec_target_fd_ce_calls':0}
