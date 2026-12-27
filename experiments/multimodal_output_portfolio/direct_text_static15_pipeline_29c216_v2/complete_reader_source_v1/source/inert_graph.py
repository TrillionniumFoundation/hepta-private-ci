"""Inert read-only graph validator extracted from the frozen MM4 reader.
No Encoder, candidate import, constructor, live restore, model, or callback API.
See INERT_READER_PROVENANCE.json for exact function-body AST identities.
"""
from array import array
from collections import OrderedDict
from fractions import Fraction
from pathlib import Path
import hashlib,struct
import numpy as np
from audit_io import parse as parse_json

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


class GraphView:
    """Bounded offset-indexed inert reader. Never restores a live class."""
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


    def close(self):
        self.cache.clear();self.part_of=array('I');self.offsets=array('I');self.lengths=array('I')
        self.closed=True


