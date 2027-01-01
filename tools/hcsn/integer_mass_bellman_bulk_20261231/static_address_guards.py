"""Original-source abstract address flow only; memory values remain unknown.
No Hepta import, compiler, VM, model calculation or native execution.
"""
from pathlib import Path
import functools, hashlib, itertools, json, re
ROOT=Path(__file__).parent
SOURCE=ROOT.parent/'integer_mass_bellman_native_20261231/integer_mass_bellman.hepta'
SHA='50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390'
EXTENTS={'config':1136,'query':1040,'output':106136}
RECURSE={'integer_mass_bellman','im_prepare','im_signed_max','im_signed_multiply',
         'im_node_0','im_node_1','im_node_2','im_node_3'}
data=SOURCE.read_bytes();assert hashlib.sha256(data).hexdigest()==SHA
functions={}
for lineno,line in enumerate(data.decode().splitlines(),1):
 if line.startswith('fn '):
  name,params=re.match(r'fn (\w+)\(([^)]*)\)',line).groups()
  fn={'name':name,'blocks':{}};functions[name]=fn
 elif line.startswith('block '):
  name,params=re.match(r'block (\w+)\(([^)]*)\)',line).groups()
  block={'params':[p.split(':')[0] for p in params.split(',') if p],'lines':[]};fn['blocks'][name]=block
 elif line.startswith('  '):block['lines'].append((lineno,line.strip()))
def known(*x):return frozenset(x)
def combine(op,operands):
 if any(x is None or isinstance(x,str) for x in operands):return None
 result=set()
 for row in itertools.product(*operands):
  result.add(op(*row))
  if len(result)>64:return None
 return frozenset(result)
def merge(a,b):
 if a is None or b is None:return None
 if a==b:return a
 assert not isinstance(a,str) and not isinstance(b,str),'owner provenance changed'
 return a|b if len(a|b)<=64 else None
records=set();contexts=set()
def record(name,block,line,helper,args):
 assert args[0]=='output'
 assert all(x is not None and not isinstance(x,str) for x in args[1:]),(name,block,line,helper,args)
 for row in itertools.product(*args[1:]):
  if helper=='im_zero':
   offset,count=row;ok=0<=offset<=106136 and 0<=count<=(106136-offset)//4
  elif helper=='im_copy':
   dest,src,count=row;size=4*count
   ok=(0<=dest<=106136 and 0<=src<=106136 and count>=0 and size<=106136-dest
       and size<=106136-src and (dest<=src or dest-src>=size))
  else:
   dest,a,na,b,nb=row;end=dest+704
   ok=(0<=dest<=106136-704 and (end<=104728 or dest>=106136)
       and (end<=1484 or dest>=1488))
  assert ok,(name,block,line,helper,row)
  records.add((name,block,line,helper,tuple(row)))
@functools.lru_cache(None)
def analyze(name,args):
 contexts.add((name,args));fn=functions[name];incoming={'entry':args};queue=['entry']
 def enqueue(label,inargs):
  old=incoming.get(label);joined=inargs if old is None else tuple(merge(a,b) for a,b in zip(old,inargs))
  if old!=joined:incoming[label]=joined;queue.append(label)
 while queue:
  label=queue.pop(0);block=fn['blocks'][label]
  assert len(block['params'])==len(incoming[label])
  env=dict(zip(block['params'],incoming[label]))
  for line,text in block['lines']:
   if text.startswith(('jump ','branch ')):
    targets=re.findall(r'(\w+)\(([^)]*)\)',text)
    if text.startswith('branch '):
     condition=env[text.split()[1]]
     if condition is not None and len(condition)==1:targets=[targets[0 if next(iter(condition)) else 1]]
    for target,ops in targets:enqueue(target,tuple(env[x] for x in ops.split(',') if x))
    continue
   if text.startswith('ret('):continue
   m=re.match(r'(v\d+):(\w+) = ([\w.]+)\(([^)]*)\)(.*)',text)
   if not m:assert text.startswith('_ = buffer.store(');continue
   var,typ,op,argtext,attrs=m.groups();operands=tuple(env[x] for x in argtext.split(',') if x);result=None
   if op=='const':result=known(json.loads(attrs)['value'])
   elif op=='buffer.len':result=known(EXTENTS[operands[0]])
   elif op=='call':
    helper=json.loads(attrs)['function']
    if helper in {'im_zero','im_copy','im_multiply'}:record(name,label,line,helper,operands)
    elif helper in RECURSE:analyze(helper,operands)
    # Keep every call result unknown, including readonly length/compare helpers.
    # No memory-derived condition may prune an original CFG edge.
   elif op=='int.cast':
    width={'u8':8,'u32':32,'u64':64,'usize':64}[typ];result=combine(lambda x:x&((1<<width)-1),operands)
   elif op.startswith('int.'):
    ops={'add':lambda a,b:a+b,'sub':lambda a,b:a-b,'mul':lambda a,b:a*b,
         'shl':lambda a,b:a<<b,'shr':lambda a,b:a>>b,'div':lambda a,b:a//b}
    result=combine(ops[op.split('.')[1]],operands)
   elif op.startswith('compare.'):
    ops={'eq':lambda a,b:a==b,'ne':lambda a,b:a!=b,'lt':lambda a,b:a<b,
         'le':lambda a,b:a<=b,'gt':lambda a,b:a>b,'ge':lambda a,b:a>=b}
    result=combine(ops[op.split('.')[1]],operands)
   elif op.startswith('bit.'):
    ops={'or':lambda a,b:a|b,'and':lambda a,b:a&b,'xor':lambda a,b:a^b};result=combine(ops[op.split('.')[1]],operands)
   elif op.startswith('bool.'):
    ops={'or':lambda a,b:a or b,'and':lambda a,b:a and b,'not':lambda a:not a};result=combine(ops[op.split('.')[1]],operands)
   else:raise AssertionError((line,text))
   env[var]=result
def main(output=None):
 analyze('integer_mass_bellman',('config','query','output'))
 # The sole optimized call nested inside the summarized multiplication:
 text='v8:usize = const() {"value":104728}\n  v9:usize = const() {"value":352}\n  v10:u32 = call(v0,v8,v9) {"function":"im_zero"}'
 assert text in data.decode()
 record('im_multiply','entry',367,'im_zero',('output',known(104728),known(352)))
 expected_sites={i for i,line in enumerate(data.decode().splitlines(),1)
                 if re.search(r'call\(.*\{"function":"(?:im_zero|im_copy|im_multiply)"\}',line)}
 observed_sites={row[2] for row in records}
 assert expected_sites==observed_sites,('uncovered optimized call site',expected_sites-observed_sites)
 rows=[dict(function=n,block=b,original_line=l,helper=h,integer_arguments=list(a)) for n,b,l,h,a in sorted(records)]
 result=dict(schema='hepta.audit.source-only-address-guard-certificate.v1',original_sha256=SHA,
  foreign_buffer_extents=EXTENTS,memory_values='unknown; all control-flow choices conservatively included',
  address_contexts=len(contexts),distinct_address_rows=len(rows),optimized_call_sites=len(expected_sites),
  all_original_optimized_call_sites_covered=True,all_recorded_fast_guards_hold=True,
  rows=rows,HIA_compiler_calls=0,CoreVM_calls=0,native_calls=0,
  producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
 if output is not None:
  with output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
 print(json.dumps({k:v for k,v in result.items() if k!='rows'},sort_keys=True,indent=2))
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,help='optional create-only full JSON report path')
 main(parser.parse_args().out)
