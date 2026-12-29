"""Offline, bounded, static review of exactly the paths in selection.tsv.

The checkout is never imported. No archive is extracted to disk. Only relative
public paths, identifiers and aggregate structural counts are emitted.
"""
import argparse
import ast
import base64
from collections import Counter, defaultdict
from hashlib import sha1, sha256
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import zipfile
import zlib
from families import topic
import evidence

HEAD = '89d163d27b29ea433cd22a4e784b2340d008d18f'
INDEX = 'e4f103b150462cb0e9e3ccbb6913f707d22e7cde5e6b91d81a82546fb52eea98'
HERE = Path(__file__).resolve().parent
MIB = 1 << 20
MAX_BLOB = 24*MIB
MAX_ZIP, MAX_MEMBER, MAX_GZIP = 16*MIB, 12*MIB, 40*MIB
MAX_TOTAL_INFLATE = 320*MIB
MAX_TEXT = 2*MIB
CODE = {'.py': 'python', '.rs': 'rust', '.cpp': 'cpp', '.mjs': 'javascript',
        '.hepta': 'hia', '.hiaasm': 'hia'}
FILE_TYPES = {'.md': 'docs', '.json': 'json', '.log': 'log', '.stdout': 'log',
              '.stderr': 'log', '.txt': 'text', '.toml': 'config', '.lock': 'config',
              '.csv': 'table', '.tsv': 'table', '.patch': 'patch', '.svg': 'figure',
              '.png': 'figure', '.pdf': 'pdf', '.zip': 'zip', '.gz': 'gzip',
              '.npz': 'npz', '.npy': 'npy', '.part': 'transport', '.base64': 'base64',
              '.hcsnq': 'qvi_checkpoint', '.golden': 'fixture', '.part1': 'fixture',
              '.part2': 'fixture', '.f64le': 'f64le', '.bin': 'native_binary',
              '.so': 'compiled', '.o': 'compiled', '': 'other', **CODE}
# These are lexical hints. A negative finding and a positive finding may match the same pattern.
PATTERNS = {k: re.compile(r, re.I) for k, r in {
    'renewal': r'erl[a]?ng|renewal|更新过程|ready_state|affine_coefficients',
    'reflected': r'reflect(?:ing|ion|ed)|反射|skorokhod',
    'phase': r'\bphase|_phase|移动边界|相位|moving.upper|fixed.upper',
    'qvi': r'qvi|quasi.variational|准变分',
    'hia': r'\bHIA|_hia|hepta.asm|\.hiaasm',
    'pft': r'\bpft\b|parameter.field|参数场',
    'clock': r'clock|duration|时钟|局部时间|dt_min|dt_max',
    'policy': r'portfolio|controller|actor|服务分配|控制器',
    'scan': r'\bscan\b|_scan|并行扫描|prefix.sum',
    'training': r'train(?:ing|ed)?|gradient|sgd|adamw?|backward|训练|反向传播|梯度',
    'direct_edit': r'direct.write|direct.edit|_edit|手写|赋权|权重编辑|直接构造|program.weight',
    'fit': r'\bfit\b|_fit|lstsq|refit|ridge|rls|回归|拟合',
    'inference': r'infer(?:ence)?|predict|forward|replay|推断|推理|前向',
    'checkpoint': r'checkpoint|state_dict|权重文件|safetensors|weights_sha',
    'heldout': r'held.?out|hold.?out|留出|未见|test.set',
    'qualification': r'qualif|assert|pytest|unittest|#\[test\]|审计|验证',
    'limitation': r'not.claim|cannot|unresolved|limitations?|blocked|否决|未通过|不能|不支持|尚未',
    'effect_guard': r'fail.closed|rejection|reject|shadow|no.effect|no.action|只读|拒绝|隔离',
    'natural_modalities': r'multimodal|audio|video|image|语音|多模态|图像|视频',
    'neuron_cell': r'hepta[ _-]?(neuron|cell)|cell[ _-]task|七头',
}.items()}


def selected():
    buf = (HERE/'selection.tsv').read_bytes()
    assert sha256(buf).hexdigest() == INDEX
    entries = {}
    for line in buf.decode().splitlines():
        p, oid, size = line.split('\t')
        assert p not in entries and not PurePosixPath(p).is_absolute() and '..' not in PurePosixPath(p).parts
        assert '\\' not in p and re.fullmatch('[a-f0-9]{40}', oid) and 0 <= int(size) <= MAX_BLOB
        entries[p] = (oid, int(size))
    assert len(entries) == 2254 and len({o for o, _ in entries.values()}) == 1968
    return entries


def area(path):
    x = path.split('/')
    depth = 2
    if x[0] == 'tools' or path.startswith('experiments/multimodal_output_portfolio/') or x[0] == 'codex-rs':
        depth = 3
    elif x[0] == 'research' and len(x) > 3:
        depth = 3
        if x[2] == 'editing' and len(x) > 4:
            depth = 4
    return '/'.join(x[:depth])


def role(path):
    k = PurePosixPath(path)
    kind = FILE_TYPES[k.suffix.lower()]
    if kind in CODE.values():
        if '/source-' in path or '/source_snapshot/' in path:
            return 'embedded_source'
        if '/tests/' in path or k.stem.startswith('test_') or k.stem.endswith('_tests'):
            return 'test_source'
        return 'source'
    return kind


def code_features(text):
    tree = ast.parse(text)
    nodes = list(ast.walk(tree))
    functions = [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    flags = Counter()
    for n in nodes:
        if isinstance(n, ast.Call):
            callee = n.func
            name = callee.id if isinstance(callee, ast.Name) else callee.attr if isinstance(callee, ast.Attribute) else ''
            for group, names in [
                ('backward', {'backward'}), ('differentiate', {'grad','jacobian','jvp','vjp','jacrev'}),
                ('optimizer', {'Adam','AdamW','SGD','LBFGS','Adagrad','RMSprop'}),
                ('step', {'step'}), ('linear_solve', {'lstsq','pinv','solve','svd','qr','cholesky'}),
                ('forward', {'forward','predict','inference','infer','rollout'}),
                ('evaluation_mode', {'eval','no_grad','inference_mode'}),
                ('weight_io', {'state_dict','load_state_dict','save_file','load_file','savez','savez_compressed'}),
                ('tensor_assignment', {'copy_','index_copy_','scatter_','zero_','fill_','put_'}),
            ]:
                if name in names:
                    flags[group] += 1
    return dict(functions=len(functions), test_defs=sum(n.name.startswith('test_') for n in functions),
                asserts=sum(isinstance(n, ast.Assert) for n in nodes),
                classes=sum(isinstance(n, ast.ClassDef) for n in nodes), calls=dict(flags))


def rust_features(text):
    # Lexical only, even when the file is a build snapshot.
    return dict(functions=len(re.findall(r'(?m)^\s*(?:pub(?:\([^)]{1,25}\))?\s+)?(?:async\s+)?fn\s+\w+', text)),
                test_markers=len(re.findall(r'#\[(?:tokio::)?test(?:\([^)]{0,90}\))?\]', text)),
                assert_markers=len(re.findall(r'\bassert(?:_eq|_ne)?!', text)))


def json_features(text):
    # Fixed hashed inputs. No string contents or arbitrary field names leave the parser.
    if len(text) > MAX_TEXT or text.count(':') > 130000:
        return {'bounded': True}
    tree = json.loads(text)
    pending = [tree]
    fields = Counter()
    visited = 0
    while pending:
        node = pending.pop()
        visited += 1
        if visited > 600000:
            return {'bounded': True}
        if isinstance(node, list):
            pending.extend(node)
        elif isinstance(node, dict):
            for k, v in node.items():
                k = k.lower()
                if k in {'passed','success','accepted','all_passed','ok','admitted','ready','eligible','qualified',
                         'production_ready','training_gpu_used','trained','adopted','adopt','converged','finite'} and type(v) is bool:
                    fields[k+'_'+str(v).lower()] += 1
                if k in {'exit_code','returncode','optimizer_steps','gradient_steps','training_steps','updates','steps',
                         'parameter_count','total_parameters','parameters','epochs','test_count','seeds'} and type(v) in {float,int}:
                    fields[k+('_positive' if v > 0 else '_zero' if v == 0 else '_other')] += 1
                if k in {'accuracy','loss','mse','mae','rmse','max_error','max_abs_error','max_absolute_error',
                         'top1','macro_f1','f1','latency_ms','wall_seconds','holdout','test','validation','training'}:
                    fields[k] += 1
                pending.append(v)
    return dict(nodes=visited, signals=dict(fields))


def numpy_header(payload):
    # Only simple dtype and shape declarations. No pickle or evaluation of the Python header.
    if payload[:6] != b'\x93NUMPY' or len(payload) < 12 or payload[6] not in {1, 2, 3}:
        return 'bad_magic', 0
    pos = 10 if payload[6] == 1 else 12
    size = int.from_bytes(payload[8:pos], 'little')
    if size > 16384 or pos+size > len(payload):
        return 'oversized_header', 0
    header = payload[pos:pos+size].decode('latin-1')
    dtype = re.search(r"""['"]descr['"]\s*:\s*['"]([<>=|]?)([bifucSUV?O])([0-9]{0,8})['"]""", header)
    shape = re.search(r"""['"]shape['"]\s*:\s*\(([0-9,\s]{0,190})\)""", header)
    if not dtype or not shape:
        return 'unsupported', 0
    if dtype[2] == 'O':
        return 'object_skipped', 0
    dims = [int(d) for d in re.findall('[0-9]+', shape[1])]
    elements = math.prod(dims)
    width = int(dtype[3] or '1')*(4 if dtype[2] == 'U' else 1)
    if width*elements != len(payload)-pos-size:
        return 'extent_mismatch', 0
    return dtype[2]+dtype[3], elements


def arrays(buffers):
    counts, elements = Counter(), Counter()
    for buf in buffers:
        k, n = numpy_header(buf)
        counts[k] += 1
        elements[k] += n
    return dict(array_headers=dict(counts), declared_elements=dict(elements))


def archive(buf, kind, left):
    if kind == 'gzip':
        n = int.from_bytes(buf[-4:], 'little')
        if n > min(left[0], MAX_GZIP):
            return dict(status='limited', gzip_isize=n)
        engine = zlib.decompressobj(31)
        data = engine.decompress(buf, n+1)
        assert engine.eof and not engine.unused_data and len(data) == n
        left[0] -= n
        return dict(status='crc_checked', decompressed_bytes=n)
    # Restrict the central directory and all supported modes before opening any member.
    eocd = buf.rfind(b'PK\x05\x06', max(0, len(buf)-65557))
    if eocd < 0 or eocd+22 > len(buf):
        return dict(status='limited')
    disk, central, local, members, size, offset, length = struct.unpack_from('<4H2IH', buf, eocd+4)
    if disk or central or local != members or members > 4096 or size > MIB or eocd+22+length != len(buf):
        return dict(status='limited')
    with zipfile.ZipFile(io.BytesIO(buf)) as arc:
        items = arc.infolist()
        assert len(items) == members
        total = sum(x.file_size for x in items)
        data = dict(members=members, declared_bytes=total,
                    numpy_members=sum(x.filename.lower().endswith('.npy') for x in items))
        if total > min(left[0], MAX_ZIP) or any(
                x.file_size > MAX_MEMBER or x.flag_bits & 1 or
                x.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED} for x in items):
            return dict(data, status='limited')
        def read_members():
            for x in items:
                with arc.open(x) as f:
                    content = f.read(x.file_size+1)
                assert len(content) == x.file_size
                if x.filename.lower().endswith('.npy'):
                    yield content
        data.update(arrays(read_members()))
        left[0] -= total
        return dict(data, status='crc_checked', decompressed_bytes=total)


def binary(buf, kind):
    if kind == 'qvi_checkpoint':
        prefix = struct.pack('>8s5I6H', b'HCSNQ001', 1, 1, 7, 166, 1, 8, 4, 5, 10, 40, 8)
        prefix += struct.pack('<11d', -.5, .25, .5, 1., .2, .1, -.45, -.05, 1.5, 2., .05)
        for row in [(2,4,5,20),(1,8,1,8),(2,8,2,16),(1,24,1,24),(1,8,1,8),(2,8,10,80),(1,10,1,10)]:
            prefix += struct.pack('>HHHI', *row)
        assert len(buf) == 1526 and buf.startswith(prefix)
        values = struct.unpack('<166d', buf[len(prefix):])
    elif kind == 'native_binary' and buf.startswith(b'HCSNPD01'):
        assert len(buf) == 10664
        values = struct.unpack('<2664f', buf[8:])
    elif kind == 'f64le':
        assert len(buf) % 8 == 0 and len(buf) < MIB
        values = struct.unpack('<%dd' % (len(buf)//8), buf)
    else:
        return {}
    return dict(scalars=len(values), finite=sum(math.isfinite(x) for x in values), nonzero=sum(x != 0 for x in values))


def inspect(buf, kind, left):
    if kind in {'gzip','npz','zip'}:
        return {'archive': archive(buf, kind, left)}
    if kind == 'npy':
        return arrays([buf])
    if kind in {'qvi_checkpoint','native_binary','f64le'}:
        return binary(buf, kind)
    if kind == 'base64':
        data = base64.b64decode(b''.join(buf.split()), validate=True)
        return dict(decoded_bytes=len(data), decoded_sha256=sha256(data).hexdigest())
    if kind in {'compiled','fixture','transport','figure','pdf'} or len(buf) > MAX_TEXT:
        return {}
    try:
        text = buf.decode('utf-8-sig')
    except UnicodeDecodeError:
        return {'text_encoding': 'non_utf8'}
    result = dict(lines=len(text.splitlines()), mentions=[k for k, pat in PATTERNS.items() if pat.search(text)])
    if kind == 'python':
        assert len(buf) <= 256*1024
        result['python'] = code_features(text)
    elif kind == 'rust':
        result['rust'] = rust_features(text)
    elif kind == 'json':
        result['json'] = json_features(text)
    return result


def record_json(v):
    return (json.dumps(v, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))+'\n').encode()


def assemble(resolve, remote=None):
    catalog = selected()
    paths = defaultdict(list)
    for p, (oid, size) in catalog.items():
        paths[oid].append(p)
    left = [MAX_TOTAL_INFLATE]
    objects = {}
    areas = defaultdict(list)
    special = '4f821e45183f41d8a9a2774639934742deb824aa'
    matched = defaultdict(set)
    incoming = defaultdict(set)
    errors = []
    for oid, names in sorted(paths.items()):
        size = catalog[names[0]][1]
        assert all(catalog[n] == (oid, size) for n in names)
        kinds = {FILE_TYPES[PurePosixPath(p).suffix.lower()] for p in names}
        kind = next((k for k in ['python','rust','json','log'] if k in kinds), sorted(kinds)[0])
        base = dict(oid=oid, bytes=size, copies=len(names), kind=kind)
        if oid == special and remote:
            assert (remote['oid'], remote['size'], remote['crc_ok']) == (oid,size,True)
            base.update(sha256=remote['sha256'], archive=dict(status='crc_checked', members=remote['members'],
                                                             decompressed_bytes=remote['decoded_bytes']))
            left[0] -= remote['decoded_bytes']
        else:
            buf = None
            for p in names:
                f = resolve(p,oid)
                assert not f.is_symlink() and f.stat().st_size == size, p
                content = f.read_bytes()
                assert sha1(b'blob '+str(size).encode()+b'\0'+content).hexdigest() == oid, p
                if buf is None:
                    buf = content
                assert content == buf
            base.update(sha256=sha256(buf).hexdigest())
            if kind in {'json','python','rust','docs','log','config','text','table'}:
                for token in set(re.findall(rb'(?<![0-9A-Fa-f])(?:[0-9A-Fa-f]{64}|[0-9A-Fa-f]{40})(?![0-9A-Fa-f])',buf)):
                    incoming[token.decode().lower()].add(oid)
            if oid == special:
                with zipfile.ZipFile(io.BytesIO(buf)) as arc:
                    assert len(arc.infolist()) == 2076
                    n = sum(x.file_size for x in arc.infolist())
                    assert n == 39655110 and n <= left[0] and max(x.file_size for x in arc.infolist()) <= MAX_GZIP
                    assert arc.testzip() is None
                    left[0] -= n
                    base.update(archive=dict(status='crc_checked',members=2076,decompressed_bytes=n))
            else:
                try:
                    base.update(inspect(buf,kind,left))
                except (SyntaxError, ValueError, AssertionError, RecursionError, zlib.error, zipfile.BadZipFile) as exc:
                    errors.append([names[0], type(exc).__name__])
                    base.update(unparsed=type(exc).__name__)
        if oid == special:
            assert base['sha256'] == '68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f'
            assert base['archive'] == dict(status='crc_checked',members=2076,decompressed_bytes=39655110)
        objects[oid] = base
        matched[oid].add(oid)
        matched[base['sha256']].add(oid)
        for n in names:
            areas[area(n)].append((n, base))
    assert left[0] >= 0
    def tally(items):
        unique = {info['oid']:info for _,info in items}
        vals = list(unique.values())
        def counts(name):
            return dict(Counter(obj[name] for obj in vals))
        def flags(section, tag):
            return dict(Counter(k for d in vals for k,v in d.get(section,{}).get(tag,{}).items() if v))
        def total(section, name):
            return sum(d.get(section,{}).get(name,0) for d in vals)
        crc = [v['archive'] for v in vals if 'archive' in v]
        arr = [v['archive'] if 'archive' in v else v for v in vals]
        return dict(paths=len(items), objects=len(vals), unique_bytes=sum(d['bytes'] for d in vals),
                    path_roles=dict(Counter(role(p) for p,_ in items)), object_kinds=counts('kind'),
                    mentions=dict(Counter(k for d in vals for k in d.get('mentions',[]))),
                    python_ast_calls=flags('python','calls'), json_signals=flags('json','signals'),
                    python_functions=total('python','functions'), python_test_defs=total('python','test_defs'),
                    rust_functions=total('rust','functions'), rust_test_markers=total('rust','test_markers'),
                    parsed_json=sum('json' in d and 'signals' in d['json'] for d in vals),
                    archive_status=dict(Counter(v['status'] for v in crc)),
                    archive_members=sum(v.get('members',0) for v in crc),
                    decoded_bytes=sum(v.get('decompressed_bytes',0) for v in crc),
                    array_headers=dict(sum((Counter(v.get('array_headers',{})) for v in arr),Counter())))
    combined = tally([(p,objects[oid]) for p,(oid,_) in catalog.items()])
    groups = {k:tally(v) for k,v in areas.items()}
    paths_by_family = defaultdict(list)
    for p,(oid,_) in catalog.items():
        paths_by_family[topic(p)].append((p,objects[oid]))
    families = {k:tally(v) for k,v in paths_by_family.items()}
    links = sorted({(src, dst, len(digest)*4) for digest,srcs in incoming.items()
                    for dst in matched.get(digest,()) for src in srcs if src!=dst})
    combined.update(reference_pairs=len(links), referencing_sources=len({k for k,_,_ in links}),
                    referenced_objects=len({k for _,k,_ in links}), families=len(families))
    used = set()
    def read_verified(path):
        oid,n = catalog[path]
        assert n <= 2*MIB
        content = resolve(path,oid).read_bytes()
        assert len(content) == n and sha256(content).hexdigest() == objects[oid]['sha256']
        used.add(path)
        return content
    tests = evidence.check(read_verified)
    tests['inputs'] = sorted(used)
    combined.update(commit=HEAD, selection_sha256=INDEX, areas=len(groups), parser_errors=errors)
    assert combined['decoded_bytes'] == MAX_TOTAL_INFLATE-left[0]
    def pretty(v):
        return (json.dumps(v,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    return {'objects.jsonl':b''.join(record_json(d) for d in objects.values()),
            'areas.json':pretty(groups), 'summary.json':pretty(combined),
            'topics.json':pretty(families), 'checks.json':pretty(tests),
            'roles.tsv':''.join(f'{p}\t{role(p)}\t{topic(p)}\t{area(p)}\n' for p in catalog).encode(),
            'links.tsv':''.join(f'{a}\t{b}\t{k}\n' for a,b,k in links).encode()}


def write(out,folder):
    for name,data in out.items():
        assert len(data) < 6*MIB
        (folder/name).write_bytes(data)


def main():
    if not __debug__:
        raise RuntimeError('requires assertions')
    parser = argparse.ArgumentParser()
    parser.add_argument('checkout',type=Path)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    root = args.checkout.resolve()
    def resolve(path,oid):
        name = root/path
        assert name.resolve() == name, path
        return name
    out = assemble(resolve)
    if args.output:
        args.output.mkdir(exist_ok=True,parents=True)
        write(out,args.output)
    else:
        for key,value in out.items():
            assert value == (HERE/key).read_bytes(), key
        print('OK', HEAD, '2254 paths, 1968 Git objects')


if __name__ == '__main__':
    main()
