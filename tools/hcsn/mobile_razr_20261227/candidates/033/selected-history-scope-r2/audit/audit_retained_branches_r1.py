import pathlib,json,re,hashlib
root=pathlib.Path('/home/qq/hepta-razr-d1b5e200-calculator032-recents-r1/retained-upstream-r1')
d=json.loads((root/'RESULT.json').read_text())
def ins(x,lo,hi):
 return '\n'.join(s for s in x['code'].splitlines()if (lambda m:m and lo<=int(m.group(1))<=hi)(re.match(r'^\s*(\d+):',s)))
rows=[]
for x in d['methods']:
 m=x['method']
 if 'retainedCleanupSampleOnce('in m:rows.append({'method':m,'entry':ins(x,0,80),'pair_and_history_call':ins(x,330,400)+'\n'+ins(x,870,940)})
 if x['class'].endswith('ProfileTaskPlatform') and ' snapshot('in m:rows.append({'method':m,'entry':ins(x,0,90)})
 if x['class'].endswith('PublicProfileRecentHistory')and'beginRetainedCleanup('in m:
  rows.append({'method':m,'entry':ins(x,0,400)})
 if x['class'].endswith('PublicProfileRecentHistory$Snapshot')and 'SelectedUnassignedRecents$Recorded)'in m and m.startswith('private'):
  rows.append({'method':m,'constructor_parser_choice':ins(x,700,850)})
data=(root/'PublicProfileRecentHistory.javap.txt').read_text();lines=data.splitlines(keepends=True);heads=[i for i,s in enumerate(lines)if re.match(r'^  \S',s)and'('in s and s.rstrip().endswith(';')]
extra=[]
for n,i in enumerate(heads):
 if 'currentReadOnlyHistory('in lines[i]or'currentRetainedPhysicalContext('in lines[i]:
  extra.append({'method':lines[i].strip(),'code':''.join(lines[i:heads[n+1]if n+1<len(heads)else len(lines)])})
p=root/'RECOVERY-BRANCHES.json';p.write_text(json.dumps({'actual032_branches':rows,'related_context_methods':extra},indent=2)+'\n')
print(json.dumps({'ref':{'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()},'branches':rows,'related_call_names':[{'method':x['method'],'calls':[s for s in x['code'].splitlines()if 'invoke'in s]}for x in extra]}))
