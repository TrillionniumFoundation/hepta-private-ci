from pathlib import Path
import difflib, hashlib, json
ROOT=Path('/home/agent/ndu-r399-root-v14')
DATA=ROOT/'canonical_routing23_review'
checks=[]
def check(ok,name):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok: raise AssertionError(name)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(name): return json.loads((DATA/name).read_text())
def apply_unified(original, patch, path):
    import re
    rows=patch.splitlines(True); source=original.splitlines(True)
    check(rows[:2]==['--- a/'+path+'\n','+++ b/'+path+'\n'],path+' patch headers')
    output=[]; cursor=0; i=2
    while i<len(rows):
        match=re.fullmatch(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@\n',rows[i])
        check(match is not None,path+' hunk header')
        a,ac,b,bc=match.groups(); a=int(a)-1; ac=int(ac or 1); b=int(b)-1; bc=int(bc or 1)
        check(cursor<=a<=len(source),path+' hunk order')
        output.extend(source[cursor:a]); cursor=a
        check(len(output)==b,path+' new hunk position')
        consumed=produced=0; i+=1
        while i<len(rows) and not rows[i].startswith('@@ '):
            line=rows[i]; check(line[:1] in (' ','+','-'),path+' hunk line')
            if line[0] in ' -':
                check(cursor<len(source) and source[cursor]==line[1:],path+' old hunk bytes')
                cursor+=1; consumed+=1
            if line[0] in ' +': output.append(line[1:]); produced+=1
            i+=1
        check((consumed,produced)==(ac,bc),path+' hunk exact counts')
    output.extend(source[cursor:])
    return ''.join(output)
before_bytes=(ROOT/'canonical_skills35_review/AFTER_REMAINING.compact.json').read_bytes()
check(git(before_bytes)=='95bc4dcd32efc8b25821adb5cd0cab53e2a2278b','exact accepted parent')
check((DATA/'PARENT_REMAINING.compact.json').read_bytes()==before_bytes,'peer parent exact whole bytes')
before=json.loads(before_bytes); manifest=read('FULL_SOURCE_MANIFEST.json'); delta=read('EXACT_DELTA.json')
after_bytes=(DATA/'AFTER_REMAINING.compact.json').read_bytes(); after=json.loads(after_bytes)
check(git(after_bytes)=='67031dc38d2f4658d8eca46f57cd9c8f92b885fe','exact after blob')
paths=[r['path'] for r in manifest]; selected=set(paths)
check(len(paths)==len(selected)==23,'23 unique original paths')
check(len(before)==1711 and len(after)==1688,'exact remaining counts')
check(after==[r for r in before if r['path'] not in selected],'ordered exact subtraction')
check(delta['removed']==[r for r in before if r['path'] in selected],'delta original rows')
ledger={r['path']:r for r in read('WHOLE_READ_LEDGER.json')['files']}
current={r['path']:r for r in read('CURRENT_SOURCE_JOIN.json')['files']}
check(set(ledger)==selected==set(current),'same complete populations')
total_bytes=total_lines=same=different=0
for row in manifest:
    path=row['path']; data=(DATA/'originals'/path).read_bytes(); lines=len(data.splitlines())
    check(len(data)==row['bytes']==row['size'] and sha(data)==row['sha256'] and git(data)==row['sha'],path+' original full bytes')
    check(next(r for r in before if r['path']==path)=={k:row[k] for k in ('path','sha','size','cargo_package_root')},path+' parent membership')
    check(row['status']==ledger[path]['status']=='WHOLE_SOURCE_READ',path+' semantic ledger')
    for label,intervals in [('manifest',row['ranges']),('ledger',ledger[path]['ranges'])]:
        expected=1
        for start,end in intervals:
            check(start==expected and start<=end<=lines,path+' '+label+' contiguous range'); expected=end+1
        check(expected==lines+1,path+' '+label+' complete EOF')
    note=(DATA/'notes'/(path+'.md')).read_text()
    check(note.startswith('# '+path) and len(note)>50,path+' complete named note')
    original=read('original_tool_responses/'+path+'.json')
    check(original.get('isError') is False and original['structuredContent']['content'].encode()==data,path+' original retrieval bytes')
    response=read('current_tool_responses/'+path+'.json'); content=response['structuredContent']['content'].encode(); join=current[path]
    check(response.get('isError') is False and response['structuredContent']['sha']==git(content) and len(content)==join['bytes'] and sha(content)==join['sha256'] and git(content)==join['git_blob'],path+' current full response')
    check(join['ref']=='6f89be45ee9dc6d13a3681524dd6619ab2d32893' and join['same_as_canonical']==(content==data),path+' exact fixed current join')
    if content==data: same+=1
    else:
        different+=1
        check((DATA/'current_drift'/path).read_bytes()==content,path+' complete current postimage')
        patch=(DATA/'current_drift/parser.complete.patch').read_text()
        check(apply_unified(data.decode(),patch,path).encode()==content,path+' exact applied complete diff')
    total_bytes+=len(data); total_lines+=lines
check((same,different,total_bytes,total_lines)==(22,1,129901,3991),'aggregate exact counts')
result={'schema':'ndu.canonical-routing23-root-acceptance.v1','status':'ACCEPTED_SOURCE_AUDIT','baseline':'85f378d4738b655294ff3b31647a2817ba87232c','peer_packet':'870c7ab8add5144b1452d0fae119efa6b11044f4','accepted_before':2187,'accepted_delta':23,'accepted_after':2210,'total':3898,'remaining_after':1688,'remaining_blob':git(after_bytes),'source_bytes':total_bytes,'source_lines':total_lines,'current_same':same,'current_different':different,'rust_or_model_calls':0,'source_bug_status':'SHARED_BUNDLED_INSTALLER_RACE_FIX_PENDING','semantic_scope':'peer_whole_file_review_root_all_notes_shared_installer_and_full_parser_drift_review','checks':checks}
(ROOT/'R399_CANONICAL_ROUTING23_ROOT_ACCEPTANCE.json').write_text(json.dumps(result,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
print(json.dumps({'saved_data_checks':len(checks),'all_passed':True}))
