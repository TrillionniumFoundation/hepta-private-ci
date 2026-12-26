"""Read saved BP4 H, baseline actions and two saved advantage tables."""
import gzip,json,math,struct
from fractions import Fraction as F
from value_io import need,checked_file
from safe_groups import LAWS,bits,row_sets
HROW=struct.Struct('<48d')
def consume(rec,world,required_rows,offset,groups,out,counts,budget):
 n=rec['states'];ordinal=rec['ordinal']
 need(len(world['states'])==len(world['masks'])==n and world['root']==rec['root'],'same original world')
 h=gzip.decompress(checked_file(rec['H48']));need(len(h)==384*n,'whole same-call hidden')
 counts['uncompressed_hidden_bytes']+=len(h)
 baseline=checked_file(rec['baseline_actions']);need(len(baseline)==n,'whole saved baseline actions')
 counts['saved_action_files']+=1;counts['saved_action_words']+=n
 tables=[]
 for law in LAWS:
  obj=json.loads(gzip.decompress(checked_file(rec['reference_Q'][law])))
  need(obj['case_id']==rec['case_id'] and obj['law']==law and obj['reference']=='saved BP4 fixed policy'
   and len(obj['A'])==len(obj['Q'])==n,'same saved reference tables')
  tables.append(obj['A']);counts['saved_A_table_JSON_parses']+=1;counts['saved_A_table_rows']+=n
 gids=[];plain_rows=[];protected_rows=[];root_record=None
 for i in range(n):
  if i%128==0:budget()
  row=h[i*384:(i+1)*384];words=HROW.unpack(row)
  need(all(math.isfinite(x) and -1<=x<=1 for x in words),'bounded finite H48')
  counts['saved_H48_rows']+=1;counts['hidden_F64_values_checked']+=48
  mask=world['masks'][i];need(len(mask)==6 and all(type(x) is bool for x in mask),'original legal mask')
  legal=bits(mask);base=baseline[i];need(base<6 and mask[base],'original legal baseline action')
  old=required_rows[offset+i]
  need((old['ordinal'],old['case_id'],old['state'])==(ordinal,rec['case_id'],i)
   and old['legal_mask']==mask,'old protection joined to exactly the same world row')
  allowed=old['required_allowed']
  need(type(allowed) is list and len(allowed)==len(set(allowed)) and all(type(a) is int and 0<=a<6 for a in allowed),'original required action subset of six; legal intersection follows')
  required=sum(1<<a for a in allowed);counts['original_required_rows_bridged']+=1
  adv=[]
  for li in range(2):
   need(len(tables[li][i])==6,'six saved advantage entries');values=[]
   for a,text in enumerate(tables[li][i]):
    need((text is None)==(not mask[a]),'saved advantage mask correspondence');counts['mask_A_None_checks']+=1
    if text is None:values.append(None);continue
    need(type(text) is str,'canonical saved Fraction string')
    value=F(text);need(str(value)==text,'canonical exact advantage')
    values.append(value);counts['legal_A_Fraction_decodes']+=1
    counts['advantage_sign_classifications']+=1;counts['minimum_advantage_update_attempts']+=1
   adv.append(values)
  where=[ordinal,i];plain,protected,reasons,preasons=row_sets(adv,legal,required,base,where)
  counts['baseline_zero_advantage_checks']+=2;counts['row_protection_intersections']+=1
  gid,g=groups.assign(row,mask,base)
  g.add(offset+i,base,plain,protected,reasons,preasons,adv,where)
  counts['state_group_assignments']+=1;gids.append(gid);plain_rows.append(plain);protected_rows.append(protected)
  if i==rec['root']:
   root_record=dict(ordinal=ordinal,case_id=rec['case_id'],source_group_key=rec['source_group_key'],root=i,group=gid,legal_mask=legal,baseline_action=base,advantages=adv,row_plain_mask=plain,row_protected_mask=protected)
 prefix='members/%03d_%s/'%(ordinal,rec['case_id'])
 for name,raw in [('GROUP_IDS.u32le',struct.pack('<%dI'%n,*gids)),('ROW_PLAIN_MASK.u8',bytes(plain_rows)),('ROW_PROTECTED_MASK.u8',bytes(protected_rows))]:
  out.save(prefix+name,raw);counts['mapping_files']+=1
 need(root_record is not None,'one original root')
 return root_record
