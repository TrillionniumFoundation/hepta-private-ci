"""Prepare a read-only data auditor; no candidate imports or computation."""
from pathlib import Path
import json,hashlib,ast,base64

B=Path('/workspace/scratch/29c21622cfa1')
O=B/'runtime_hia_isolated_readout_actual_review_v1'
P=B/'root_isolated_readout_actual'
ROOT='/home/qian-qi/work/ndu-isolated-readout-native-29c21622-20261226-v1'
source=(B/'runtime_hia_learned22_actual_review_recovered_v3/audit_saved_learned22_v3.py').read_text()
source=source.replace('/home/qian-qi/work/ndu-learned8-native-real-tree-29c21622-20261226-v1',ROOT)
source=source.replace('independent_readonly_review_v3','independent_readonly_review_v1').replace('ndu.learned22.readonly-audit.v3','ndu.isolated-readout.readonly-audit.v1')
start=source.index('def gradient_stats(');end=source.index('def native_exact(',start)
source=source[:start]+(O/'isolated_saved_checks.py.fragment').read_text()+source[end:]
replacements={
 '1a2b52a5da8-d253-37ab7':'1a2b5514aca-d253-3832d',
 '(("stdout",734),("stderr",0))':'(("stdout",732),("stderr",0))',
 '"bytes":492404,"sha256":"d1378c718ea1d24906cce28ed1cb593a16d056751a69d464e0ab34f6f3855d16"':'"bytes":693813,"sha256":"09736bd04544df4b206bdfe5630cf19c94d33550591ad2c3d35fa9b55d91c4f9"',
 '03253e0cebc3ce2bc28dc5c6e1d28ad0b205c8b3':'316842f40c4719b39180571e70905430775cbc4f',
 '525114895':'623978145',
 'b3b722812805ca7cb316b3b439656499dda72826c9b25076c9a8664634ffd1f6':'81d1265431a87107d415da2656e46a2a2de958d230ee8bf689bb392f41f015ad',
 '6602':'9849','4680':'6967','1922':'2882','2985':'4403',
 '"122 original native commands"':'"202 original native commands"',
 'set(range(1,123))':'set(range(1,203))',
 '"LINEARIZE":100':'"LINEARIZE":180',
 'isolated_new_readout_block_qualification=False':'isolated_new_readout_block_qualification=True',
 '1e-8+2e-5*max(abs(central),abs(row["analytic"]))':'2e-13+1e-4*max(abs(central),abs(row["analytic"]))',
 '"one_joint_tangent_two_steps":True':'"two_isolated_block_directions_two_steps_each":True',
 '"all_new_blocks_independently_certified":False':'"two_block_directional_checks_only_not_full_coordinates":True',
 'selectops={"restore_saved_baseline","tree_forward","tree_pullback","fixed_joint_direction","flatten_twenty_two_block_gradient","input_pullback","walsh_initial_pullback"}':'selectops={"tree_forward","tree_pullback","isolated_readout_directions","flatten_twenty_two_block_gradient","input_pullback","walsh_initial_pullback","native_objective_independent"}',
 'selectcases={"original428_and_compact_N2","zero_mix_compatibility","nonzero_base","same_owner_static"}':'selectcases={"fresh_base"}|{n+h+s for n in ("readout_mix","readout_potentials") for h in ("_h","_half") for s in ("_plus","_minus")}',
 'selected[key]={"value":inert(cap),"capture":name,"manifest":m,"array_contents":{k:dig(v) for k,v in cap["array_bytes"].items()}}':'decoded=inert(cap)\n                    if meta["operation"]=="native_objective_independent":\n                        decoded={**{k:decoded[k] for k in ("identity","recursive_ndu","external_ce","moments")},"tree_identity":decoded["tree"]["identity"]}\n                    selected[key]={"value":decoded,"capture":name,"manifest":m,"array_contents":{k:dig(v) for k,v in cap["array_bytes"].items()}}',
 'if name.endswith("_native_numeric_original"):native_rows.append(inert(cap))':'if name.endswith("_native_numeric_original"):\n                value=inert(cap);native_rows.append({**value,"audit_frame_sequence":m["frame_sequence"]})\n            if name.endswith("_isolated_scalar"):\n                value=inert(cap);key=("isolated_scalar",value["case"]);ck("Unique saved scalar "+value["case"],key not in selected)\n                selected[key]={"value":value,"capture":name,"manifest":m}',
 'row["passed"] and error<=bound)':'row["passed"] and error<=bound and row["minimum_signal_ratio"]==100 and row["signal_resolved"] and abs(row["analytic"])>=100*bound and abs(central)>=100*bound)',
 'tick("Exact words, scalar references and 22 gradient blocks finished")':'tick("Eight frozen graphs, four saved FD values and22 gradient blocks finished")',
}
for a,b in replacements.items():
 if a not in source:raise ValueError('Expected one predecessor fragment: '+a[:90])
 source=source.replace(a,b)
source=source.replace('ck("Linearize fields",len(qr)==9 and len(rr)==22)','ck("Linearize fields",len(qr)==9 and len(rr)==22 and rr[4]==str(i))')
source=source.replace('ck("VJP fields",len(qr)==6 and len(rr)==17)','ck("VJP fields",len(qr)==6 and len(rr)==17 and rr[4]==qr[2])\n            origin=int(qr[2]);ck("Fresh saved VJP handle",origin in requests and origin<i and requests[origin][0]["command"]=="LINEARIZE" and requests[origin][0]["request_sha256"]==qr[3] and returns[origin][1][5:7]==rr[5:7])')
needle='    put("NATIVE_RAW_BINDINGS.json",'
index=source.index(needle)
extra='''    objective_intervals=[]
    for cid,row in final["calls"].items():
        if row["operation"]=="native_objective_independent":
            objective_intervals.append({"id":int(cid),"case":row["case"],"start":saved_requests[int(cid)]["sequence"],"end":row["frame_sequence"]})
    groups=collections.Counter()
    for i,(request,qr) in requests.items():
        if request["command"]!="LINEARIZE":continue
        hit=[x for x in objective_intervals if x["start"]<request["audit_frame_sequence"]<returns[i][0]["audit_frame_sequence"]<x["end"]]
        ck("Fresh native objective interval "+str(i),len(hit)==1)
        groups[hit[0]["case"]]+=1
    ck("Nine fresh native20law objectives",len(groups)==9 and set(groups.values())=={20})
    put("NATIVE_FRESH_HANDLE_INTERVALS.json",{"objectives":objective_intervals,"linearize_by_case":dict(groups),"unique_linearize_handles":freq["LINEARIZE"],"no_worker_executed":True})
'''
source=source[:index]+extra+source[index:]
source=source.replace('def native_bind(rows,k):','def native_bind(rows,k):\n    saved_requests=globals()["requests"]')
source=source.replace('    report["saved_words"]=saved_words(selected,kernel)','    report["saved_words"]=saved_words(selected,kernel)\n    ck("Four FD2blocks2steps",{(x["block"],x["h"]) for x in kernel["full_NDU_fd"]}=={(b,h) for b in ("readout_mix","readout_potentials") for h in (.0625,.03125)} and len(kernel["full_NDU_fd"])==4)')
ast.parse(source);compile(source,'audit_saved_isolated_readout_v1.py','exec')
(O/'audit_saved_isolated_readout_v1.py').write_text(source)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def raw_tool(name):
 x=json.loads((P/name).read_text());return next(c['text'] for c in x['content'] if c['type']=='text')
pins={}
for name,local in [('source/SOURCE_MANIFEST.json',B/'root_isolated_readout_native_v1/source/SOURCE_MANIFEST.json'),('executor/EXECUTOR_MANIFEST.json',B/'root_isolated_readout_native_v1/executor/EXECUTOR_MANIFEST.json'),('first_qualification_v1/FILE_MANIFEST.json',O/'OUTER_FILE_MANIFEST.original.json'),('first_qualification_v1/science/FILE_MANIFEST.json',O/'SCIENCE_FILE_MANIFEST.original.json'),('ROOT_ACTUAL_PUBLICATION.json',P/'ROOT_ACTUAL_PUBLICATION.json'),('ROOT_INPUT_BINDING.json',P/'ROOT_INPUT_BINDING.json')]:pins[name]=pin(local.read_bytes())
oldcfg=json.loads((B/'runtime_hia_learned22_actual_review_recovered_v3/AUDIT_CONFIG.json').read_text())
cfg={'pins':pins,'normal_status_raw':raw_tool('OPERATOR_STATUS_TOOL_ORIGINAL.json'),'normal_logs_raw':raw_tool('OPERATOR_LOGS_TOOL_ORIGINAL.json'),'science_archive':json.loads((P/'originals/science.RECEIPT.json').read_text())['archive']['archive_record'],'outer_archive':json.loads((P/'originals/first_qualification_v1.OUTER_RECEIPT.json').read_text())['archive']['archive_record'],'limits':oldcfg['limits'],'original_job':'1a2b5514aca-d253-3832d','readonly_auditor_predecessor':{'source_path':str(B/'runtime_hia_learned22_actual_review_recovered_v3/audit_saved_learned22_v3.py'),'source_sha256':hashlib.sha256((B/'runtime_hia_learned22_actual_review_recovered_v3/audit_saved_learned22_v3.py').read_bytes()).hexdigest(),'key_before_value_decoder_retained':True,'not_replaying_previous_audit':True}}
(O/'AUDIT_CONFIG.json').write_text(json.dumps(cfg,sort_keys=True,separators=(',',':'))+'\n')
req={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-B',ROOT+'/INDEPENDENT_READONLY_AUDIT_v1.py',ROOT+'/INDEPENDENT_READONLY_AUDIT_CONFIG_v1.json'],'cwd':ROOT,'env':{'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'},'idempotency_key':'ndu-isolated-readout-independent-readback-29c21622-20261226-v1','cpu_quota_percent':100,'memory_max_bytes':2147483648,'nice':15,'timeout_seconds':300}
(O/'AUDIT_REQUEST.json').write_text(json.dumps(req,sort_keys=True,separators=(',',':'))+'\n')
transfer=[]
for name,remote in [('audit_saved_isolated_readout_v1.py','INDEPENDENT_READONLY_AUDIT_v1.py'),('AUDIT_CONFIG.json','INDEPENDENT_READONLY_AUDIT_CONFIG_v1.json'),('AUDIT_REQUEST.json','INDEPENDENT_READONLY_AUDIT_REQUEST_v1.json')]:
 raw=(O/name).read_bytes();transfer.append({'local':name,'remote':ROOT+'/'+remote,**pin(raw),'base64':base64.b64encode(raw).decode()})
(O/'AUDIT_TRANSFER.json').write_text(json.dumps(transfer,separators=(',',':'))+'\n')
print(json.dumps({'files':[{k:v for k,v in row.items() if k!='base64'} for row in transfer],'AST_compile_only':True,'candidate_calls':0},indent=2))
