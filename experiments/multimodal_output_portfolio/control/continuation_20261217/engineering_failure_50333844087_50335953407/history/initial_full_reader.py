import pathlib,zipfile,json,hashlib,zlib,xml.etree.ElementTree as E,collections
root=pathlib.Path('/dev/shm/hepta-ndu-repo-audit-failed-gates-20261218')
def ident(b): return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
for role in ('owner','cache'):
 p=root/role
 with zipfile.ZipFile(p/'original_artifact.zip') as z:
  infos=z.infolist(); data={}; identities={}
  for info in infos:
   parts=pathlib.PurePosixPath(info.filename).parts
   assert not info.is_dir() and not info.filename.startswith('/') and '..' not in parts and '\\' not in info.filename and info.flag_bits&1==0
   b=z.read(info); assert len(b)==info.file_size and zlib.crc32(b)&0xffffffff==info.CRC
   data[info.filename]=b; identities[info.filename]={**ident(b),'crc32':format(info.CRC,'08x')}
  assert len(data)==len(infos)
  m=json.loads(data['gate/artifact_manifest.json']); expected={'gate/'+n for n in m['files']}
  assert expected=={n for n in data if n.startswith('gate/') and n!='gate/artifact_manifest.json'}
  for n,st in m['files'].items(): assert {k:identities['gate/'+n][k] for k in st}==st
  checks=[]
  for line in data['workflow_metadata.sha256'].decode().splitlines():
   sha,path=line.split(None,1); name=pathlib.PurePosixPath(path.strip()).name
   assert name in ('workflow_steps.json','workflow_context.json') and identities[name]['sha256']==sha
   checks.append(name)
  assert set(checks)=={'workflow_steps.json','workflow_context.json'}
  r=json.loads(data['gate/execution_receipt.json']); cfg=json.loads(data[next(n for n in data if n.endswith('/RUN_ACTIONS.json'))]); snapshots={}
  for stage in ('before_test','final'):
   s=json.loads(data['gate/stages/'+stage+'/snapshot.json'])
   for pin in cfg['pins']:
    name=pin['path']; i=ident(data['gate/stages/'+stage+'/files/'+name])
    assert i==s['files'][name]['after']==s['files'][name]['before']
    assert all(i[k]==v for k,v in pin.items() if k!='path')
    assert data['gate/stages/'+stage+'/files/'+name]==data['gate/source/'+name]
   assert s['pinned_bytes_unchanged'] and s['worktree_clean'] and not s['tracked_changed'] and not s['untracked']
   snapshots[stage]={'pins':len(s['files']),'pinned_bytes_unchanged':True,'worktree_clean':True,'patch':s['patch']}
  for cmd in r['commands']:
   for stream in ('stdout','stderr'):
    pin=cmd[stream]; assert all(identities['gate/'+pin['path']][k]==v for k,v in pin.items() if k!='path')
  rt=E.fromstring(data['gate/junit.xml']); ts=list(rt.iter('testcase')); bad=[]; cats=collections.Counter()
  for t in ts:
   children=[x for x in t if x.tag in ('failure','error')]
   if children:
    text='\n'.join((x.text or '') for x in children); cat='SUN_LEN' if 'SUN_LEN' in text else 'missing_codex' if 'NotFound { name: "codex"' in text else 'unclassified_mock_zero_requests' if 'The server did not receive any request.' in text else 'other'
    cats[cat]+=1; bad.append({'attributes':t.attrib,'category':cat,'children':[{'tag':x.tag,'attributes':x.attrib,'text':x.text} for x in children]})
  assert int(rt.attrib['tests'])==len(ts) and int(rt.attrib['failures'])==len(bad)
  passed=[t.attrib for t in ts if not any(x.tag in ('failure','error','skipped') for x in t)]
  out={'schema':'hepta.failed-engineering-originals.independent-reception.v1','role':role,'archive':ident((p/'original_artifact.zip').read_bytes()),'all_members_crc_size_sha256_git_verified':True,'member_count':len(infos),'uncompressed_bytes':sum(i.file_size for i in infos),'gate_manifest_entries':len(m['files']),'all_gate_manifest_identities_match':True,'outer_members':sorted(n for n in data if not n.startswith('gate/')),'workflow_metadata_checksums_match':checks,'source_commit':r['source_commit'],'source_tree':r['source_tree'],'engineering_event_sha':r['engineering_event_sha'],'source_pin_count':len(cfg['pins']),'snapshots':snapshots,'commands':len(r['commands']),'command_stream_identity_checks':2*len(r['commands']),'all_recorded_process_groups_absent':all(c.get('group_absent') is True for c in r['commands']),'test_phase':r['phases']['just_test'],'fix_phase':r['phases']['just_fix'],'fmt_phase':r['phases']['just_fmt'],'junit_original':ident(data['gate/junit.xml']),'junit_attributes':rt.attrib,'junit_actual_case_records':len(ts),'junit_passed_case_records':len(passed),'junit_failed_case_records':len(bad),'failure_categories':dict(cats),'all_failure_details':bad,'passed_case_records':passed,'all_member_identities':identities,'postprocessed_content_tested':False,'candidate_science_tests_rerun':False}
  dest=p/'FULL_RECEPTION.json'; dest.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
  original=p/'originals'; original.mkdir(exist_ok=False)
  for name,b in data.items():
   f=original/name; f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b)
  print(json.dumps({'role':role,'report_path':str(dest),'report':ident(dest.read_bytes()),'archive':out['archive'],'members':len(infos),'uncompressed_bytes':out['uncompressed_bytes'],'manifest_entries':len(m['files']),'source_pins':len(cfg['pins']),'all_groups_absent':out['all_recorded_process_groups_absent'],'JUnit':rt.attrib,'failures':dict(cats),'all_originals_saved':str(original)}))
