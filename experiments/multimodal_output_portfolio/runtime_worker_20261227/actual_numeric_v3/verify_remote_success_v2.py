"""Independent stdlib audit of saved Runtime V3 archives and F64 returns.

Reads existing artifacts only. It does not import candidate code, evaluate a
model, call the native worker, read targets, or replay the scientific request.
The independent typed-graph/native-wire audit is a separate obligation.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import stat
import struct
import time
import zipfile

ROOT = Path('/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v3')
OUT = ROOT / 'first_numeric_dispatch_v3'
WORKER = 'runs/b46e2efb741ffb08e423cfe9a48ee95d80241d11dcc88566f5872f79cc42b848'
SCI = OUT / WORKER / 'science'
OUTER = {'bytes':358569991, 'sha256':'b84ea974b98a9c338000d48a3123f84d1955b322ea038d66793afa303a3deeec'}
MANIFEST = {'bytes':27306, 'sha256':'54f5ebb7875832a95d63e73becbbb27836cc56ac7ad3e3edb6ba2c44919cc7a7'}
INNER = {'bytes':286092658, 'sha256':'fe4f7b6d74b1fe02801b0f27f04094c7a735b033686a28c3ca53f2d9115d1445'}
BLOCKS = (('stem_w',(4,4,768)),('stem_b',(4,4)),('fusion_w',(5,20)),('fusion_b',(5,)),
 ('head_w0',(16448,16)),('head_b0',(16448,)),('head_w1',(3072,16)),('head_b1',(3072,)),
 ('head_w2',(16000,16)),('head_b2',(16000,)),('head_w3',(12288,16)),('head_b3',(12288,)),
 ('body',(76,)),('adapter',(8,6)),('driver_raw',(2,5)),('actor_w',(15,3)),('actor_b',(3,)),
 ('initial_gain',(8,49)),('initial_bias',(8,49)),('initial_mix',(8,)),
 ('readout_potentials',(8,8,49)),('readout_mix',(8,)))
CHECKS = 0

def require(ok, message):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}

def pairs(items):
    out = {}
    for k, v in items:
        require(k not in out, 'Duplicate original JSON field')
        out[k] = v
    return out

def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))

def token(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

def full_file(path, ref):
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'No symlink input')
    h = hashlib.sha256()
    n = 0
    with path.open('rb') as f:
        a = os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, 'Single regular original')
        for b in iter(lambda:f.read(1 << 20), b''):
            h.update(b)
            n += len(b)
        require(token(a) == token(os.fstat(f.fileno())), 'Stable full read')
    require({'bytes':n, 'sha256':h.hexdigest()} == ref, 'Whole original identity ' + path.name)
    return token(a)

def zip_members(path, expected, wanted):
    require(len(expected) == wanted, 'Expected complete inventory count')
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        require(len(names) == len(set(names)) and set(names) == set(expected), 'Exact unambiguous ZIP inventory')
        for name, ref in expected.items():
            require(not name.startswith('/') and '..' not in Path(name).parts and not z.getinfo(name).is_dir(), 'Regular relative ZIP member')
            h = hashlib.sha256()
            n = 0
            with z.open(name) as f:
                for b in iter(lambda:f.read(1 << 20), b''):
                    n += len(b)
                    h.update(b)
            require({'bytes':n, 'sha256':h.hexdigest()} == ref, 'Full ZIP member SHA/CRC/EOF ' + name)

def original(name, expected):
    p = SCI / name
    require(expected[name]['bytes'] <= 2 << 20, 'Small original read bound')
    full_file(p, expected[name])
    raw = p.read_bytes()
    require(pin(raw) == expected[name], 'Small original second read identity')
    return raw

def save(path, raw):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    require(path.read_bytes() == raw, 'Complete newly written audit readback')

def main():
    resource.setrlimit(resource.RLIMIT_CPU, (90, 95))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    start = time.monotonic()
    outer_path = OUT / 'COMPLETE_DISPATCH_EVIDENCE.zip'
    outer_token = full_file(outer_path, OUTER)
    full_file(OUT / 'FILE_MANIFEST.json', MANIFEST)
    manifest = parse((OUT / 'FILE_MANIFEST.json').read_bytes())
    require(not manifest['inventory_errors'], 'No original inventory errors')
    outer_members = dict(manifest['files'])
    outer_members['FILE_MANIFEST.json'] = MANIFEST
    zip_members(outer_path, outer_members, 154)
    prefix = WORKER + '/science/'
    science = {k.removeprefix(prefix):v for k,v in outer_members.items() if k.startswith(prefix)}
    require(len(science) == 30, 'Thirty original science files including four final controls')
    full_file(SCI / 'ARTIFACTS.zip', INNER)
    require(science['ARTIFACTS.zip'] == INNER, 'Inner ZIP outer identity')
    inner_members = {k:v for k,v in science.items() if k not in ('ARTIFACTS.zip','ARCHIVE_RECEIPT.json','FINAL_STATUS.json','RETURN_INDEX.bin')}
    zip_members(SCI / 'ARTIFACTS.zip', inner_members, 26)
    wanted = ('NUMERICAL_RESULT.json','BODY_RETURN.original.json','RESULT.json','FINAL_STATUS.json',
        'PROCESS.json','ACTUAL_COUNTS.json','FINAL_CALL_INDEX.json','TYPED_READBACK.json',
        'GROUP_CLOSE_RETURN.json','RUNTIME_PARENT.original.json','RETENTION_TIMING.json','ARCHIVE_RECEIPT.json')
    saved = {n:original(n, science) for n in wanted}
    d = {n:parse(v) for n,v in saved.items()}
    nr = d['NUMERICAL_RESULT.json']
    body = d['BODY_RETURN.original.json']
    result = d['RESULT.json']
    require(result['passed'] is True and result['errors'] == [] and result['body'] == body, 'Original successful complete result')
    require(body['result']['numerical'] == nr and body['new_scientific_entry_executed'] is True, 'Actual body numeric identity')
    require(body['result']['model_calls'] == {'dynamic_tree':1,'static_tree':0,'whole_graph_vjp':1}, 'One actual tree and one actual whole VJP')
    require(d['FINAL_STATUS.json']['status'] == 'COMPLETE' and d['PROCESS.json']['body_returned'] is True and d['PROCESS.json']['failures'] == [], 'Final status and original body return')
    require(d['RUNTIME_PARENT.original.json']['job_id'] == '1a2b626d667-d253-3ac35', 'Exact original normal lineage')
    receipt_path = OUT / 'dispatch/RUNTIME_RECEIPT_FIELDS.json'
    full_file(receipt_path, outer_members['dispatch/RUNTIME_RECEIPT_FIELDS.json'])
    receipt = parse(receipt_path.read_bytes())
    require(receipt['status'] == 'Completed' and receipt['generation'] == 3 and receipt['exit_code'] == 0 and receipt['retryable'] is False, 'Completed generation three runtime receipt')
    require(nr['new_hard_score_calls'] == nr['private_target_reads'] == nr['new_encoder_calls'] == nr['new_fd_calls'] == 0, 'Retained numerical request scope')
    require(nr['external_ce_gradient_returned'] is False and nr['calibrated_product_tariff'] is False, 'Scope limitations retained')
    counts = d['ACTUAL_COUNTS.json']
    require(counts['actual_returned_calls'] == counts['recorded_return_calls'] == counts['durable_return_calls'] == 610, '610 complete returned calls')
    for name in ('actual_returned_without_complete_capture_ids','logging_errors','open_call_ids','pending_return_ids'):
        require(counts[name] == [], 'Empty unresolved counter ' + name)
    require(sum(v['returned'] for v in counts['calls'].values()) == 610, 'Complete named call total')
    for name,c in counts['calls'].items():
        n = c['returned']
        require(c == {'requested':n,'attempted':n,'returned':n,'failed':0,'refused_before_call':0}, 'Complete successful named count ' + name)
        require(counts['recorded_by_role'][name] == counts['retained_by_role'][name] == n, 'Named durable count ' + name)
    index = d['FINAL_CALL_INDEX.json']
    require(index['actual_returned_ids'] == index['recorded_ids'] == index['durable_ids'] and len(index['actual_returned_ids']) == 610, 'Exact returned ID convergence')
    require(body['readback'] == {'captures':1111,'calls':610,'frames':1433}, 'Original typed readback counts')
    typed = d['TYPED_READBACK.json']
    require(typed['passed'] is True and typed['error'] is None and typed['captures_read'] == 1111 and typed['actual_returns_read'] == 610, 'Producer typed readback preserved')
    close = d['GROUP_CLOSE_RETURN.json']
    require(close['status'] == 'ACKNOWLEDGED_COMPLETE' and close['storage_failed'] is False, 'Complete original group close')
    groups = close['groups']
    frame_path = SCI / 'records/RETURNS.frames'
    full_file(frame_path, science['records/RETURNS.frames'])
    at = 8
    next_frame = 1
    with frame_path.open('rb') as f:
        require(f.read(8) == b'HN4GC04\n', 'Exact original journal framing header')
        for j,g in enumerate(groups,1):
            require(g['offset'] == at and g['first_frame'] == next_frame and g['group_sequence'] == j, 'Contiguous ACK prefix')
            h = hashlib.sha256()
            left = g['bytes']
            while left:
                b = f.read(min(left, 1 << 20))
                require(bool(b), 'Complete group bytes')
                left -= len(b)
                h.update(b)
            require(h.hexdigest() == g['sha256'] and g['last_frame']-g['first_frame']+1 == g['frame_count'], 'Original group SHA and frame span')
            at += g['bytes']
            next_frame = g['last_frame'] + 1
        require(f.read(1) == b'' and at == 229215660 and next_frame == 1434 and len(groups) == 64, 'Full 64-ACK prefix EOF')
    arrays = nr['arrays']
    require(nr['array_file']['name'] == 'NUMERICAL_ARRAYS.f64le', 'Original numeric array filename')
    array_ref = {k:nr['array_file'][k] for k in ('bytes','sha256')}
    require(array_ref == science['NUMERICAL_ARRAYS.f64le'], 'Complete packed array identity')
    full_file(SCI / 'NUMERICAL_ARRAYS.f64le', array_ref)
    cursor = 0
    gradient_rows = {}
    nonfinite = 0
    seen_shapes = {}
    with (SCI / 'NUMERICAL_ARRAYS.f64le').open('rb') as f:
        for name,a in sorted(arrays.items(), key=lambda kv:kv[1]['offset']):
            shape = a['shape']
            require(a['dtype'] == '<f8' and all(type(x) is int and x >= 0 for x in shape), 'F64 shape domain')
            require(a['offset'] == cursor and a['bytes'] == 8*math.prod(shape) and a['bytes'] <= 4 << 20, 'Exact contiguous array word extent')
            raw = f.read(a['bytes'])
            require(pin(raw) == {k:a[k] for k in ('bytes','sha256')}, 'Complete original array bytes ' + name)
            vals = tuple(v for (v,) in struct.iter_unpack('<d', raw))
            vd = a['value_domain']
            if name.endswith('/log_policy'):
                pair_name = name.removesuffix('log_policy') + 'policy'
                pa = arrays[pair_name]
                pos = f.tell()
                f.seek(pa['offset'])
                praw = f.read(pa['bytes'])
                f.seek(pos)
                require(pin(praw) == {k:pa[k] for k in ('bytes','sha256')} and pa['shape'] == shape, 'Same-shape original paired policy')
                ps = tuple(v for (v,) in struct.iter_unpack('<d', praw))
                require(all(math.isfinite(p) and 0 <= p <= 1 and not math.isnan(x) and x != math.inf and ((x == -math.inf) == (p == 0)) for x,p in zip(vals,ps)), 'Exact zero/-infinity policy pairing')
                ninf = sum(x == -math.inf for x in vals)
                require(vd['domain'] == 'log_policy' and vd['negative_infinity_words'] == ninf and vd['nonfinite_words'] == ninf, 'Declared log-policy domain')
                nonfinite += ninf
            else:
                require(all(math.isfinite(x) for x in vals) and vd['domain'] == 'finite' and vd['nonfinite_words'] == 0, 'All ordinary F64 words finite')
            if name.startswith('gradient/'):
                gradient_rows[name.removeprefix('gradient/')] = {'shape':shape,'words':len(vals),'bytes':len(raw),'sha256':a['sha256'],
                    'nonzero_words':sum(x != 0 for x in vals),'min':min(vals),'max':max(vals)}
            seen_shapes[name] = shape
            cursor += len(raw)
        require(cursor == array_ref['bytes'] == 55156168 and f.read(1) == b'', 'All packed arrays exactly consumed')
    require(set(gradient_rows) == {n for n,s in BLOCKS}, 'All twenty-two independent gradient block names')
    for name,shape in BLOCKS:
        require(gradient_rows[name]['shape'] == list(shape), 'Exact original gradient block shape ' + name)
    require(sum(g['words'] for g in gradient_rows.values()) == 829263, '829263 complete gradient words')
    require(nr['direct_plus_encoded_check']['passed'] is True, 'Recorded direct-plus-encoded merge check')
    require(nr['reverse']['complete_edge_reverse_sweeps'] == 20 and nr['reverse']['initial_reverse_sweeps'] == nr['reverse']['input_bridge_reverse_sweeps'] == 1, 'Recorded unique reverse chain')
    for key in ('recursive_ndu','external_ce'):
        require(math.isfinite(nr[key]) and struct.pack('<d',nr[key]).hex() == nr[key+'_f64_le'], 'Original returned scalar bit identity ' + key)
    require(token(outer_path.stat()) == outer_token, 'Outer archive unchanged throughout audit')
    report = {'schema':'ndu.root-runtime-V3-archive-and-array-readback.v2','passed':True,
        'original_normal_job_id':'1a2b626d667-d253-3ac35','audit_normal_job_id':os.environ['HEPTA_RUNTIME_JOB_ID'],
        'outer_archive':OUTER,'outer_members':154,'inner_archive':INNER,'inner_members':26,
        'all_member_SHA_CRC_EOF':True,'numeric_file':array_ref,'arrays':len(arrays),
        'all_array_original_bytes_and_domains_checked':True,'gradient_blocks':gradient_rows,
        'gradient_words':829263,'allowed_log_policy_negative_infinity_words':nonfinite,
        'recursive_ndu':nr['recursive_ndu'],'recursive_ndu_f64_le':nr['recursive_ndu_f64_le'],
        'external_ce':nr['external_ce'],'external_ce_f64_le':nr['external_ce_f64_le'],
        'recorded_reverse':nr['reverse'],'recorded_direct_plus_encoded_check':nr['direct_plus_encoded_check'],
        'named_calls':counts['calls'],'calls':610,'producer_captures':1111,'frames':1433,'independently_checked_ACK_groups':64,
        'runtime_receipt':receipt,'original_process':d['PROCESS.json'],
        'new_model_native_encoder_codec_target_fd_calls':0,'candidate_imports':0,
        'independent_typed_graph_and_native_derivative_audit_complete':False,
        'gradient_mathematical_correctness_claimed_by_this_readback':False,
        'scope':'Complete saved artifact identity/domain/coverage, not a fresh numerical qualification or hard-quality result',
        'checks':CHECKS,'wall_seconds':time.monotonic()-start}
    raw = (json.dumps(report,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    report_path = ROOT/'ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json'
    save(report_path, raw)
    compact_path = ROOT/'ROOT_SUCCESS_V3_COMPACT.zip'
    compact_members = {'ROOT_SUCCESS_V3_ARCHIVE_AND_ARRAY_READBACK.json':raw, **{'originals/'+k:v for k,v in saved.items()}}
    compact_members['COMPACT_MANIFEST.json'] = (json.dumps({k:pin(v) for k,v in compact_members.items()},sort_keys=True,separators=(',',':'))+'\n').encode()
    with zipfile.ZipFile(compact_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,b in compact_members.items():
            z.writestr(name,b)
    compact_ref = pin(compact_path.read_bytes())
    zip_members(compact_path,{k:pin(v) for k,v in compact_members.items()},len(compact_members))
    print(json.dumps({'passed':True,'checks':CHECKS,'report':pin(raw),'compact':compact_ref,
        'outer_members':154,'inner_members':26,'arrays':len(arrays),'gradient_words':829263,
        'recursive_ndu':nr['recursive_ndu'],'external_ce':nr['external_ce'],
        'original_job':'1a2b626d667-d253-3ac35','new_scientific_calls':0},sort_keys=True),flush=True)

if __name__ == '__main__':
    main()
