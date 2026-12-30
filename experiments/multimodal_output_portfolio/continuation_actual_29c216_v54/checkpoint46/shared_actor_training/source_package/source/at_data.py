"""Whole prior extraction and complete new output bytes, never a DS rerun."""
from pathlib import Path
import at_contract as C
from wa_io import need,fields,parse,pin,raw_json,descriptor,read,name
from wa_chain import stage
from wa_graph import graph_check,visible

def extracted(result,receipt,check):
    er,files=stage(result,receipt,'extract',check)
    g=parse(files['GRAPH.json']);v=parse(files['VISIBLE_GRAPH.json']);t=parse(files['TEACHER.original_projection.json'])
    need(er['graph']==pin(files['GRAPH.json']) and er['visible_graph']==pin(files['VISIBLE_GRAPH.json'])
         and er['teacher']==pin(files['TEACHER.original_projection.json'])
         and g['visible_graph']==er['visible_graph'] and g['original_teacher']==er['teacher']
         and g['parent_source_manifest_sha256']==C.DS_MF and g['original_acceptance_and_owner_unchanged'] is True,
         'One full source-qualified extracted DS graph and immutable old teacher')
    checked=graph_check(g['rows']);need(v['rows']==visible(g['rows']),'Original reward-free projection')
    labels={}
    for i,(nodes,acts,_fees,_order) in enumerate(checked):
        row=t['rows'][i];need(row['index']==i and len(row['nodes'])==len(nodes),'Complete original teacher row')
        seen=set()
        for n in row['nodes']:
            k=n['key'];need(k in nodes and k not in seen and n['identity']==nodes[k]['identity']
                and n['original_choice'] in acts[k]
                and t['all_original_class_choices']['dynamic'][i][k]==n['original_choice'],
                'Original interval-max-lower label, not a newly claimed true argmax')
            seen.add(k);labels[(i,k)]=n['original_choice']
        need(seen==set(nodes),'All old teacher labels, including unfavorable rows')
    return er,files,g,v,t,checked,labels

def admit_training(data,args,store,check):
    fields(data,('schema','normal_contract','extract_result','extract_receipt','root_review'),'Training input')
    need(data['schema']==C.PROFILE+'.input','New fixed-W learning registration')
    raw=descriptor(data['root_review'],4<<20,check);r=parse(raw)
    fields(r,('schema','passed','source_manifest_sha256','input_identity','flags','actual_training'),'Root review')
    fields(r['flags'],C.FLAGS,'Five independent future root decisions')
    need(r['schema']==C.PROFILE+'.root-review' and r['passed'] is True
         and r['source_manifest_sha256']==args.source_sha
         and r['input_identity']==pin(raw_json({k:v for k,v in data.items() if k!='root_review'}))['sha256']
         and all(v is True for v in r['flags'].values()) and r['actual_training'] is None,
         'Actual extraction and new source reviewed before the single training request')
    store.write('ROOT_REVIEW.original.json',raw)
    pack=extracted(data['extract_result'],data['extract_receipt'],check)
    for n,b in pack[1].items():store.write('extract/'+n,b)
    oldroot=Path(data['extract_result']['path']).parent
    for n in ('OUTPUT_MANIFEST.json','RECEIPT.json'):store.write('extract/'+n,read(oldroot/n,4<<20,check))
    old=parse(pack[1]['evidence/producer_result.json'],allow_float=True)
    store.obj('ORDINARY_J_IDENTITY.json',{'schema':C.PROFILE+'.ordinary-J-identity',
        'original_producer_result':pin(pack[1]['evidence/producer_result.json']),
        'original_ordinary_endpoint':old['ordinary_endpoint'],'fixed_W':old['starting_W'],
        'original_head_sha256':old['fixed_head_sha256'],'ordinary_endpoint_recomputed':False,
        'old_ordinary_J_acceptance_rules_changed':False,'joint_W_training_claimed':False,
        'ordinary_saved_endpoint_unchanged':True,'ordinary_J_improvement_claimed':False})
    return pack

class TrainingFiles:
    def __init__(self,result_desc,receipt_desc,check):
        self.check=check;self.root=Path(result_desc['path']).parent;self.used={}
        need(Path(result_desc['path']).name=='RESULT.json' and receipt_desc['path']==str(self.root/'RECEIPT.json'),
             'One fixed complete training output namespace')
        rb=descriptor(result_desc,16<<20,check);cb=descriptor(receipt_desc,2<<20,check)
        self.result=parse(rb);self.receipt=parse(cb,allow_float=True)
        fields(self.receipt,('schema','kind','passed','error','preservation_errors','result','output_manifest',
            'source_manifest_sha256','new_DS_model_native_codec_calls','automatic_retry','durable_prefix_only_on_failure'),
            'Exact completed training receipt ABI')
        need(self.result['schema']==C.PROFILE+'.result' and self.result['passed'] is True
             and self.receipt['schema']==C.PROFILE+'.receipt' and self.receipt['kind']=='train'
             and self.receipt['passed'] is True and self.receipt['error'] is None
             and self.receipt['preservation_errors']==[] and self.receipt['result']==pin(rb),
             'Only complete successful training; failed prefixes remain failed')
        need(type(self.receipt['new_DS_model_native_codec_calls']) is int
             and self.receipt['new_DS_model_native_codec_calls']==0 and self.receipt['automatic_retry'] is False,
             'No science dispatch or automatic retry')
        mb=read(self.root/'OUTPUT_MANIFEST.json',4<<20,check);m=parse(mb)
        need(self.receipt['output_manifest']==pin(mb)
             and self.receipt['source_manifest_sha256']==pin((C.ROOT/'SOURCE_MANIFEST.json').read_bytes())['sha256'],
             'Published receipt commits to complete original output map and exact source')
        fields(m,('files','reserved_bytes','reserved_file_attempts','reservation_refunds'),'Whole output map')
        need(type(m['files']) is dict and len(m['files'])<=1024 and type(m['reserved_bytes']) is int
             and 0<=m['reserved_bytes']<=4<<30 and type(m['reserved_file_attempts']) is int
             and len(m['files'])<=m['reserved_file_attempts']<=1024 and m['reservation_refunds']==0,
             'Every writer and child attempt within the nonrefundable caps')
        need(m['reserved_bytes']+len(mb)+len(cb)<=4<<30
             and m['reserved_file_attempts']+2<=1024,'Final manifest and receipt also fit the same budget')
        self.files=m['files'];total=0
        for n,d in self.files.items():
            name(n);body=read(self.root/n,32<<20,check,d);total+=len(body)
            need(total<=m['reserved_bytes'],'Every actual byte reserved before write')
        names=set();dirs=set();count=0
        for p in self.root.rglob('*'):
            count+=1;need(count<=9218 and not p.is_symlink() and (p.is_file() or p.is_dir()),
                         'Bounded whole namespace without links or special nodes')
            if p.is_file():names.add(p.relative_to(self.root).as_posix())
            else:dirs.add(p.relative_to(self.root).as_posix())
        need(names==set(self.files)|{'OUTPUT_MANIFEST.json','RECEIPT.json'},'No missing or omitted output')
        expected_dirs=set()
        for n in names:
            pieces=n.split('/')
            for i in range(1,len(pieces)):expected_dirs.add('/'.join(pieces[:i]))
        need(dirs==expected_dirs,'Every directory accounted for by a complete member')
        need(self.raw('RESULT.json')==rb,'RESULT descriptor and whole output map are the same bytes')
        own=pin((C.ROOT/'SOURCE_MANIFEST.json').read_bytes())
        need(self.json('SOURCE_BEFORE.json')==self.json('SOURCE_AFTER.json')
             and self.json('SOURCE_BEFORE.json')['manifest']==own,'Same complete new source before/after')
        p=self.json('PROCESS.json',True)
        need(p['schema']==C.PROFILE+'.process' and p['passed'] is True and p['kind']=='train'
             and p['error'] is None and p['preservation_errors']==[] and p['automatic_retry'] is False
             and type(p['new_DS_model_native_codec_calls']) is int and p['new_DS_model_native_codec_calls']==0
             and p['resources']==C.LIMITS['train'] and p['owned_child_alive'] is False,
             'Successful parent and all owned arithmetic children closed')
    def raw(self,n):
        need(n in self.files,'Declared original training member')
        b=read(self.root/n,32<<20,self.check,self.files[n]);self.used[n]=self.files[n];return b
    def json(self,n,floats=False):return parse(self.raw(n),allow_float=floats)
