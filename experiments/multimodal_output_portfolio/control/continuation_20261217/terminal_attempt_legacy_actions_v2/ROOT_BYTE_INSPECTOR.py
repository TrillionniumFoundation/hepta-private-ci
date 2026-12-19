import sys,json,hashlib
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576: raise ValueError('bounded input exceeded')
p=json.loads(raw)
if set(p)!={'schema','records'} or p['schema']!='hepta.root.byte-inspection.v1' or not 1<=len(p['records'])<=96: raise ValueError('input schema')
rows=[]
for item in p['records']:
 if set(item)!={'key','text','expected'} or type(item['text']) is not str: raise ValueError('data strings only')
 b=item['text'].encode('utf-8'); got={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()}
 ok=all(got[k]==v for k,v in item['expected'].items())
 rows.append(dict(key=item['key'],observed=got,expected=item['expected'],matches=ok))
out={'schema':'hepta.root.byte-inspection.result.v1','python':sys.version,'candidate_execution':False,'candidate_AST':False,'filesystem_payload_read_or_write':False,'network_requests':0,'input_bytes':len(raw),'records':rows,'all_match':all(r['matches'] for r in rows)}
print(json.dumps(out,sort_keys=True,ensure_ascii=True,allow_nan=False),flush=True)
raise SystemExit(0 if out['all_match'] else 2)
