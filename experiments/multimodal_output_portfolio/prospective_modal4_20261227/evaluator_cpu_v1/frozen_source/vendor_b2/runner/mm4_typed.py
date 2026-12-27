"""Lossless bounded graphs above unchanged HN4GC04 framing; source-only.

Numeric stencil objects exceed its250k-node limit. Logical ACK requires the
complete part list. Ordinary readback is inert; separately admitted Stage B
may restore exact registered fields without constructors or numerical replay.
"""
from array import array
from collections import OrderedDict
from dataclasses import fields,is_dataclass
from fractions import Fraction
from pathlib import Path
import hashlib,importlib,struct
import numpy as np
from n4_return_pack import compact,parse_json

GRAPH_SCHEMA='ndu.modal4.lossless-logical-graph.v1'
PART_SCHEMA='ndu.modal4.lossless-graph-part.v1'
INERT='__retained_class__'
MAX_NODES=1_000_000
MAX_VISITS=16_000_000
MAX_DEPTH=128
MAX_PARTS=512
NODE_BYTES=4<<20
MAX_NODE_LINE=2<<20
POOL_BYTES=16<<20
MAX_ARRAY_BYTES=16<<20
MAX_ARRAY_WORD_BYTES=MAX_ARRAY_BYTES-65548
MAX_INT_BITS=4096
MAX_STRING_BYTES=1<<20
MAX_POOL_ITEMS=4096
MISSING=0xffffffff
REGISTRY_SHA='15ae959df045408523aae71c30371df60cde1677215aac0ee4f5c909c4666479'
_raw=Path(__file__).with_name('CLASS_REGISTRY.json').read_bytes()
if hashlib.sha256(_raw).hexdigest()!=REGISTRY_SHA:raise ValueError('Frozen class registry')
CLASS_FIELDS={k:tuple(v) for k,v in parse_json(_raw)['classes'].items()}
del _raw

def admitted_classes():
    """Only after caller authenticates all imported source bytes."""
    result={}
    for name,members in CLASS_FIELDS.items():
        module,attr=name.rsplit('.',1);cls=getattr(importlib.import_module(module),attr)
        if (not isinstance(cls,type) or not is_dataclass(cls)
            or cls.__module__+'.'+cls.__qualname__!=name
            or tuple(f.name for f in fields(cls))!=members):
            raise TypeError('Pinned exact dataclass registry differs: '+name)
        result[name]=cls
    return result

def word_bytes(a):
    if (type(a) is not np.ndarray or a.dtype.hasobject or a.dtype.fields is not None
        or a.dtype.metadata is not None or a.ndim>64 or a.nbytes>MAX_ARRAY_WORD_BYTES):
        raise TypeError('Bounded original unstructured array')
    return a.tobytes(order='C')

def scalar_cell(value):
    t=type(value)
    if value is None or t is bool:return value
    if t is int:
        if value.bit_length()>MAX_INT_BITS:raise ValueError('Integer4096bit bound')
        return value
    if t is str:
        if len(value.encode('utf8'))>MAX_STRING_BYTES:raise ValueError('String bound')
        return value
    if t is float:
        # Failed nonfinite numerical returns must also be retained, unaltered.
        return {'f64':struct.pack('<d',value).hex(),'display':value.hex()}
    if t is Fraction:
        if max(value.numerator.bit_length(),value.denominator.bit_length())>MAX_INT_BITS:
            raise ValueError('Fraction4096bit bound')
        return {'fraction':[str(value.numerator),str(value.denominator)]}
    if isinstance(value,np.generic):
        if value.dtype.hasobject or value.dtype.fields is not None or value.dtype.metadata:
            raise TypeError('Plain numeric NumPy scalar')
        return {'numpy_scalar':value.dtype.str,'raw':value.tobytes().hex()}
    raise TypeError('Not an allowed scalar')

def scalar_value(cell):
    if cell is None or type(cell) in (bool,int,str):
        if scalar_cell(cell)!=cell:raise ValueError('Scalar declaration')
        return cell
    if type(cell) is not dict:raise TypeError('Typed cell')
    if set(cell)=={'f64','display'}:
        raw=bytes.fromhex(cell['f64'])
        if len(raw)!=8:raise ValueError('F64 word width')
        value=struct.unpack('<d',raw)[0]
        if value.hex()!=cell['display']:raise ValueError('F64 display differs')
        return value
    if set(cell)=={'fraction'}:
        pair=cell['fraction']
        if type(pair) is not list or len(pair)!=2 or any(type(s) is not str for s in pair):
            raise ValueError('Fraction pair')
        n,d=(int(s) for s in pair)
        if d<=0 or max(n.bit_length(),d.bit_length())>MAX_INT_BITS:raise ValueError('Fraction domain')
        value=Fraction(n,d)
        if [str(value.numerator),str(value.denominator)]!=pair:raise ValueError('Reduced Fraction')
        return value
    if set(cell)=={'numpy_scalar','raw'}:
        dtype=np.dtype(cell['numpy_scalar']);raw=bytes.fromhex(cell['raw'])
        if dtype.hasobject or dtype.fields is not None or dtype.metadata or len(raw)!=dtype.itemsize:
            raise ValueError('Plain NumPy scalar words')
        return np.frombuffer(raw,dtype=dtype)[0]
    raise ValueError('Unknown scalar encoding')

class Encoder:
    """Stream postorder nodes; preserve all fields/words/local object aliases.

    Each independent array reads current words. No cross-call object-id cache.
    Parts are ordinary bounded captures. Only the caller may issue final ACK.
    """
    def __init__(self,logical_id,emit_part,classes):
        if type(logical_id) is not int or logical_id<1 or not callable(emit_part):
            raise TypeError('Logical id and part sink')
        if set(classes)!=set(CLASS_FIELDS):raise ValueError('Complete class allowlist')
        self.logical_id,self.emit_part,self.classes=logical_id,emit_part,classes
        self.seen,self.active,self.parts={},set(),[]
        self.lines,self.arrays,self.bytes_pool=[],[],[]
        self.line_bytes=self.pool_bytes=self.visits=self.node_count=0
        self.max_depth=self.array_words=self.payload_bytes=0
        self.lines_sha=hashlib.sha256();self.closed=False

    def _flush(self):
        if not self.lines and not self.arrays and not self.bytes_pool:return
        if len(self.parts)>=MAX_PARTS:raise ValueError('Logical part count bound')
        raw=b''.join(self.lines)
        value={'schema':PART_SCHEMA,'logical_id':self.logical_id,'part':len(self.parts),
            'nodes_jsonl':raw,'arrays':tuple(self.arrays),'byte_values':tuple(self.bytes_pool)}
        pin=self.emit_part(value)
        self.parts.append({'part':len(self.parts),'capture':pin,'node_bytes':len(raw),
            'node_sha256':hashlib.sha256(raw).hexdigest(),'array_count':len(self.arrays),
            'byte_value_count':len(self.bytes_pool)})
        self.lines.clear();self.arrays.clear();self.bytes_pool.clear()
        self.line_bytes=self.pool_bytes=0

    def _line(self,row):
        raw=compact(row)
        if len(raw)>MAX_NODE_LINE:raise ValueError('One typed node line bound')
        if self.line_bytes+len(raw)>NODE_BYTES:self._flush()
        self.lines.append(raw);self.line_bytes+=len(raw);self.lines_sha.update(raw)

    def _pool(self,original,is_array):
        if is_array:
            raw=word_bytes(original)
            value=np.frombuffer(raw,dtype=original.dtype).reshape(original.shape,order='C')
            if original.flags.f_contiguous and not original.flags.c_contiguous:
                frozen=value.tobytes(order='F')
                value=np.frombuffer(frozen,dtype=original.dtype).reshape(original.shape,order='F')
            value.setflags(write=False)
        else:
            if type(original) is not bytes or len(original)>MAX_ARRAY_BYTES:
                raise ValueError('Complete immutable byte/payload bound')
            raw=value=original
        if (self.pool_bytes+len(raw)>POOL_BYTES
            or len(self.arrays)+len(self.bytes_pool)>=MAX_POOL_ITEMS):self._flush()
        pool=self.arrays if is_array else self.bytes_pool
        slot=[len(self.parts),len(pool)];pool.append(value);self.pool_bytes+=len(raw)
        return slot,hashlib.sha256(raw).hexdigest(),len(raw)

    def _walk(self,value,depth):
        self.visits+=1;self.max_depth=max(self.max_depth,depth)
        if self.visits>MAX_VISITS or depth>MAX_DEPTH:raise ValueError('Graph visits/depth')
        t=type(value)
        if value is None or t in (bool,int,str,float,Fraction) or isinstance(value,np.generic):
            return scalar_cell(value)
        if not (t in (tuple,list,dict,bytes,np.ndarray) or (not isinstance(value,type) and is_dataclass(value))):
            raise TypeError('No opaque object in actual return: '+t.__name__)
        identity=id(value)
        if identity in self.active:raise ValueError('No cyclic returned graphs')
        if identity in self.seen:return {'ref':self.seen[identity]}
        if self.node_count>=MAX_NODES:raise ValueError('Logical1M-node bound')
        token=self.node_count;self.node_count+=1;self.seen[identity]=token;self.active.add(identity)
        if t is np.ndarray:
            slot,digest,count=self._pool(value,True);self.array_words+=count
            row={'id':token,'kind':'array','slot':slot,'dtype':value.dtype.str,
                'shape':list(value.shape),'word_sha256':digest,'word_bytes':count,
                'order':'F' if value.flags.f_contiguous and not value.flags.c_contiguous else 'C'}
        elif t is bytes:
            slot,digest,count=self._pool(value,False);self.payload_bytes+=count
            row={'id':token,'kind':'bytes','slot':slot,'bytes':count,'sha256':digest}
        elif t in (tuple,list):
            row={'id':token,'kind':t.__name__,'items':[self._walk(x,depth+1) for x in value]}
        elif t is dict:
            row={'id':token,'kind':'dict','items':[[self._walk(k,depth+1),self._walk(v,depth+1)] for k,v in value.items()]}
        else:
            name=t.__module__+'.'+t.__qualname__;members=tuple(f.name for f in fields(value))
            if self.classes.get(name) is not t or CLASS_FIELDS.get(name)!=members:
                raise TypeError('Unadmitted exact dataclass: '+name)
            row={'id':token,'kind':'class','class':name,
                'fields':[[k,self._walk(getattr(value,k),depth+1)] for k in members]}
        self._line(row);self.active.remove(identity)
        return {'ref':token}

    def encode(self,value):
        if self.closed:raise RuntimeError('One encoder per logical return')
        try:
            root=self._walk(value,0);self._flush()
            return {'schema':GRAPH_SCHEMA,'logical_id':self.logical_id,'root':root,
                'node_count':self.node_count,'parts':tuple(self.parts),
                'node_lines_sha256':self.lines_sha.hexdigest(),
                'stats':{'visits':self.visits,'max_depth':self.max_depth,
                    'independent_array_word_bytes':self.array_words,
                    'independent_immutable_byte_bytes':self.payload_bytes},
                'limits':{'nodes':MAX_NODES,'visits':MAX_VISITS,'depth':MAX_DEPTH,
                    'parts':MAX_PARTS,'node_fragment_bytes':NODE_BYTES,'pool_bytes':POOL_BYTES}}
        finally:
            self.closed=True;self.seen.clear();self.active.clear()
            self.lines.clear();self.arrays.clear();self.bytes_pool.clear()

class GraphView:
    """Offset-indexed full validation; never duplicate the whole Python graph.

    Three u32 arrays cost12 bytes/node. At most two immutable fragments are
    cached, each at most4MiB node bytes plus16MiB array/payload body.
    """
    def __init__(self,manifest,load_part):
        if (type(manifest) is not dict or manifest.get('schema')!=GRAPH_SCHEMA
            or set(manifest)!={'schema','logical_id','root','node_count','parts','node_lines_sha256','stats','limits'}
            or type(manifest.get('logical_id')) is not int or manifest['logical_id']<1
            or type(manifest.get('node_count')) is not int or not 0<=manifest['node_count']<=MAX_NODES
            or type(manifest.get('parts')) is not tuple or len(manifest['parts'])>MAX_PARTS):
            raise ValueError('Complete bounded logical graph manifest')
        if manifest['limits']!={'nodes':MAX_NODES,'visits':MAX_VISITS,'depth':MAX_DEPTH,
            'parts':MAX_PARTS,'node_fragment_bytes':NODE_BYTES,'pool_bytes':POOL_BYTES}:
            raise ValueError('The frozen logical bounds cannot be overridden by a record')
        self.manifest,self.load_part=manifest,load_part;self.n=manifest['node_count']
        self.cache=OrderedDict();self.closed=False
        self.part_of=array('I',[MISSING])*self.n
        self.offsets=array('I',[0])*self.n;self.lengths=array('I',[0])*self.n
        self.indexed_nodes=self.parts_loaded=self.cache_evictions=0
        self._build()

    def _part(self,i):
        if self.closed:raise ValueError('Closed graph view')
        if type(i) is not int or not 0<=i<len(self.manifest['parts']):raise ValueError('Part index')
        if i in self.cache:self.cache.move_to_end(i);return self.cache[i]
        pin=self.manifest['parts'][i];value=self.load_part(pin['capture'])
        if (type(pin) is not dict or set(pin)!={'part','capture','node_bytes','node_sha256','array_count','byte_value_count'}
            or any(type(pin[k]) is not int or pin[k]<0 for k in ('part','node_bytes','array_count','byte_value_count'))):
            raise ValueError('Exact immutable fragment descriptor')
        if (type(value) is not dict or set(value)!={'schema','logical_id','part','nodes_jsonl','arrays','byte_values'}
            or value['schema']!=PART_SCHEMA or value['logical_id']!=self.manifest['logical_id']
            or value['part']!=i or pin['part']!=i or type(value['nodes_jsonl']) is not bytes
            or len(value['nodes_jsonl'])>NODE_BYTES or len(value['nodes_jsonl'])!=pin['node_bytes']
            or hashlib.sha256(value['nodes_jsonl']).hexdigest()!=pin['node_sha256']
            or type(value['arrays']) is not tuple or type(value['byte_values']) is not tuple
            or len(value['arrays'])!=pin['array_count'] or len(value['byte_values'])!=pin['byte_value_count']):
            raise ValueError('Lossless fragment identity/shape differs')
        if (any(type(a) is not np.ndarray for a in value['arrays'])
            or any(type(b) is not bytes for b in value['byte_values'])
            or len(value['arrays'])+len(value['byte_values'])>MAX_POOL_ITEMS
            or sum(a.nbytes for a in value['arrays'])+sum(len(b) for b in value['byte_values'])>POOL_BYTES):
            raise ValueError('Fragment pool bound')
        self.parts_loaded+=1;self.cache[i]=value
        while len(self.cache)>2:self.cache.popitem(last=False);self.cache_evictions+=1
        return value

    def _build(self):
        digest=hashlib.sha256()
        try:
            for i in range(len(self.manifest['parts'])):
                raw=self._part(i)['nodes_jsonl'];at=0
                while at<len(raw):
                    end=raw.find(b'\n',at)
                    if end<0 or end-at+1>MAX_NODE_LINE:raise ValueError('Complete bounded JSONL node')
                    line=raw[at:end+1];digest.update(line);row=parse_json(line)
                    token=row.get('id') if type(row) is dict else None
                    if type(token) is not int or not 0<=token<self.n or self.part_of[token]!=MISSING:
                        raise ValueError('Unique complete logical node ids')
                    self.part_of[token]=i;self.offsets[token]=at;self.lengths[token]=end-at+1
                    self.indexed_nodes+=1;at=end+1
            if self.indexed_nodes!=self.n or digest.hexdigest()!=self.manifest['node_lines_sha256']:
                raise ValueError('Complete ordered node stream identity')
        except BaseException:self.close();raise

    def node(self,token):
        if self.closed or type(token) is not int or not 0<=token<self.n:raise ValueError('Logical reference')
        raw=self._part(self.part_of[token])['nodes_jsonl'];at=self.offsets[token]
        row=parse_json(raw[at:at+self.lengths[token]])
        if type(row) is not dict or row.get('id')!=token:raise ValueError('Node offset changed')
        return row

    def _pool_value(self,row,array_value):
        slot=row['slot']
        if type(slot) is not list or len(slot)!=2 or any(type(x) is not int for x in slot):
            raise ValueError('Immutable pool slot')
        part=self._part(slot[0]);values=part['arrays' if array_value else 'byte_values']
        if not 0<=slot[1]<len(values):raise ValueError('Pool slot outside part')
        value=values[slot[1]]
        if array_value:
            if (type(value) is not np.ndarray or value.flags.writeable
                or value.dtype.str!=row['dtype'] or list(value.shape)!=row['shape']):
                raise ValueError('Immutable array type/shape')
            if row['order'] not in ('C','F'):raise ValueError('Canonical original snapshot order')
            raw=word_bytes(value)
            if len(raw)!=row['word_bytes'] or hashlib.sha256(raw).hexdigest()!=row['word_sha256']:
                raise ValueError('Independent array snapshot complete raw words')
            # Old CAS may share equal C-order words from differently laid-out
            # arrays. The logical node preserves canonical C/F snapshot order.
            if not (value.flags.f_contiguous if row['order']=='F' else value.flags.c_contiguous):
                backing=value.tobytes(order=row['order'])
                value=np.frombuffer(backing,dtype=value.dtype).reshape(value.shape,order=row['order'])
                value.setflags(write=False)
        elif (type(value) is not bytes or len(value)>MAX_ARRAY_BYTES or len(value)!=row['bytes']
              or hashlib.sha256(value).hexdigest()!=row['sha256']):
            raise ValueError('Original complete immutable byte value')
        return value

    @staticmethod
    def _members(row):
        kind=row.get('kind')
        if kind in ('tuple','list','dict'):
            if set(row)!={'id','kind','items'} or type(row['items']) is not list:
                raise ValueError('Complete container fields')
            if kind=='dict':
                if any(type(p) is not list or len(p)!=2 for p in row['items']):raise ValueError('Ordered pairs')
                return [x for pair in row['items'] for x in pair]
            return row['items']
        if kind=='class':
            if (set(row)!={'id','kind','class','fields'} or row['class'] not in CLASS_FIELDS
                or type(row['fields']) is not list
                or any(type(p) is not list or len(p)!=2 for p in row['fields'])
                or tuple(p[0] for p in row['fields'])!=CLASS_FIELDS[row['class']]):
                raise ValueError('Exact inert dataclass field allowlist')
            return [p[1] for p in row['fields']]
        if kind=='array':
            if set(row)!={'id','kind','slot','dtype','shape','word_sha256','word_bytes','order'}:
                raise ValueError('Complete array node')
            return []
        if kind=='bytes':
            if set(row)!={'id','kind','slot','bytes','sha256'}:raise ValueError('Complete byte node')
            return []
        raise ValueError('Unknown logical node kind')

    def validate(self):
        state=bytearray(self.n)
        pools=set()
        stats={'visits':0,'nodes':0,'alias_refs':0,'arrays':0,'array_bytes':0,
            'bytes_values':0,'byte_value_bytes':0,'max_depth':0,'mapping_keys':0,'class_counts':{}}
        def walk(cell,depth):
            stats['visits']+=1;stats['max_depth']=max(stats['max_depth'],depth)
            if stats['visits']>MAX_VISITS or depth>MAX_DEPTH:raise ValueError('Readback graph bound')
            if type(cell) is not dict or set(cell)!={'ref'}:scalar_value(cell);return
            token=cell['ref']
            if type(token) is not int or not 0<=token<self.n:raise ValueError('Reference range')
            if state[token]==1:raise ValueError('Cyclic logical graph')
            if state[token]==2:stats['alias_refs']+=1;return
            state[token]=1;stats['nodes']+=1;row=self.node(token);members=self._members(row)
            if row['kind'] in ('array','bytes'):
                value=self._pool_value(row,row['kind']=='array')
                pool=(row['kind'],*row['slot'])
                if pool in pools:raise ValueError('Each independent node has its own retained pool slot')
                pools.add(pool)
                if row['kind']=='array':stats['arrays']+=1;stats['array_bytes']+=value.nbytes
                else:stats['bytes_values']+=1;stats['byte_value_bytes']+=len(value)
            if row['kind']=='class':
                name=row['class'];stats['class_counts'][name]=stats['class_counts'].get(name,0)+1
            for member in members:walk(member,depth+1)
            if row['kind']=='dict':
                keys=set()
                for key,_ in row['items']:
                    k=self.materialize(key,max_nodes=4096)
                    try:
                        if k in keys:raise ValueError('Duplicate decoded mapping key')
                        keys.add(k)
                    except TypeError as error:raise ValueError('Unhashable decoded key') from error
                    stats['mapping_keys']+=1
            state[token]=2
        try:
            walk(self.manifest['root'],0)
            if stats['nodes']!=self.n:raise ValueError('Unreachable logical nodes')
            expected_pools={('array',i,j) for i,p in enumerate(self.manifest['parts']) for j in range(p['array_count'])}
            expected_pools.update(('bytes',i,j) for i,p in enumerate(self.manifest['parts']) for j in range(p['byte_value_count']))
            if pools!=expected_pools:raise ValueError('No ignored or unreachable retained array/byte pool item')
            actual={'visits':stats['visits'],'max_depth':stats['max_depth'],
                'independent_array_word_bytes':stats['array_bytes'],
                'independent_immutable_byte_bytes':stats['byte_value_bytes']}
            if actual!=self.manifest['stats']:raise ValueError('Complete original graph count declarations')
            return {'passed':True,**stats,'full_typed_graph_checked':True,
                'numerical_replay_calls':0,'live_classes_restored':0}
        finally:state.clear();pools.clear();walk=None

    def materialize(self,cell=None,*,max_nodes=32768):
        """Small selected return only; full endpoint uses validate/compare."""
        if type(max_nodes) is not int or not 1<=max_nodes<=32768:raise ValueError('Small projection bound')
        root=self.manifest['root'] if cell is None else cell
        seen,active={},set();visits=0
        def walk(c,depth):
            nonlocal visits
            visits+=1
            if visits>MAX_VISITS or depth>MAX_DEPTH:raise ValueError('Projection visits/depth')
            if type(c) is not dict or set(c)!={'ref'}:return scalar_value(c)
            token=c['ref']
            if type(token) is not int or not 0<=token<self.n:raise ValueError('Projection reference range')
            if token in active:raise ValueError('Cyclic projection')
            if token in seen:return seen[token]
            if len(seen)+len(active)>=max_nodes:raise ValueError('No accidental full-graph materialization')
            active.add(token);row=self.node(token);self._members(row);kind=row['kind']
            if kind in ('array','bytes'):
                value=self._pool_value(row,kind=='array')
                # CAS shares immutable backing bytes, not distinct-node identity.
                # Repeated logical refs use seen; separate array nodes get a view.
                if kind=='array':value=value.view();value.setflags(write=False)
            elif kind=='tuple':value=tuple(walk(x,depth+1) for x in row['items'])
            elif kind=='list':value=[walk(x,depth+1) for x in row['items']]
            elif kind=='dict':
                value={}
                for k,v in row['items']:
                    k=walk(k,depth+1)
                    if k in value:raise ValueError('Duplicate ordered key')
                    value[k]=walk(v,depth+1)
            else:value={INERT:row['class'],**{k:walk(v,depth+1) for k,v in row['fields']}}
            active.remove(token);seen[token]=value;return value
        try:return walk(root,0)
        finally:seen.clear();active.clear();walk=None

    def restore_live(self,classes):
        """Saved-word restore ONLY after external source/job/archive admission.

        No __init__, seal, forward or sampling. Pure qualification supplies
        synthetic versions of all27 types; real admission is a separate gate.
        """
        if set(classes)!=set(CLASS_FIELDS):raise ValueError('All27 exact source-bound classes')
        for name,cls in classes.items():
            if (not isinstance(cls,type) or not is_dataclass(cls)
                or cls.__module__+'.'+cls.__qualname__!=name
                or tuple(f.name for f in fields(cls))!=CLASS_FIELDS[name]):
                raise TypeError('Exact live restoration registry differs')
        validation=self.validate();seen={};active=set();reverse={};visits=0
        def walk(cell,depth):
            nonlocal visits
            visits+=1
            if visits>MAX_VISITS or depth>MAX_DEPTH:raise ValueError('Finite whole live restoration')
            if type(cell) is not dict or set(cell)!={'ref'}:return scalar_value(cell)
            token=cell['ref']
            if type(token) is not int or not 0<=token<self.n:raise ValueError('Live reference range')
            if token in active:raise ValueError('No cyclic live graph')
            if token in seen:return seen[token]
            if len(seen)+len(active)>=MAX_NODES:raise ValueError('Live1M-node bound')
            active.add(token);row=self.node(token);self._members(row);kind=row['kind']
            if kind=='array':
                value=self._pool_value(row,True).view();value.setflags(write=False)
            elif kind=='bytes':value=memoryview(self._pool_value(row,False)).tobytes()
            elif kind=='tuple':value=tuple(walk(c,depth+1) for c in row['items'])
            elif kind=='list':value=[walk(c,depth+1) for c in row['items']]
            elif kind=='dict':
                value={}
                for key,item in row['items']:
                    key=walk(key,depth+1)
                    if key in value:raise ValueError('Duplicate exact restored mapping key')
                    value[key]=walk(item,depth+1)
            else:
                value=object.__new__(classes[row['class']])
                for name,c in row['fields']:object.__setattr__(value,name,walk(c,depth+1))
            if id(value) in reverse and reverse[id(value)]!=token:
                raise ValueError('Independent saved nodes collapsed during restore')
            reverse[id(value)]=token;seen[token]=value;active.remove(token)
            return value
        try:
            restored=walk(self.manifest['root'],0)
            if len(seen)!=self.n:raise ValueError('Every saved node restored exactly once')
            comparison=self.compare_original(restored,classes)
            return restored,{'schema':'ndu.modal4.registered-live-word-restore.v1','passed':True,
                'nodes':len(seen),'visits':visits,'registry_types':27,'typed_validation':validation,
                'complete_saved_word_comparison':comparison,'constructors_called':0,
                'new_model_forward_seal_sampling_calls':0,
                'external_source_normal_archive_and_generation_admission_required':True}
        finally:seen.clear();active.clear();reverse.clear();walk=None

    def compare_original(self,original,classes):
        """Whole words/types/ordered fields/aliases, without another large graph."""
        seen,reverse,active={},{},set()
        stats={'visits':0,'nodes':0,'arrays':0,'array_bytes':0,'alias_refs':0}
        def walk(cell,actual,depth):
            stats['visits']+=1
            if stats['visits']>MAX_VISITS or depth>MAX_DEPTH:raise ValueError('Original comparison bound')
            if type(cell) is not dict or set(cell)!={'ref'}:
                expected=scalar_cell(actual)
                if type(expected) is not type(cell) or expected!=cell:raise ValueError('Exact scalar type/words differ')
                return
            token=cell['ref'];identity=id(actual)
            if type(token) is not int or not 0<=token<self.n:raise ValueError('Original reference range')
            if token in active:raise ValueError('Cyclic original comparison')
            if token in seen:
                if seen[token]!=identity:raise ValueError('Original alias topology differs')
                stats['alias_refs']+=1;return
            if identity in reverse and reverse[identity]!=token:raise ValueError('Distinct-node topology differs')
            seen[token]=identity;reverse[identity]=token;active.add(token);stats['nodes']+=1
            row=self.node(token);self._members(row);kind=row['kind'];t=type(actual)
            if kind=='array':
                saved=self._pool_value(row,True)
                if t is not np.ndarray or saved.dtype!=actual.dtype or saved.shape!=actual.shape:
                    raise TypeError('Original array declaration differs')
                order='F' if actual.flags.f_contiguous and not actual.flags.c_contiguous else 'C'
                if order!=row['order'] or word_bytes(saved)!=word_bytes(actual):
                    raise ValueError('Complete numerical snapshot words/order differ')
                stats['arrays']+=1;stats['array_bytes']+=actual.nbytes
            elif kind=='bytes':
                if t is not bytes or self._pool_value(row,False)!=actual:raise ValueError('Immutable bytes differ')
            elif kind in ('tuple','list'):
                if t is not (tuple if kind=='tuple' else list) or len(actual)!=len(row['items']):
                    raise TypeError('Original sequence differs')
                for c,a in zip(row['items'],actual):walk(c,a,depth+1)
            elif kind=='dict':
                if t is not dict or len(actual)!=len(row['items']):raise TypeError('Ordered mapping differs')
                for (kc,vc),(k,v) in zip(row['items'],actual.items()):walk(kc,k,depth+1);walk(vc,v,depth+1)
            else:
                if classes.get(row['class']) is not t:raise TypeError('Exact dataclass differs')
                if tuple(f.name for f in fields(actual))!=CLASS_FIELDS[row['class']]:raise ValueError('Class fields')
                for k,c in row['fields']:walk(c,getattr(actual,k),depth+1)
            active.remove(token)
        try:
            walk(self.manifest['root'],original,0)
            if stats['nodes']!=self.n:raise ValueError('Incomplete original graph comparison')
            return {'passed':True,**stats,'full_original_words':True,'new_owner_seal_or_forward':False}
        finally:seen.clear();reverse.clear();active.clear();walk=None

    def close(self):
        self.cache.clear();self.part_of=array('I');self.offsets=array('I');self.lengths=array('I')
        self.closed=True
