"""Complete one-store byte/type/alias/page audit; no model or codec replay.

A caller supplies the complete original store namespace and the semantic
consumer. Only the current decoded graph is owned here. The consumer must
not mistake a per-lane success for complete-N2 acceptance.
"""
from pathlib import Path
import gh_contract as OLD
import gh_io as io
from hl_retention import RetainedView
from mm4_typed import GraphView
import gain_dense as dense
from tl_saved_io import refs
from tl_page_reader import PageAudit


class LocalPages(PageAudit):
    def finish_for(self, names, endpoints):
        if set(self.admitted) != set(endpoints):
            raise ValueError('All and only this store fixed endpoint readbacks')
        observed = {n.removeprefix('evidence/') for n in names if n.startswith('evidence/readback_pages/')}
        if observed != self.files:
            raise ValueError('No unused or unbound complete local page file')
        return {'endpoints':self.admitted,'external_original_files':len(self.files),
                'original_report_graphs_reconstructed':len(endpoints),'model_or_codec_replay':0}


def audit_store(root, index_pin, run_identity, namespace, *, expected_endpoints,
                entry_cap, dense_cap, stencil_cap, consumer, check):
    """namespace maps ALL regular files relative to this store's parent.

The outer separately joins these pins to the complete original archive. This
function verifies the original INDEX/CAS/comparisons and every graph in order;
source-specific semantic joins are handed the actual decoded value exactly
once, after complete typed validation. No callback can grant archive admission.
"""
    root=Path(root); evidence=root/'evidence'
    index=io.read_json(evidence/'INDEX.json',OLD.FILE_CAP,index_pin)
    check('full94_complete_original_index',index['schema']=='ndu.active-mask.lossless-stencil-and-dense-tuple.v1'
        and index['run_identity']==run_identity and index['failed'] is False
        and index['complete_readback']['passed'] is True
        and 0<len(index['entries'])<=entry_cap and len(index['dense_tuples'])<=dense_cap
        and len(index['stencils'])<=stencil_cap,{'root':str(root),'captures':len(index['entries'])})
    expected={'evidence/INDEX.json':{k:index_pin[k] for k in ('bytes','sha256')}}
    view=RetainedView(evidence,index['blobs'])
    check('full94_unique_raw_byte_ledger',sum(p['bytes'] for p in index['blobs'].values())
        ==index['raw_unique_bytes']<=OLD.RAW_CAP,{})
    for digest,p in index['blobs'].items():
        check.guard()
        if digest!=p['sha256']:raise ValueError('Exact CAS key')
        view.raw(p)
        expected['evidence/blobs/'+digest+'.zlib']=p['compressed']
    for key,item in index['dense_tuples'].items():
        check.guard();original=dense.load_item(key,item,view.raw);del original
    # Original descriptor numbers follow first-use insertion order. INDEX JSON
    # sorts keys, so never infer the original filename from dict iteration.
    stencil_reports={}; stencil_files={}
    for number in range(len(index['stencils'])):
        name='evidence/entries/stencil_%d.json'%number
        if name not in namespace:raise ValueError('Every original numbered stencil file')
        original=io.read_json(root/name,OLD.FILE_CAP,namespace[name])
        key=original['key']
        if key in stencil_files or key not in index['stencils']:
            raise ValueError('One original numbered descriptor per stencil key')
        item=index['stencils'][key]
        if namespace[name]!=item['pin'] or any(original[k]!=item[k]
                for k in ('key','packet_identity','mode','graph')):
            raise ValueError('Original stencil descriptor, full pin and whole index')
        stencil_files[key]=name;expected[name]=item['pin']
    if set(stencil_files)!=set(index['stencils']):raise ValueError('Complete original stencil set')
    for key,item in index['stencils'].items():
        check.guard();g=dict(item['graph']);g['parts']=tuple(g['parts'])
        gv=GraphView(g,view.load_part)
        try:stencil_reports[key]=gv.validate()
        finally:gv.close()
    comparisons={p['sequence']:p for p in index['comparisons']}
    check('full94_complete_comparison_inventory',len(comparisons)==len(index['entries'])
        and set(comparisons)==set(range(1,len(index['entries'])+1)),{})
    pages=LocalPages(check,index,view,root,run_identity,stencil_reports)
    graphs={};totals={'nodes':0,'arrays':0,'array_bytes':0,'visits':0,'alias_refs':0};counts={}
    typed_reports=[]
    for pos,e in enumerate(index['entries'],1):
        check.guard()
        if e['sequence']!=pos or e['name']!='%06d.json'%pos:raise ValueError('Complete ordered capture sequence')
        expected['evidence/entries/'+e['name']]={k:e[k] for k in ('bytes','sha256')}
        expected['evidence/comparisons/%06d.json'%pos]=comparisons[pos]['pin']
        record,gv=view.graph(e)
        try:
            typed=gv.validate();value=gv.materialize()
            if (len(record['dense_instances'])>OLD.GRAPH_DENSE_INSTANCE_CAP or sum(
                index['dense_tuples'][p['key']]['count'] for p in record['dense_instances'])>OLD.GRAPH_DENSE_WORD_CAP):
                raise ValueError('Original per-graph complete dense envelope')
            value,expanded=dense.expand_inert(value,index['dense_tuples'],view.raw,record['dense_instances'])
            found=refs(value);wanted={p['instance']:p['key'] for p in record['stencil_instances']}
            cp=io.read_json(root/('evidence/comparisons/%06d.json'%pos),OLD.FILE_CAP,comparisons[pos]['pin'])
            check('full94_whole_typed_capture',record['run_identity']==run_identity
                and found==wanted and set(found)==set(range(len(found)))
                and all(k in index['stencils'] for k in found.values())
                and record['cross_boundary_aliases_rejected'] is True and cp['entry']==e
                and cp['passed'] is True and cp['dense_tuple_original_words_compared_before_ACK'] is True
                and cp['dense_tuple_instances']==len(record['dense_instances']),
                {'sequence':pos,'label':e['label'],'nodes':typed['nodes']})
            previous=record['reused_candidate_entry']
            if previous is not None:
                check('full94_exact_original_candidate_reuse',type(previous) is int and 1<=previous<pos
                    and graphs[previous]==record['graph'],{'sequence':pos,'origin':previous})
            if e['label']=='tl.pre_target_full_readback':pages.verify(e,value)
            pages.record(pos,record,typed,expanded);graphs[pos]=record['graph']
            typed_reports.append({'entry':pos,'typed':typed,'stencil_instances':len(found),
                                  'dense_tuple_expansion':expanded})
            consumer.ingest(e,value)
            if e['label'].endswith(('.return',':return')):counts[e['label']]=counts.get(e['label'],0)+1
            for k in totals:totals[k]+=typed[k]
        finally:gv.close()
        del value
    page_report=pages.finish_for(namespace,expected_endpoints)
    for n in pages.files:expected['evidence/'+n]=namespace['evidence/'+n]
    actual={n:p for n,p in namespace.items() if n.startswith('evidence/')}
    check('full94_exact_store_namespace',actual==expected,{'files':len(expected)})
    check('full94_original_return_counts',counts==index['return_counts'],{})
    # The original close report includes the final page-summary ACK graph too.
    prefix=[]
    for key,item in sorted(index['dense_tuples'].items()):
        prefix.append({'dense_tuple':key,'kind':item['kind'],'count':item['count'],
            'raw_bytes':item['raw']['bytes'],'complete_word_readback':True})
    for key in sorted(stencil_reports):prefix.append({'stencil':key,'typed':stencil_reports[key]})
    check('full94_complete_saved_close_reports',index['complete_readback']=={
        'passed':True,'reports':prefix+typed_reports,'complete_external_graphs':len(stencil_reports),
        'complete_dense_tuple_contents':len(index['dense_tuples']),
        'logical_captures':len(index['entries']),'model_or_codec_replays':0,'live_constructors':0},{})
    return {'index':index,'entry_map':{e['sequence']:e for e in index['entries']},
        'counts':counts,'typed_totals':totals,'pages':page_report,'files':len(expected),
        'semantic_consumer':consumer,'scope':'one complete retained Store, not the whole normal'}
