"""Bounded inert input grammar for a single unsigned HIA comparison site."""
from dataclasses import dataclass
import json
import re

WIDTH = {'u8':8,'u16':16,'u32':32,'u64':64,'usize':64}
TYPES = ('u32','u64','usize')
NAME = r'[A-Za-z_][A-Za-z_0-9]{0,127}'


class Invalid(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise Invalid(code)


def exactly_int(x, lo, hi):
    return type(x) is int and lo<=x<=hi


def decode(raw):
    def reject(_):
        raise Invalid('non_integer_number')
    def pairs(rows):
        result = {}
        for k,v in rows:
            require(k not in result,'duplicate_key')
            result[k] = v
        return result
    try:
        return json.loads(raw,object_pairs_hook=pairs,parse_constant=reject,parse_float=reject)
    except Invalid:
        raise
    except (ValueError,TypeError,RecursionError):
        raise Invalid('invalid_json') from None


@dataclass(frozen=True)
class Site:
    context: int
    typ: str
    left: tuple
    right: tuple
    same: bool

    def contains(self,x,y):
        return (exactly_int(x,*self.left) and exactly_int(y,*self.right)
                and (not self.same or x==y))

    def tests(self):
        a,b = self.left
        c,d = self.right
        out = []
        if max(a,c)<=min(b,d):
            out.append((max(a,c),max(a,c)))
        if not self.same and a<d:
            out.append((a,max(c,a+1)))
        if not self.same and b>c:
            out.append((max(a,c+1),c))
        require(out and all(self.contains(x,y) for x,y in out),'empty_domain')
        return tuple(out)


def event(obj):
    require(type(obj) is dict and {'type','context'}<=obj.keys()<=
            {'type','context','left','right','same'},'event_fields')
    j,t,same = obj['context'],obj['type'],obj.get('same',False)
    require(exactly_int(j,0,31) and t in TYPES and type(same) is bool,'event_signature')
    cap = (1<<WIDTH[t])-1
    def get(k):
        v = obj.get(k,[0,cap])
        require(type(v) is list and len(v)==2 and all(exactly_int(n,0,cap) for n in v)
                and v[0]<=v[1],'invalid_interval')
        return tuple(v)
    a,b = get('left'),get('right')
    require(not same or a==b,'alias_ranges')
    return Site(j,t,a,b,same)


def address(typ,x,y):
    # V3 key() restricted to block parameters, unsigned literals and casts.
    if y is None:
        if x is not None:
            return 30
        return 5 if typ=='usize' else 7
    if x is not None:
        return 31
    if y==0:
        return 18 if typ in ('usize','u64') else 19
    if y==1:
        return 20
    if y in (48,65,97):
        return 21
    if y in (57,70,90,102,122):
        return 22
    if y in (34,44,58,91,93,123,125,92,32,13,10,9):
        return 23
    if 32<=y<=126:
        return 24
    if y<32:
        return 25
    if y in (255,65535,4294967295,18446744073709551615):
        return 26
    return 27 if y>=1<<31 else 29


def parse(text):
    require(type(text) is str and 0<len(text)<=8192 and text.isascii() and
            all(c.isprintable() or c in '\t\n\r' for c in text),'snippet_text')
    lines = [row.strip() for row in text.splitlines() if row.strip()]
    require(2<=len(lines)<=34 and all(len(line)<=1024 for line in lines),'snippet_size')
    header = re.fullmatch(rf'block ({NAME})\(([^()]*)\)',lines[0])
    require(header and not header[1].startswith('__hia_'),'block_header')
    defs = {}
    def bind(v,t,bounds,value):
        require(v not in defs and not v.startswith('__hia_') and t in WIDTH,'invalid_definition')
        defs[v] = (t,bounds,value)
    for part in header[2].split(',') if header[2].strip() else ():
        match = re.fullmatch(rf'({NAME}):(\w+)',part.strip())
        require(match and match[2] in WIDTH,'block_parameter')
        bind(match[1],match[2],(0,(1<<WIDTH[match[2]])-1),None)
    for line in lines[1:-1]:
        m = re.fullmatch(rf'({NAME}):(\w+) = (const|int\.cast)\(([^()]*)\) (.+)',line)
        require(m and m[2] in WIDTH,'unsupported_instruction')
        var,t,op,arg,attrs = m.groups()
        meta = decode(attrs)
        cap = (1<<WIDTH[t])-1
        if op=='const':
            require(not arg and type(meta) is dict and set(meta)=={'value'} and
                    exactly_int(meta['value'],0,cap),'constant')
            x = meta['value']
            bind(var,t,(x,x),x)
            continue
        require(arg in defs and meta in ({'mode':'checked'},{'mode':'wrap'}),'cast')
        _,(lo,hi),original = defs[arg]
        if meta['mode']=='checked':
            require(lo<=cap,'always_traps')
            hi = min(hi,cap)
        elif hi>cap:
            if lo==hi:
                lo = hi = hi%(cap+1)
            else:
                lo,hi = 0,cap
        # The inherited context key retains the pre-cast literal. The type
        # domain for witnesses always uses the actual post-cast bounds.
        bind(var,t,(lo,hi),original)
    compare = re.fullmatch(rf'({NAME}):bool = compare\.\?\(({NAME}),\s*({NAME})\)',lines[-1])
    require(compare and compare[1] not in defs and not compare[1].startswith('__hia_'),'single_mask')
    a,b = compare[2],compare[3]
    require(a in defs and b in defs,'unbound_operand')
    t,x,left = defs[a]
    u,y,right = defs[b]
    require(t==u and t in TYPES,'operand_types')
    return Site(address(t,left,right),t,x,y,a==b)
