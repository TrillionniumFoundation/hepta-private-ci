"""Exact saved-advantage signs and complete decision-input groups."""
from value_io import need
LAWS=('independent','learned')
def bits(mask):return sum(1<<a for a,on in enumerate(mask) if on)
def actions(mask):return [a for a in range(6) if mask&(1<<a)]
def row_sets(advantages,legal,required,base,where):
 need(len(advantages)==2 and 0<=base<6 and legal&(1<<base),'legal baseline action')
 plain=legal;reasons={}
 for li,values in enumerate(advantages):
  need(len(values)==6 and values[base]==0,'baseline exact Bellman advantage zero')
  for a,v in enumerate(values):
   need((v is None)==(not bool(legal&(1<<a))),'same legal advantage axes')
   if v is not None and v<0:
    plain &= ~(1<<a)
    if a not in reasons:reasons[a]=dict(kind='negative_saved_advantage',where=where,law=LAWS[li],value=str(v))
 need(plain&(1<<base),'baseline belongs to common-safe family')
 protected=plain&required;protected_reasons=dict(reasons)
 for a in actions(legal & ~required):
  if a not in protected_reasons:protected_reasons[a]=dict(kind='original_required_allowed',where=where)
 return plain,protected,reasons,protected_reasons
class Group:
 def __init__(self,key,legal,base):
  self.key=key;self.legal=legal;self.base=base;self.plain=legal;self.protected=legal
  self.members=[];self.plain_reasons={};self.protected_reasons={}
  self.minima=[[None]*6 for _ in LAWS];self.witnesses=[[None]*6 for _ in LAWS]
 def add(self,global_row,base,plain,protected,reasons,protected_reasons,advantages,where):
  need(base==self.base,'same complete input has the same saved baseline action')
  self.members.append(global_row);self.plain &= plain;self.protected &= protected
  for a,reason in reasons.items():self.plain_reasons.setdefault(a,reason)
  for a,reason in protected_reasons.items():self.protected_reasons.setdefault(a,reason)
  for li,values in enumerate(advantages):
   for a,v in enumerate(values):
    if v is None:continue
    old=self.minima[li][a]
    if old is None or v<old:self.minima[li][a]=v;self.witnesses[li][a]=where
  need(self.plain&(1<<self.base),'plain group retains the common baseline')
 def record(self,gid):
  need(set(self.plain_reasons)==set(actions(self.legal & ~self.plain)),'all plain exclusions explained')
  need(set(self.protected_reasons)==set(actions(self.legal & ~self.protected)),'all protected exclusions explained')
  return dict(group=gid,legal_mask=self.legal,baseline_action=self.base,plain_mask=self.plain,
   protected_mask=self.protected,members=self.members,
   baseline_is_protected=bool(self.protected&(1<<self.base)),
   selected_witness=None if not self.protected else self.base if self.protected&(1<<self.base) else actions(self.protected)[0],
   plain_exclusion_witnesses=self.plain_reasons,protected_exclusion_witnesses=self.protected_reasons,
   minimum_saved_advantages={law:[None if v is None else str(v) for v in self.minima[li]] for li,law in enumerate(LAWS)},
   minimum_witnesses={law:self.witnesses[li] for li,law in enumerate(LAWS)})
class Groups:
 def __init__(self):self.by_key={};self.groups=[]
 def assign(self,hrow,mask,base):
  need(type(hrow) is bytes and len(hrow)==384 and len(mask)==6 and all(type(x) is bool for x in mask),'exact H48/mask key')
  key=hrow+bytes(mask);legal=bits(mask);need(legal!=0,'nonempty legal mask')
  if key not in self.by_key:
   self.by_key[key]=len(self.groups);self.groups.append(Group(key,legal,base))
  gid=self.by_key[key];return gid,self.groups[gid]
