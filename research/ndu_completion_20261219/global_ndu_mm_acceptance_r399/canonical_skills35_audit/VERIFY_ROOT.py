from pathlib import Path
import difflib, hashlib, json
ROOT=Path('/home/agent/ndu-r399-root-v14')
DATA=ROOT/'canonical_skills35_review'
checks=[]
def check(ok,name):
    checks.append({'name':name,'passed':bool(ok)})
    if not ok: raise AssertionError(name)
def sha(b): return hashlib.sha256(b).hexdigest()
def git(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def read(name): return json.loads((DATA/name).read_text())
before_bytes=(ROOT/'R399_HTTP_STREAM23_REMAINING_AFTER.original.json').read_bytes()
check(git(before_bytes)=='7e0897b6141d90fc94fd920950bd8f9d8732dfcd','exact accepted parent')
before=json.loads(before_bytes); manifest=read('FULL_SOURCE_MANIFEST.json'); delta=read('EXACT_DELTA.json')
after_bytes=(DATA/'AFTER_REMAINING.compact.json').read_bytes(); after=json.loads(after_bytes)
check(git(after_bytes)=='95bc4dcd32efc8b25821adb5cd0cab53e2a2278b','exact after blob')
paths=[r['path'] for r in manifest]; selected=set(paths)
check(len(paths)==len(selected)==35,'35 unique original paths')
check(len(before)==1746 and len(after)==1711,'exact remaining counts')
check(after==[r for r in before if r['path'] not in selected],'ordered exact subtraction')
check(delta['selected']==[r for r in before if r['path'] in selected],'delta original rows')
ledger={r['path']:r for r in read('WHOLE_READ_LEDGER.json')['canonical']}
current={r['path']:r for r in read('CURRENT_SOURCE_JOIN.json')}
check(set(ledger)==selected==set(current),'same complete populations')
total_bytes=total_lines=same=different=0
for row in manifest:
    path=row['path']; data=(DATA/'canonical'/path).read_bytes(); lines=len(data.splitlines())
    check(len(data)==row['bytes']==row['size'] and sha(data)==row['sha256'] and git(data)==row['sha'],path+' original full bytes')
    check(next(r for r in before if r['path']==path)=={k:row[k] for k in ('path','sha','size','cargo_package_root')},path+' parent membership')
    check(row['whole_semantic_read'] and ledger[path]['whole_source_read'],path+' semantic ledger')
    for label,intervals in [('manifest',row['ranges']),('ledger',ledger[path]['ranges'])]:
        expected=1
        for start,end in intervals:
            check(start==expected and start<=end<=lines,path+' '+label+' contiguous range'); expected=end+1
        check(expected==lines+1,path+' '+label+' complete EOF')
    note=(DATA/'notes'/(path+'.md')).read_text()
    check(note.startswith('# '+path) and len(note)>50,path+' complete named note')
    original=read('original_responses/'+path+'.json')
    check(original.get('isError') is False and original['structuredContent']['content'].encode()==data,path+' original retrieval bytes')
    response=read('current_responses/'+path+'.json'); content=response['structuredContent']['content'].encode(); join=current[path]
    check(response.get('isError') is False and response['structuredContent']['sha']==git(content) and len(content)==join['bytes'] and sha(content)==join['sha256'] and git(content)==join['git_blob'],path+' current full response')
    check(join['ref']=='6f89be45ee9dc6d13a3681524dd6619ab2d32893' and join['same_whole_bytes']==(content==data),path+' exact fixed current join')
    if content==data: same+=1
    else:
        different+=1
        check((DATA/'current'/path).read_bytes()==content,path+' complete current postimage')
        diff=''.join(difflib.unified_diff(data.decode().splitlines(True),content.decode().splitlines(True),fromfile='a/'+path,tofile='b/'+path))
        check((DATA/'drift'/(path+'.patch')).read_text()==diff,path+' exact complete diff')
    total_bytes+=len(data); total_lines+=lines
check((same,different,total_bytes,total_lines)==(32,3,299587,8436),'aggregate exact counts')
result={'schema':'ndu.canonical-skills35-root-acceptance.v1','status':'ACCEPTED_SOURCE_AUDIT','baseline':'85f378d4738b655294ff3b31647a2817ba87232c','peer_packet':'3a2fc234d501962a5bc49cd9cb849b83e9da866b','accepted_before':2152,'accepted_delta':35,'accepted_after':2187,'total':3898,'remaining_after':1711,'remaining_blob':git(after_bytes),'source_bytes':total_bytes,'source_lines':total_lines,'current_same':same,'current_different':different,'rust_or_model_calls':0,'source_bug_status':'CWD_STALE_REPUBLICATION_FIX_PENDING','semantic_scope':'peer_whole_file_review_root_notes_and_critical_owner_review','checks':checks}
(ROOT/'R399_CANONICAL_SKILLS35_ROOT_ACCEPTANCE.json').write_text(json.dumps(result,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='checks'}))
print(json.dumps({'saved_data_checks':len(checks),'all_passed':True}))
