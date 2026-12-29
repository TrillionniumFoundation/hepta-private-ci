"""Recalculate the scoped Git inventory. No source file is imported or run."""
from __future__ import annotations
import argparse
import ast
from collections import Counter,defaultdict
import csv
import gzip
from hashlib import sha1,sha256
import io
import json
import lzma
from pathlib import Path
import re
import tarfile
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
MAX_EXPANDED = 128*1024**2
MAX_MEMBER = 64*1024**2
MAX_MEMBERS = 65536
FIELDS = 'blob commit bytes sha256 path_sha256 family format bundle part origin'.split()


def check(ok,why):
    if not ok:
        raise ValueError(why)


def unique(rows):
    out = {}
    for k,v in rows:
        check(k not in out,'duplicate JSON key')
        out[k] = v
    return out


def invalid(_):
    raise ValueError('nonfinite JSON token')


def load(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)


def write(path,obj):
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n',
                    encoding='utf-8')


def valid_id(s,width=40):
    return isinstance(s,str) and re.fullmatch('[a-f0-9]{%d}'%width,s) is not None


def family(path):
    _,project,part,*_ = path.split('/')
    if project=='hcsn_ci_readbacks':
        if part.startswith('qvi-multianchor'):return 'qvi_multi'
        if part.startswith('wsp-qvi-local'):return 'qvi_single'
        return 'integration'
    if path.startswith('tools/hcsn/'):
        if part.startswith('digital_joint'):return 'digital_joint'
        if part.startswith('fixed_upper_cost'):return 'fixed_upper'
        if part.startswith('fixed_upper'):return 'fixed_upper_pilot'
        if part.startswith(('boundary_channels','native_value_channels')):return 'boundaries'
        if part.startswith(('learned_native','identified_content')):return 'content_kernel'
        raise ValueError('unknown tool family')
    for prefix,label in (
        ('hcsn_hx_unified','first_hit'),('hcsn_continuous_flow','retained_flow'),
        ('hcsn_continuous_','population'),('hcsn_continuation','retained_continuation'),
        ('hcsn_reset_identification','retained_reset'),('hcsn_implicit_control','retained_control'),
        ('hcsn_reset_aligned','reset_aligned'),('hcsn_source_migration','n128'),
        ('hcsn_currentstate_n256','n256'),('hcsn_sustained','multimodal'),
        ('hcsn_training','joint_runner'),('hcsn_blocker','matched_edits'),
        ('hcsn_hpca','joint_runner'),('hcsn_regenerative','regenerative'),
        ('hcsn_differentiable','differentiable'),('hcsn_adjoint','differentiable'),
        ('hcsn_foundation','foundation'),('hcsn_audit','review'),
        ('ndu_hcsn_bridge','ndu_bridge'),('ndu_hcsn_vectorized','ndu_vectorized'),
        ('ndu_hcsn_torch','ndu_torch'),('wsp_current','q001'),('wsp_causal','wsp'),
        ('hcsn_dense','readback'),('hcsn_consolidated','readback'),
        ('hcsn_firstcycle','readback')):
        if project.startswith(prefix):return label
    if project=='hcsn':return 'hx_content'
    if project.endswith('ci_readback'):return 'readback'
    raise ValueError('unmapped family')


def describe(path):
    m = re.fullmatch(r'(.+)\.part(-?)([0-9]+)',path)
    if m:
        base = m.group(1)
        ext = 'zip.xz' if base.endswith('.zip.xz') else 'zip'
        check(base.endswith('.'+ext),'unknown split archive')
        return ext,sha256(base.encode()).hexdigest()[:16],int(m.group(3))+(1 if m.group(2) else 0)
    ext = 'tar.xz' if path.endswith('.tar.xz') else Path(path).suffix[1:]
    return ext,'-',0


def expected(index):
    doc = load(index.read_bytes())
    rows = []
    for oid,(p,n,c) in sorted(doc.items()):
        check(valid_id(oid) and valid_id(c) and type(n) is int and n>0,'private index fields')
        ext,group,part = describe(p)
        rows.append(dict(blob=oid,commit=c,bytes=n,path_sha256=sha256(p.encode()).hexdigest(),
                         family=family(p),format=ext,bundle=group,part=part))
    return rows


def read_manifest():
    with (HERE/'objects.tsv').open(encoding='utf-8') as f:
        reader = csv.DictReader(f,delimiter='\t')
        check(reader.fieldnames==FIELDS,'table columns')
        rows = list(reader)
    for r in rows:
        for k in ('bytes','part'):r[k] = int(r[k])
        check(valid_id(r['blob']) and valid_id(r['commit']) and valid_id(r['path_sha256'],64),'identifier')
        check(r['origin'] in ('local','device','missing'),'source')
        check(valid_id(r['sha256'],64) if r['origin']!='missing' else r['sha256']=='-','digest')
    return rows


def read_raw(root,oid,n):
    check(valid_id(oid),'object name')
    path = root/oid
    if not path.is_file():return None
    check(not path.is_symlink() and path.stat().st_size==n,'object size or alias')
    raw = path.read_bytes()
    check(len(raw)==n and sha1(f'blob {n}\0'.encode()+raw).hexdigest()==oid,'Git blob')
    return raw


def png_checks(raw):
    check(raw[:8]==b'\x89PNG\r\n\x1a\n','PNG signature')
    at = 8
    end = False
    while at<len(raw):
        n = int.from_bytes(raw[at:at+4],'big')
        item = raw[at+4:at+8+n]
        check(len(item)==4+n and zlib.crc32(item)==int.from_bytes(raw[at+8+n:at+12+n],'big'),
              'PNG checksum')
        at += n+12
        if item[:4]==b'IEND':
            end = True
            break
    check(end and at==len(raw),'PNG envelope')


def inspect_text(raw,ext,counters):
    try:
        txt = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        counters['non_utf8'] += 1
        return
    counters['utf8'] += 1
    counters['lines'] += len(txt.splitlines())
    if ext=='json':
        try:
            load(txt)
            counters['strict_json'] += 1
        except ValueError:
            counters['json_rejected'] += 1
    if ext=='py':
        try:
            tree = ast.parse(txt,filename='<object>')
            counters['python_ast'] += 1
            for node in ast.walk(tree):
                if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    counters['python_functions'] += 1
                    if node.name.startswith('test_'):counters['test_definitions'] += 1
                if isinstance(node,ast.ClassDef):counters['python_classes'] += 1
        except (SyntaxError,ValueError,RecursionError):
            counters['python_ast_rejected'] += 1
    if ext=='rs':
        counters['rust_text'] += 1
        counters['rust_fn_lines'] += len(re.findall(r'(?m)^\s*(?:pub(?:\(crate\))?\s+)?fn\s+\w+',txt))
    if ext=='svg':
        check('<svg' in txt,'SVG element')
        counters['svg_text'] += 1
    if ext=='csv':
        counters['csv_rows_including_headers'] += sum(1 for row in csv.reader(io.StringIO(txt)))


def stream_count(f,cap):
    n = 0
    while True:
        chunk = f.read(min(cap+1-n,1024**2))
        if not chunk:break
        n += len(chunk)
        check(n<=cap,'archive expansion limit')
    return n


def xz(raw):
    dec = lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=192*1024**2)
    out = dec.decompress(raw,max_length=MAX_EXPANDED+1)
    check(dec.eof and not dec.unused_data and len(out)<=MAX_EXPANDED,'XZ stream')
    return out


def archive(raw,kind):
    if kind in ('zip.xz','tar.xz'):
        raw = xz(raw)
        kind = kind.split('.')[0]
    src = io.BytesIO(raw)
    total = 0
    n = 0
    if kind in ('zip','npz'):
        with zipfile.ZipFile(src) as f:
            check(len(f.infolist())<=MAX_MEMBERS,'zip entry count')
            for member in f.infolist():
                if member.is_dir():continue
                n += 1
                check(member.file_size<=MAX_MEMBER,'zip member size')
                with f.open(member) as stream:
                    done = stream_count(stream,min(MAX_EXPANDED-total,MAX_MEMBER))
                check(done==member.file_size,'zip member bytes')
                total += done
    elif kind=='tar':
        with tarfile.open(fileobj=src,mode='r:') as f:
            for member in f:
                if not member.isfile():continue
                n += 1
                check(n<=MAX_MEMBERS and member.size<=MAX_MEMBER,'tar member limit')
                with f.extractfile(member) as stream:
                    done = stream_count(stream,min(MAX_EXPANDED-total,MAX_MEMBER))
                check(done==member.size,'tar member bytes')
                total += done
    elif kind=='gz':
        with gzip.GzipFile(fileobj=src) as f:
            n,total = 1,stream_count(f,MAX_EXPANDED)
    else:
        raise ValueError('archive type')
    return n,total


def validate_rows(rows):
    ids = [r['blob'] for r in rows]
    check(len(set(ids))==len(rows)==619 and sorted(ids)==ids,'coverage')
    check(sum(r['bytes'] for r in rows)==90964897,'expected bytes')
    groups = defaultdict(list)
    for row in rows:
        group = row['bundle']
        if group!='-':groups[group].append(row)
    for members in groups.values():
        check(sorted(r['part'] for r in members)==list(range(1,len(members)+1)),'split order')
        check(len({r['format'] for r in members})==1,'mixed archive')
    return groups


def aggregate(rows):
    validate_rows(rows)
    summary = defaultdict(Counter)
    for r in rows:
        for key in ['all',r['family']]:
            item = summary[key]
            item['objects'] += 1
            item['bytes'] += r['bytes']
            item[r['origin']] += 1
            item[r['origin']+'_bytes'] += r['bytes']
    for src in ('local','device','missing'):
        summary['all'].setdefault(src,0)
        summary['all'].setdefault(src+'_bytes',0)
    return dict(families=summary,representative_commits=len({r['commit'] for r in rows}),
                distinct_path_commitments=len({r['path_sha256'] for r in rows}),
                formats=Counter(r['format'] for r in rows))


def audit(rows,folder,device):
    groups = validate_rows(rows)
    local = set()
    counts = Counter()
    classes = Counter()
    def container(raw,kind):
        try:
            n,size = archive(raw,kind)
            counts['read_containers'] += 1
            counts['ordinary_members_or_streams'] += n
            counts['expanded_member_bytes'] += size
            classes[kind] += 1
        except (ValueError,OSError,lzma.LZMAError,tarfile.TarError,zipfile.BadZipFile,EOFError,RuntimeError):
            counts['container_rejected'] += 1
    for r in rows:
        key,n,kind = r['blob'],r['bytes'],r['format']
        raw = read_raw(folder,key,n)
        if raw is None:
            if key in device:
                remote = device[key]
                check(remote['git_blob']==key and remote['bytes']==n and valid_id(remote['sha256'],64),
                      'device record')
                r.update(origin='device',sha256=remote['sha256'])
            else:r.update(origin='missing',sha256='-')
            continue
        local.add(key)
        r.update(origin='local',sha256=sha256(raw).hexdigest())
        if r['bundle']!='-':continue
        if kind in ('npz','zip','gz','tar.xz'):
            container(raw,kind)
        elif kind=='png':
            png_checks(raw)
            counts['png'] += 1
        else:
            inspect_text(raw,kind,counts)
    for group,members in groups.items():
        if all(r['blob'] in local for r in members):
            raw = b''.join(read_raw(folder,r['blob'],r['bytes']) for r in sorted(members,key=lambda r:r['part']))
            container(raw,members[0]['format'])
            counts['assembled_sets'] += 1
        else:
            counts['unassembled_sets'] += 1
    return dict(counts=counts,containers=classes)


def device_rows(path):
    # Each successful device row is emitted only after the remote reader checks
    # the Git object and length. It provides no original archive bytes here.
    rows = {}
    for line in path.read_bytes().splitlines():
        if not line.strip():continue
        r = load(line)
        if 'error' in r:continue
        key = r['oid']
        check(valid_id(key) and valid_id(r['sha256'],64),'device fields')
        row = dict(git_blob=key,bytes=r['size'],sha256=r['sha256'])
        check(rows.setdefault(key,row)==row,'device disagreement')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',type=Path,help='private index.json, never executed')
    p.add_argument('--objects',type=Path,help='raw files named by object id')
    p.add_argument('--device',type=Path,help='optional digest-only device rows')
    p.add_argument('--write',action='store_true')
    p.add_argument('--all-raw',action='store_true',
                   help='Recompute bytes for all objects, including files previously verified on another device.')
    args = p.parse_args()
    if args.write:
        check(not args.all_raw and args.input and args.objects,'generation requires both sources')
        rows = expected(args.input)
        device = device_rows(args.device) if args.device else {}
        scan = audit(rows,args.objects,device)
        with (HERE/'objects.tsv').open('w',encoding='utf-8',newline='') as f:
            out = csv.DictWriter(f,fieldnames=FIELDS,delimiter='\t',lineterminator='\n')
            out.writeheader()
            out.writerows(rows)
        summary = aggregate(rows)
        summary.update(local_scan=scan,table_sha256=sha256((HERE/'objects.tsv').read_bytes()).hexdigest())
        write(HERE/'coverage.json',summary)
    else:
        rows = read_manifest()
        summary = load((HERE/'coverage.json').read_bytes())
        check(sha256((HERE/'objects.tsv').read_bytes()).hexdigest()==summary['table_sha256'],'index digest')
        check(all(summary[k]==v for k,v in aggregate(rows).items()),'aggregate')
        check(not args.device or args.objects,'--device requires --objects')
        if args.input:
            for r,source in zip(rows,expected(args.input),strict=True):
                check(all(r[k]==v for k,v in source.items()),'private index')
        if args.all_raw:
            check(args.objects and not args.device,'full raw mode requires only --objects')
            current = [r.copy() for r in rows]
            full = audit(current,args.objects,{})
            for before,after in zip(rows,current):
                check(after['origin']=='local','source missing')
                check(before['sha256'] in ('-',after['sha256']),'archive differs')
            print('Full original byte checks completed, supplemental scan',full)
        elif args.objects:
            if args.device:
                device = device_rows(args.device)
            else:
                device = {r['blob']:dict(bytes=r['bytes'],git_blob=r['blob'],sha256=r['sha256'])
                          for r in rows if r['origin']=='device'}
            check_rows = [r.copy() for r in rows]
            scan = audit(check_rows,args.objects,device)
            check(check_rows==rows and scan==summary['local_scan'],'local scan')
            print('Recomputed local raw scan. Device-only digests are attestations.')
    print(summary['families']['all'])
    print(summary['local_scan'])


if __name__=='__main__':
    main()
