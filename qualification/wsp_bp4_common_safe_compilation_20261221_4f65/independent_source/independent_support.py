from pathlib import Path
import gzip,hashlib,json,struct
from fractions import Fraction as F
LAWS=('independent','learned')
def need(v,s):
 if not v:raise ValueError(s)
def checked(z):
 b=Path(z['path']).read_bytes();need(len(b)==z['bytes'] and hashlib.sha256(b).hexdigest()==z['sha256'],'pin '+z['path']);return b
def groups(work):
 recs=[];keys=[]
 for p in sorted((work/'groups').glob('*_RECORDS.json.gz')):
  block=json.loads(gzip.decompress(p.read_bytes()))
  keybytes=p.with_name(p.name.replace('_RECORDS.json.gz','_KEYS.raw390')).read_bytes()
  need(len(keybytes)==390*len(block),'key block length')
  for i,g in enumerate(block):
   need(g['group']==len(recs),'sequential group numbering')
   k=keybytes[390*i:390*(i+1)]
   need(all(v in (0,1) for v in k[384:]) and sum((1<<a) for a,v in enumerate(k[384:]) if v)==g['legal_mask'],'group legal bytes')
   recs.append(g);keys.append(k)
 need(len(set(keys))==len(keys)==48139,'unique complete raw keys')
 return recs,keys
def audit_case(rec,world,required,offset,recs,keys,acc,work,seen,counters):
 n=rec['states'];ordinal=rec['ordinal']
 need(len(world['states'])==len(world['masks'])==n and world['root']==rec['root'],'frozen world shape')
 raw=gzip.decompress(checked(rec['H48']));base=checked(rec['baseline_actions'])
 need(len(raw)==384*n and len(base)==n,'same-call H/action extent')
 tables=[]
 for law in LAWS:
  j=json.loads(gzip.decompress(checked(rec['reference_Q'][law])))
  need(j['case_id']==rec['case_id'] and j['law']==law and j['reference']=='saved BP4 fixed policy' and len(j['A'])==n,'same saved advantage source')
  tables.append(j['A'])
 prefix=work/'members'/('%03d_%s'%(ordinal,rec['case_id']))
 gidbytes=(prefix/'GROUP_IDS.u32le').read_bytes();need(len(gidbytes)==4*n,'mapping extent')
 gids=struct.unpack('<%dI'%n,gidbytes);plainwords=(prefix/'ROW_PLAIN_MASK.u8').read_bytes();protwords=(prefix/'ROW_PROTECTED_MASK.u8').read_bytes()
 need(len(plainwords)==len(protwords)==n,'row masks extent')
 root=None
 for i,gid in enumerate(gids):
  mask=world['masks'][i];need(len(mask)==6 and all(type(v) is bool for v in mask),'mask bool6')
  legal=sum(1<<a for a,v in enumerate(mask) if v);key=raw[384*i:384*(i+1)]+bytes(mask)
  need(gid<len(keys) and key==keys[gid],'same complete input group')
  if gid not in seen:need(gid==len(seen),'first occurrence order');seen.add(gid)
  g=recs[gid];a=acc[gid];need(g['baseline_action']==base[i] and legal&(1<<base[i]),'same legal baseline')
  old=required[offset+i]
  need((old['ordinal'],old['case_id'],old['state'])==(ordinal,rec['case_id'],i) and old['legal_mask']==mask,'original protection join')
  old_allowed=old['required_allowed'];need(len(set(old_allowed))==len(old_allowed) and all(type(x) is int and 0<=x<6 for x in old_allowed),'six-action protection')
  allowed=sum(1<<x for x in old_allowed);plain=legal;vals=[]
  for li in range(2):
   row=tables[li][i];need(len(row)==6,'advantage axis');vs=[]
   for action,text in enumerate(row):
    need((text is None)==(not mask[action]),'legal advantage None correspondence')
    if text is None:vs.append(None);continue
    v=F(text);need(str(v)==text,'canonical saved Fraction')
    counters['saved_A_Fraction_decodes']+=1
    if v<0:plain &= ~(1<<action)
    prior=a['min'][li][action]
    if prior is not None:counters['minimum_comparisons']+=1
    if prior is None or v<prior:a['min'][li][action]=v;a['where'][li][action]=[ordinal,i]
    vs.append(v)
   need(vs[base[i]]==0,'baseline exactly zero under each law');vals.append(vs)
  prot=plain&allowed
  for family in ('plain','protected'):
   for astr,wit in g[family+'_exclusion_witnesses'].items():
    if wit['where']!=[ordinal,i]:continue
    action=int(astr);need(0<=action<6 and legal&(1<<action),'witness legal action')
    if wit['kind']=='negative_saved_advantage':
     value=vals[LAWS.index(wit['law'])][action]
     need(value is not None and value<0 and str(value)==wit['value'],'negative witness original saved value')
    else:
     need(family=='protected' and wit['kind']=='original_required_allowed' and not (allowed&(1<<action)),'original protection witness')
    a['checked_witnesses'].add((family,astr));counters['exclusion_witnesses_bound']+=1
  need(plain==plainwords[i] and prot==protwords[i],'all stored row masks')
  need(plain&(1<<base[i]),'plain row preserves baseline')
  a['plain'] &= plain;a['protected'] &= prot;a['members'].append(offset+i)
  if prot==0:a['empty_rows'].append(offset+i)
  counters['raw_H_rows_bound']+=1;counters['required_rows_joined']+=1
  if i==rec['root']:root={'rec':rec,'gid':gid,'base':base[i],'legal':legal,'values':vals}
 need(root is not None,'root seen')
 return root
