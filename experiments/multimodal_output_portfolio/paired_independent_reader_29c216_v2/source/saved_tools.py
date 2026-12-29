"""Small inert projections and word comparisons; no model/codec evaluation."""
from fractions import Fraction
import math
import struct
import numpy as np
from reader_io import require, pin, encoded
from inert_graph import INERT, scalar_value

def public(value):
    if value is None or type(value) in (bool, int, str): return value
    if type(value) is float:
        return value if math.isfinite(value) else {'binary64_hex': struct.pack('>d',value).hex()}
    if type(value) is Fraction:
        return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if type(value) in (list,tuple): return [public(v) for v in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k:public(v) for k,v in value.items()}
    raise TypeError('Only the original explicit public projection')

def words(value):
    """Type-preserving comparable descriptor; arrays/bytes retain whole SHA."""
    if value is None or type(value) in (bool,int,str): return value
    if type(value) is float: return {'f64be':struct.pack('>d',value).hex()}
    if type(value) is Fraction: return {'fraction':[str(value.numerator),str(value.denominator)]}
    if type(value) is bytes: return {'bytes':pin(value)}
    if type(value) is np.ndarray:
        require(not value.dtype.hasobject and value.dtype.fields is None,'plain retained array')
        return {'array':{'dtype':value.dtype.str,'shape':list(value.shape),**pin(value.tobytes(order='C'))}}
    if isinstance(value,np.generic): return {'numpy_scalar':value.dtype.str,'raw':value.tobytes().hex()}
    if type(value) in (list,tuple): return {type(value).__name__:[words(v) for v in value]}
    if type(value) is dict:
        # Original graph order remains in the CAS. Dict value equality, as in
        # the original native client, must not depend on insertion order.
        items=[[words(k),words(v)] for k,v in value.items()]
        return {'dict':sorted(items,key=lambda pair:encoded(pair[0]))}
    raise TypeError('No live object allowed in inert word comparison')

def same(a,b): return encoded(words(a)) == encoded(words(b))

def fword(value):
    require(type(value) is float and math.isfinite(value),'finite original binary64 scalar')
    return struct.pack('>d',value).hex()

def unword(value):
    require(type(value) is str and len(value)==16 and all(c in '0123456789abcdef' for c in value),
            'canonical original big-endian binary64 word')
    answer=struct.unpack('>d',bytes.fromhex(value))[0]
    require(math.isfinite(answer),'finite saved native word')
    return answer

def rational(value):
    if type(value) is Fraction:return value
    if type(value) is dict and set(value)=={'numerator','denominator'}:
        n,d=value['numerator'],value['denominator']
        require(type(n) is str and type(d) is str,'exact rational strings')
        result=Fraction(int(n),int(d))
        require([str(result.numerator),str(result.denominator)]==[n,d],'canonical reduced rational')
        return result
    raise TypeError('Saved exact Fraction required')

def fields(view,cell=None):
    cell=view.manifest['root'] if cell is None else cell
    if type(cell) is not dict or set(cell)!={'ref'}:return {}
    node=view.node(cell['ref'])
    if node['kind']=='class':return dict(node['fields'])
    if node['kind']!='dict':return {}
    result={}
    for key,value in node['items']:
        name=view.materialize(key,max_nodes=4096)
        require(name not in result,'unique inert projected key')
        result[name]=value
    return result

def at(view,path,cell=None):
    cell=view.manifest['root'] if cell is None else cell
    for key in path:
        require(type(cell) is dict and set(cell)=={'ref'},'path enters complete container')
        node=view.node(cell['ref'])
        if node['kind'] in ('tuple','list'):
            require(type(key) is int and 0<=key<len(node['items']),'sequence index')
            cell=node['items'][key]
        else:
            members=fields(view,cell);require(key in members,'present original field '+repr(key))
            cell=members[key]
    return cell

def get(view,*path):return view.materialize(at(view,path))

def seq_cells(view,cell):
    require(type(cell) is dict and set(cell)=={'ref'},'sequence reference')
    node=view.node(cell['ref']);require(node['kind'] in ('tuple','list'),'sequence node')
    return tuple(node['items'])

def projected_graph_fields(view,names):
    original=fields(view)
    return {name:view.materialize(original[name]) for name in names}

def saved_array(value):
    require(type(value) is np.ndarray and value.dtype.str=='<f8' and not value.flags.writeable,
            'immutable retained little-endian F64 array')
    require(bool(np.isfinite(value).all()),'saved parameter words finite')
    return {'dtype':value.dtype.str,'shape':list(value.shape),**pin(value.tobytes(order='C'))}
