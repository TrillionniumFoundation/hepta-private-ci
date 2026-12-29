"""Masked compare events from frozen public HIA texts. Never execute source files."""
from pathlib import Path
import sys,re,hashlib,json

ROOT=Path(__file__).resolve().parent
OPS=('eq','ne','lt','ge','gt','le')
LINE=re.compile(r'\s*(\w+):(\w+) = ([.\w]+)\(([^)]*)\)(.*)')
SRC=json.loads((ROOT/'sources.json').read_bytes())


def key(left,right):
    # Inputs are defs of the two operands. No target, result id, line, source,
    # filename, absolute position, suffix, or following uses can reach this function.
    op,typ,x=left
    other,rt,y=right
    if x is not None and y is None:
        return 30
    if y is None:
        if other=='length': return 0
        if op=='length': return 1
        if op=='arith': return 2
        if op=='load': return 3
        if op=='call': return 4
        if typ=='usize': return 5
        if typ=='u8': return 6
        return 7
    if op=='length':
        if y==0: return 8
        if y<256: return 9
        if y<4096: return 10
        return 11
    if op=='call': return 12 if y==0 else 13
    if op=='load':
        if y in (48,65,97): return 14
        if y in (57,70,90,102,122): return 15
        return 16
    if x is not None: return 31
    if y==0:
        if op=='arith': return 17
        return 18 if typ in ('usize','u64') else 19
    if y==1: return 20
    if y in (48,65,97): return 21
    if y in (57,70,90,102,122): return 22
    if y in (34,44,58,91,93,123,125,92,32,13,10,9): return 23
    if 32<=y<=126: return 24
    if y<32: return 25
    if y in (255,65535,4294967295,18446744073709551615): return 26
    if y>=1<<31: return 27
    if op=='arith': return 28
    return 29


def events(text):
    rows=[]
    unknown=('other','unknown',None)
    defs={}
    for no,line in enumerate(text.splitlines(),1):
        if line.startswith(('fn ','block ')):
            defs={name:('param',typ,None) for name,typ in re.findall(r'(\w+):(\w+)',line)}
            continue
        m=LINE.fullmatch(line)
        if not m:
            if ' = compare.' in line:
                raise ValueError(('unparsed comparison',no))
            continue
        var,typ,op,args,tail=m.groups()
        operands=[defs.get(v.strip(),unknown) for v in args.split(',')]
        if op.startswith('compare.') and op.split('.')[1] in OPS:
            if len(operands)!=2: raise ValueError('comparison shape')
            j=key(*operands)
            label=OPS.index(op.split('.')[1])
            rows.append([no,j,label])
        if op=='const':
            value=json.loads(tail).get('value')
            kind='const'
            if type(value)!=int: value=None
        elif op=='int.cast':
            kind,_,value=operands[0]
        else:
            value=None
            kind='length' if op=='buffer.len' else 'load' if op.startswith('buffer.load') else (
              'call' if op=='call' else 'arith' if op.startswith(('int.','bit.')) else 'other')
        defs[var]=(kind,typ,value)
    return rows


def extract(group,folder):
    result={}
    for name in SRC[group]:
        path=folder/(name.replace('/','_')+'.hepta')
        b=path.read_bytes()
        git=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
        if [git,len(b)]!=SRC['blobs'][name]:
            raise ValueError('source version mismatch '+name)
        result[name]=events(b.decode())
    return result


if __name__=='__main__':
    group=sys.argv[1]
    out=extract(group,Path(sys.argv[2]))
    (ROOT/(group+'.json')).write_text(json.dumps(out,separators=(',',':'))+'\n')
    print({k:len(v) for k,v in out.items()})
