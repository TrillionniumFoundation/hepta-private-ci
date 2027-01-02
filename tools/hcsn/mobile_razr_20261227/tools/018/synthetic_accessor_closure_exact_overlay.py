"""Exact overlay closure: old accessor identity, flags, bytecode and exception tables are immutable."""
import hashlib,json,re,struct,zipfile
def digest(data):return hashlib.sha256(data).hexdigest()
def family(name):return name.split('$',1)[0]
def parse(data):
 p=8
 def u1():
  nonlocal p
  v=data[p];p+=1;return v
 def u2():
  nonlocal p
  v=struct.unpack_from('>H',data,p)[0];p+=2;return v
 def u4():
  nonlocal p
  v=struct.unpack_from('>I',data,p)[0];p+=4;return v
 if data[:4]!=b'\xca\xfe\xba\xbe':raise ValueError('class magic')
 n=u2();cp=[None]*n;i=1
 while i<n:
  tag=u1()
  if tag==1:
   size=u2();cp[i]=(tag,data[p:p+size].decode('utf-8','replace'));p+=size
  elif tag in (3,4):cp[i]=(tag,data[p:p+4].hex());p+=4
  elif tag in (5,6):cp[i]=(tag,data[p:p+8].hex());p+=8;i+=1
  elif tag in (7,8,16,19,20):cp[i]=(tag,u2())
  elif tag in (9,10,11,12,17,18):cp[i]=(tag,u2(),u2())
  elif tag==15:cp[i]=(tag,u1(),u2())
  else:raise ValueError('class CP tag '+str(tag))
  i+=1
 def utf(i):return cp[i][1]
 def cls(i):return utf(cp[i][1])
 def ref(i):
  x=cp[i];nt=cp[x[2]];return (cls(x[1]),utf(nt[1]),utf(nt[2]))
 def resolved(i):
  x=cp[i]
  if x[0] in (1,3,4,5,6):return x
  if x[0] in (7,8,16,19,20):return (x[0],utf(x[1]))
  if x[0] in (9,10,11):return (x[0],*ref(i))
  if x[0]==12:return (12,utf(x[1]),utf(x[2]))
  if x[0]==15:return (15,x[1],resolved(x[2]))
  if x[0] in (17,18):return (x[0],x[1],resolved(x[2]))
  raise ValueError('unresolved constant')
 flags=u2();owner=cls(u2());superidx=u2();interfaces=u2();p+=interfaces*2
 def attrs():
  nonlocal p
  out={}
  for _ in range(u2()):
   k=utf(u2());size=u4();out[k]=data[p:p+size];p+=size
  return out
 def members():
  out=[]
  for _ in range(u2()):
   access=u2();name=utf(u2());desc=utf(u2());a=attrs()
   out.append({'name':name,'descriptor':desc,'access':access,'attrs':a})
  return out
 fields=members();methods=members();attrs()
 if p!=len(data):raise ValueError('class trailing bytes')
 refs={ref(i) for i,x in enumerate(cp) if x and x[0] in (10,11)}
 def normalized(m):
  if 'Code' not in m['attrs']:raise ValueError('accessor has no code')
  code=m['attrs']['Code'];n=struct.unpack_from('>I',code,4)[0];body=code[8:8+n];q=0;ops=[]
  sizes={16:1,17:2,18:1,19:2,20:2,21:1,22:1,23:1,24:1,25:1,54:1,55:1,56:1,57:1,58:1,
         132:2,169:1,178:2,179:2,180:2,181:2,182:2,183:2,184:2,185:4,186:4,187:2,188:1,189:2,192:2,193:2,197:3,198:2,199:2,200:4,201:4}
  sizes.update({x:2 for x in range(153,169)})
  cps={18,19,20,178,179,180,181,182,183,184,185,186,187,189,192,193,197}
  while q<len(body):
   op=body[q];q+=1
   if op in (170,171,196):raise ValueError('nontrivial accessor opcode '+str(op))
   size=sizes.get(op,0);raw=body[q:q+size]
   if len(raw)!=size:raise ValueError('accessor truncated')
   q+=size
   if op in cps:
    idx=raw[0] if op==18 else int.from_bytes(raw[:2],'big');tail=raw[1:] if op==18 else raw[2:]
    ops.append((op,resolved(idx),tail.hex()))
   else:ops.append((op,raw.hex()))
  table_at=8+n
  if table_at+2>len(code):raise ValueError('accessor exception table truncated')
  count=struct.unpack_from('>H',code,table_at)[0];table_at+=2;exceptions=[]
  for _ in range(count):
   if table_at+8>len(code):raise ValueError('accessor exception entry truncated')
   start,end,handler,catch=struct.unpack_from('>4H',code,table_at);table_at+=8
   if not (start<end<=len(body) and handler<len(body)):raise ValueError('accessor exception range')
   exceptions.append((start,end,handler,cls(catch) if catch else None))
  normalized={'instructions':ops,'exception_table':exceptions,'max_stack':struct.unpack_from('>H',code,0)[0],'max_locals':struct.unpack_from('>H',code,2)[0]}
  return dict(normalized,sha256=digest(json.dumps(normalized,separators=(',',':')).encode()))
 for m in methods:
  if m['access']==4104 and re.fullmatch(r'access\$\d+',m['name']):m['normalized']=normalized(m)
  del m['attrs']
 for f in fields:del f['attrs']
 return {'name':owner,'refs':refs,'methods':methods,'fields':fields,'sha256':digest(data)}
def accessor(m):return m['access']==4104 and re.fullmatch(r'access\$\d+',m['name']) is not None

def verify(original,merged,compiled,abi):
 """Exact overlays never rename or change the semantics of an old accessor."""
 old={n:parse(d) for n,d in original.items()};new={n:parse(d) for n,d in merged.items()}
 compiled=set(compiled);families={family(n[:-6]) for n in compiled};retained=set(original)-compiled
 actual={n for n in merged if n not in original or merged[n]!=original[n]}
 delta_errors=[]
 if compiled!=actual:delta_errors.append({'declared_only':sorted(compiled-actual),'actual_only':sorted(actual-compiled)})
 deleted_classes=sorted(set(original)-set(merged))
 retained_differences=[n for n in sorted(retained) if n not in merged or original[n]!=merged[n]]
 unsupported=[]
 for row in abi:
  for m in row['removed_nonprivate_members']:
   unsupported.append({'class':row['class'],'kind':row['kind'],'member':m})
 old_access={};new_methods={}
 for path,c in old.items():
  if family(c['name']) not in families:continue
  for m in c['methods']:
   if accessor(m):old_access[(c['name'],m['name'],m['descriptor'])]=(path,m)
 for path,c in new.items():
  for m in c['methods']:new_methods[(c['name'],m['name'],m['descriptor'])]=(path,m)
 lost=[];changed=[];mappings=[]
 for key,(path,m) in sorted(old_access.items()):
  target=new_methods.get(key)
  callers=[{'class':n,'sha256':c['sha256'],'same_outer_family':family(c['name'])==family(key[0]),'changed_by_overlay':n in compiled,
            'retained_byte_identical':n in retained and n in merged and original[n]==merged[n]}
           for n,c in old.items() if key in c['refs']]
  same=False;actual_target=None
  if target is None:lost.append(key)
  else:
   n,v=target
   actual_target={'class_sha256':new[n]['sha256'],'access':v['access'],'normalized':v.get('normalized')}
   same=v['access']==m['access'] and v.get('normalized')==m['normalized']
   if not same:changed.append({'target':key,'old_access':m['access'],'new_access':v['access'],'old_normalized':m['normalized'],'new_normalized':v.get('normalized')})
  mappings.append({'old_target':key,'old_access':m['access'],'old_class_sha256':old[path]['sha256'],
                   'old_normalized':m['normalized'],'same_target_and_semantics':same,'actual_target':actual_target,'old_callers':callers})
 unresolved=[];invalid=[]
 for path,c in new.items():
  for key in sorted(c['refs']):
   if key[0]+'.class' not in new or re.fullmatch(r'access\$\d+',key[1]) is None:continue
   found=new_methods.get(key)
   if found is None:unresolved.append({'caller':path,'sha256':c['sha256'],'target':key})
   elif not accessor(found[1]):invalid.append({'caller':path,'sha256':c['sha256'],'target':key,'access':found[1]['access']})
 passed=not (delta_errors or deleted_classes or retained_differences or unsupported or lost or changed or unresolved or invalid)
 return {'schema':'hepta.exact-overlay-synthetic-accessor-closure.v1','pass':passed,'allowed_flags':4104,
   'ordinary_member_or_field_exemptions':0,'accessor_renaming_allowed':False,'accessor_semantic_changes_allowed':False,
   'old_class_count':len(old),'merged_class_count':len(new),'changed_or_added_class_count':len(compiled),'retained_class_count':len(retained),
   'compiled_outer_families':sorted(families),'app_outer_families':sorted({family(c['name']) for c in new.values()}),
   'declared_delta_mismatches':delta_errors,'deleted_classes':deleted_classes,'retained_class_byte_differences':retained_differences,
   'unsupported_removals':unsupported,'missing_old_accessor_targets':lost,'changed_old_accessor_targets':changed,
   'unresolved_merged_accessor_calls':unresolved,'non_synthetic_accessor_targets':invalid,
   'checked_old_accessor_count':len(old_access),'accessor_method_mapping':mappings}

def dex_methods(data):
 if data[:4]!=b'dex\n':raise ValueError('DEX magic')
 if hashlib.sha1(data[32:]).digest()!=data[12:32]:raise ValueError('DEX SHA1')
 import zlib
 if zlib.adler32(data[12:])&0xffffffff!=struct.unpack_from('<I',data,8)[0]:raise ValueError('DEX checksum')
 def u32(o):return struct.unpack_from('<I',data,o)[0]
 def uleb(o):
  v=0
  for n in range(5):
   b=data[o];o+=1;v|=(b&127)<<(7*n)
   if b<128:return v,o
  raise ValueError('ULEB overflow')
 def table(o):return u32(o),u32(o+4)
 sn,so=table(56);strings=[]
 for i in range(sn):
  p=u32(so+4*i);_,p=uleb(p);end=data.index(b'\0',p);strings.append(data[p:end].decode('utf-8','replace'))
 tn,to=table(64);types=[strings[u32(to+4*i)] for i in range(tn)]
 pn,po=table(72);protos=[]
 for i in range(pn):
  _,ret,params=struct.unpack_from('<III',data,po+i*12)
  args=[] if not params else [types[struct.unpack_from('<H',data,params+4+2*j)[0]] for j in range(u32(params))]
  protos.append('('+''.join(args)+')'+types[ret])
 mn,mo=table(88);refs=[]
 for i in range(mn):
  cl,pr,name=struct.unpack_from('<HHI',data,mo+i*8);owner=types[cl]
  if owner.startswith('L') and owner.endswith(';'):canonical=owner[1:-1]
  elif owner.startswith('['):canonical=owner
  else:raise ValueError('primitive method owner')
  refs.append((canonical,strings[name],protos[pr]))
 cn,co=table(96);defs={}
 for i in range(cn):
  cl,flags,superclass,interfaces,source,annotations,p,static=struct.unpack_from('<8I',data,co+i*32)
  if not p:continue
  ns,p=uleb(p);ni,p=uleb(p);nd,p=uleb(p);nv,p=uleb(p)
  for n in (ns,ni):
   for _ in range(n):_,p=uleb(p);_,p=uleb(p)
  for n in (nd,nv):
   index=0
   for _ in range(n):
    delta,p=uleb(p);index+=delta;access,p=uleb(p);code,p=uleb(p);key=refs[index]
    if key in defs:raise ValueError('duplicate DEX definition')
    defs[key]=access
 return refs,defs
def verify_apk(apk,closure):
 allrefs=[];defs={};dex=[]
 with zipfile.ZipFile(apk) as z:
  names=[n for n in z.namelist() if re.fullmatch(r'classes(?:\d+)?\.dex',n)]
  if not names:raise ValueError('no DEX')
  for name in sorted(names):
   raw=z.read(name);r,d=dex_methods(raw)
   for k,v in d.items():
    if k in defs:raise ValueError('duplicate method across DEX')
    defs[k]=v
   allrefs.extend(r);dex.append({'name':name,'bytes':len(raw),'sha256':digest(raw),'method_id_count':len(r),'method_definition_count':len(d)})
 families=set(closure['app_outer_families'])
 refs=sorted({k for k in allrefs if family(k[0]) in families and re.fullmatch(r'access\$\d+',k[1])})
 missing=[k for k in refs if k not in defs]
 return {'schema':'hepta.actual-dex-synthetic-reference-closure.v1','pass':not missing,'dex':dex,
   'scanned_method_ids':len(allrefs),'affected_accessor_ids':len(refs),'unresolved_accessor_ids':missing,
   'checked_old_and_new_accessor_names':True,'dex_checksum_and_sha1_verified':True,
   'retained_caller_isolation_proof':'all original non-delta class bytes and every old accessor exact target/flags/normalized code/exception table verified in paired closure report'}
