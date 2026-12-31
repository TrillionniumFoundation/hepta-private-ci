#!/usr/bin/env python3
"""Create-only delivery manifest after actual joint-JAR qualification."""
from pathlib import Path
import hashlib,json
D=Path(__file__).resolve().parent
def ref(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def put(p,v):
 with p.open('x') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 q=D/'qualification-final-r2/SUMMARY.json';s=json.loads(q.read_text());assert s['pass'] is True and s['all_seven_overlay_class_bytes_match'] is True
 assert s['current_unique_checks']==315 and s['original019_control_checks']==6
 assert len(s['groups'])==6 and all(v['pass'] for v in s['groups'].values()) and len(s['original019_controls'])==2
 delta=json.loads((D/'CLASS-DELTA.json').read_text());assert s['actual_final_jar']==delta['jar']
 manifest=json.loads((D/'SOURCE-MANIFEST.json').read_text());manifest['prior_manifest']=ref(D/'SOURCE-MANIFEST.json')
 manifest['owned_sources_and_tools']=[v for v in manifest['owned_sources_and_tools'] if not v['path'].endswith('/qualify_final_jar.py')]+[ref(D/'qualify_final_jar_r2.py'),ref(D/'finalize_freeze.py'),ref(D/'README.md')]
 for v in manifest['owned_sources_and_tools']:assert ref(v['path'])==v
 manifest['actual_joint_qualification']=ref(q);manifest['original_qualifier_reporting_failure_preserved']=ref(D/'qualification-final-r1/SUMMARY.json')
 put(D/'SOURCE-MANIFEST-r2.json',manifest)
 freeze={'schema':'hepta.flight020-protocol-close-freeze.v1','pass':True,'product_target_version_code':568766020,'parent':delta['parent'],'jar':delta['jar'],'overlay':delta['overlay'],'class_delta':ref(D/'CLASS-DELTA.json'),'class_entries':delta['classes'],'source_manifest':ref(D/'SOURCE-MANIFEST-r2.json'),'qualification':ref(q),'qualified_current_checks':315,'original019_control_checks':6,'qualifier':ref(D/'qualify_final_jar_r2.py'),'qualifier_inputs':ref(D/'QUALIFIER-INPUTS.json'),'all_other_parent_entries_byte_identical':True,'old_nonprivate_and_synthetic_members_preserved':True,'historical_failure_rewritten':False,'phone_operations':0,'signed':False,'installed':False,'ctrip_business_success_demonstrated':False,'original_failed_reports':[ref(D/'normal-build-r1/RESULT.json'),ref(D/'qualification-final-r1/SUMMARY.json')],'readme':ref(D/'README.md')}
 put(D/'FREEZE-FLIGHT020.json',freeze)
 handoff={k:freeze[k] for k in ('parent','jar','overlay','class_delta','source_manifest','qualification','qualified_current_checks','original019_control_checks','qualifier','qualifier_inputs','phone_operations','signed','installed','ctrip_business_success_demonstrated')}
 handoff.update(schema='hepta.flight020-protocol-close-handoff.v1',pass_=True,freeze=ref(D/'FREEZE-FLIGHT020.json'),changed_classes=[x['entry'] for x in delta['classes'] if x['kind']=='changed'],added_classes=[x['entry'] for x in delta['classes'] if x['kind']=='added'],qualification_argv=['/usr/bin/python3','-B',str(D/'qualify_final_jar_r2.py'),'--jar','<actual combined020 JAR>','--jar-sha256','<actual combined020 SHA256>','--inputs-sha256',freeze['qualifier_inputs']['sha256'],'--out','<new create-only HOST qualification directory>'])
 handoff['pass']=True;put(D/'HANDOFF.json',handoff)
 print(json.dumps({k:ref(D/k) for k in ['HANDOFF.json','FREEZE-FLIGHT020.json','SOURCE-MANIFEST-r2.json','CLASS-DELTA.json','qualify_final_jar_r2.py','qualification-final-r2/SUMMARY.json']}),flush=True)
if __name__=='__main__':main()
