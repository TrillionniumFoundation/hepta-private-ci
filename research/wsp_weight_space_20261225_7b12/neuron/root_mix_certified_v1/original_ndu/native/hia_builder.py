"""HIA assembly text builder; no compiler or native calls."""
import json

class V:
 def __init__(self,name,typ):self.name,self.typ=name,typ

class Builder:
 def __init__(self):self.lines=['hia-asm.v1 hepta.hia.program.v9 f64_first_legal_argmax_v1'];self.serial=0;self.labels=0
 def fresh(self,typ):
  self.serial+=1;return V('v'+str(self.serial),typ)
 def names(self,values):return ','.join(v.name for v in values)
 def decl(self,values):return ','.join(v.name+':'+v.typ for v in values)
 def fn(self,name,spec,effects):
  self.errors=set();c={k:self.fresh(t) for k,t in spec}
  self.lines.append('fn '+name+'('+self.decl(c.values())+') -> (u32) effects('+','.join(effects)+') entry(entry)')
  self.lines.append('block entry('+self.decl(c.values())+')');return c
 def block(self,label,spec):
  c={k:self.fresh(t) for k,t in spec};self.lines.append('block '+label+'('+self.decl(c.values())+')');return c
 def op(self,op,args,typ=None,attrs=None):
  v=None if typ is None else self.fresh(typ);left='_' if v is None else v.name+':'+v.typ
  self.lines.append('  '+left+' = '+op+'('+self.names(args)+')'+(' '+json.dumps(attrs,separators=(',',':')) if attrs is not None else ''));return v
 def const(self,value,typ='usize'):return self.op('const',[],typ,{'value':value})
 def binary(self,op,a,b):return self.op(op,[a,b],a.typ)
 def add(self,a,b):return self.binary('int.add.checked',a,b)
 def mul(self,a,b):return self.binary('int.mul.checked',a,b)
 def cast(self,x,typ):return self.op('int.cast',[x],typ,{'mode':'wrap'})
 def cmp(self,op,a,b):return self.op('compare.'+op,[a,b],'bool')
 def combine(self,op,values):
  answer=values[0]
  for value in values[1:]:answer=self.op('bool.'+op,[answer,value],'bool')
  return answer
 def all(self,*values):return self.combine('and',values)
 def any(self,*values):return self.combine('or',values)
 def call(self,name,args):return self.op('call',args,'u32',{'function':name})
 def jump(self,label,args):self.lines.append('  jump '+label+'('+self.names(args)+')')
 def branch(self,test,yes,ya,no,na):self.lines.append('  branch '+test.name+' '+yes+'('+self.names(ya)+') '+no+'('+self.names(na)+')')
 def ret(self,value):self.lines.append('  ret('+value.name+')')
 def guard(self,test,code,c):
  self.labels+=1;label='guard_'+str(self.labels);self.errors.add(code)
  self.branch(test,label,list(c.values()),'error_'+str(code),[])
  return self.block(label,[(k,v.typ) for k,v in c.items()])
 def load(self,g,at,field=0):
  if field:at=self.add(at,self.const(field))
  return self.op('buffer.load.u64.le',[g,at],'u64')
 def end(self):
  for code in sorted(self.errors):self.block('error_'+str(code),[]);self.ret(self.const(code,'u32'))
  self.lines.append('end')
