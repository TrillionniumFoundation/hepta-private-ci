"""Necessary error bounds for arbitrary deterministic heads on exact inputs."""
from fractions import Fraction as F
import hashlib
from value_io import need
LAWS=('independent','learned')
ACTIONS=(1,2,3,4,5)

class Span:
 __slots__=('n','lo','hi','low','high')
 def __init__(self,value,where):
  need(type(value) is F,'exact rational target')
  self.n=1;self.lo=self.hi=value;self.low=self.high=where
 def add(self,value,where):
  need(type(value) is F,'exact rational target');self.n+=1
  if value<self.lo:self.lo,self.low=value,where
  if value>self.hi:self.hi,self.high=value,where
 def record(self,gid):
  return [gid,self.n,str(self.lo),str(self.hi),self.low,self.high]

class Group:
 __slots__=('count','ticks','parent','hsha','ranges')
 def __init__(self,hsha,parent):
  self.count=0;self.ticks=set();self.parent=parent;self.hsha=hsha;self.ranges=[None]*10
 def add_member(self,tick):self.count+=1;self.ticks.add(tick)
 def add_target(self,index,value,where):
  if self.ranges[index] is None:self.ranges[index]=Span(value,where)
  else:self.ranges[index].add(value,where)

class PartitionPair:
 def __init__(self):self.h_index={};self.tick_index={};self.h_groups=[];self.tick_groups=[]
 def assign(self,hidden_bytes,tick):
  need(type(hidden_bytes) is bytes and len(hidden_bytes)==384,'whole H48 bytes')
  need(type(tick) is int and 0<=tick<=6,'original integer observable clock')
  gid=self.h_index.get(hidden_bytes)
  if gid is None:
   gid=len(self.h_groups);self.h_index[hidden_bytes]=gid
   self.h_groups.append(Group(hashlib.sha256(hidden_bytes).hexdigest(),None))
  key=(gid,tick);tid=self.tick_index.get(key)
  if tid is None:
   tid=len(self.tick_groups);self.tick_index[key]=tid
   self.tick_groups.append(Group(self.h_groups[gid].hsha,gid))
  self.h_groups[gid].add_member(tick);self.tick_groups[tid].add_member(tick)
  return gid,tid
 def check_refinement(self):
  counts=[0]*len(self.h_groups);checks=0
  for child in self.tick_groups:
   parent=self.h_groups[child.parent];counts[child.parent]+=child.count
   need(len(child.ticks)==1 and child.ticks<=parent.ticks,'clock refinement')
   for big,small in zip(parent.ranges,child.ranges):
    if small is not None:
     need(big is not None and big.lo<=small.lo<=small.hi<=big.hi and small.n<=big.n,'range refinement')
     checks+=1
  need(counts==[x.count for x in self.h_groups],'complete parent/child member partition')
  return checks

def summarize(spans):
 total_groups=conflicts=values=conflict_values=0;maximum=F(0);worst=None
 for gid,span in spans:
  if span is None:continue
  total_groups+=1;values+=span.n;gap=span.hi-span.lo
  need(gap>=0,'ordered range')
  if gap>0:conflicts+=1;conflict_values+=span.n
  if worst is None or gap>maximum:
   maximum=gap;worst=dict(group=gid,min_exact=str(span.lo),max_exact=str(span.hi),
    min_witness=span.low,max_witness=span.high)
 return dict(groups_with_legal_values=total_groups,legal_target_values=values,
  conflicting_groups=conflicts,legal_values_in_conflicting_groups=conflict_values,
  maximum_target_range_exact=str(maximum),necessary_uniform_error_lower_bound_exact=str(maximum/2),
  necessary_uniform_error_lower_bound_float_for_display=float(maximum/2),worst=worst)

def combined(a,b):
 if a is None:return b
 if b is None:return a
 c=Span(a.lo,a.low);c.n=a.n+b.n
 c.lo,c.low=(a.lo,a.low) if a.lo<=b.lo else (b.lo,b.low)
 c.hi,c.high=(a.hi,a.high) if a.hi>=b.hi else (b.hi,b.high)
 return c

def export_partition(name,groups,out,budget):
 meta=[]
 for gid,group in enumerate(groups):
  if gid%128==0:budget()
  meta.append(dict(group=gid,H48_sha256=group.hsha,parent_H_group=group.parent,
   members=group.count,ticks=sorted(group.ticks)))
 out.json(name+'/GROUP_METADATA.json.gz',meta,True)
 summary=dict(groups=len(groups),members=sum(x.count for x in groups),
  groups_spanning_multiple_ticks=sum(len(x.ticks)>1 for x in groups),per_law={},joint_two_law={})
 for li,law in enumerate(LAWS):
  summary['per_law'][law]={}
  for ai,action in enumerate(ACTIONS):
   budget();idx=li*5+ai
   rows=[span.record(gid) for gid,g in enumerate(groups) if (span:=g.ranges[idx]) is not None]
   out.json(name+'/'+law+'_action'+str(action)+'_RANGES.json.gz',dict(
    columns=['group','legal_members','min_exact','max_exact','min_witness','max_witness'],rows=rows),True)
   summary['per_law'][law][str(action)]=summarize((gid,g.ranges[idx]) for gid,g in enumerate(groups))
 for ai,action in enumerate(ACTIONS):
  budget();spans=[(gid,combined(g.ranges[ai],g.ranges[5+ai])) for gid,g in enumerate(groups)]
  out.json(name+'/both_laws_action'+str(action)+'_RANGES.json.gz',dict(
   columns=['group','legal_law_values','min_exact','max_exact','min_witness','max_witness'],
   stronger_joint_fit_target=True,rows=[s.record(gid) for gid,s in spans if s is not None]),True)
  summary['joint_two_law'][str(action)]=summarize(spans)
 return summary
