"""One bounded, after-only verification of already saved norm arithmetic.

No NumPy, model, solver, matrix product, Y construction, or SVD is performed.
The producer's saved R and Z relations are source-reviewed, not regenerated.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
from fractions import Fraction as F

HERE = Path('/workspace/scratch/601614ff46a5/neuron_semantic_main_delta_v73/rank4_norm_independent_review_v75')
ACTUAL = Path('/workspace/scratch/601614ff46a5/root_wsp_v72/rank4_norm_bound_v75/actual')
HEAD_MANIFEST = Path('/workspace/scratch/601614ff46a5/root_wsp_v72/rank4_workspace_v75/inputs/head_manifest.json')
HEAD_ROOT = Path('/workspace/scratch/601614ff46a5/root_wsp_v72/original_head_archive_v75/head_original_words')
CPU_START, WALL_START = time.process_time(), time.monotonic()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def checkpoint():
    need(time.process_time() - CPU_START <= 4.0, 'after-only cooperative CPU cap')
    need(time.monotonic() - WALL_START <= 8.0, 'after-only cooperative wall cap')


def read_pin(path, pin, cap=4 << 20):
    need(0 <= pin['bytes'] <= cap, 'bounded frozen input')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size == pin['bytes'], 'regular input extent')
        chunks, total = [], 0
        while total < a.st_size:
            block = os.read(fd, min(65536, a.st_size-total))
            need(block, 'complete input read')
            chunks.append(block); total += len(block)
        need(not os.read(fd, 1), 'input did not grow')
        z = os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) ==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns,z.st_ctime_ns), 'stable frozen input')
        raw = b''.join(chunks)
        need(hashlib.sha256(raw).hexdigest() == pin['sha256'], 'whole original SHA')
        return raw
    finally:
        os.close(fd)


def obj(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'unique JSON key')
            out[key] = value
        return out
    def bad(token):
        raise ValueError('nonfinite JSON token')
    return json.loads(raw, object_pairs_hook=pairs, parse_float=str, parse_constant=bad)


def frac(value):
    return F(int(value['numerator']), int(value['denominator']))


def packed(value):
    return {'numerator':str(value.numerator), 'denominator':str(value.denominator),
            'display':float(value)}


def rows(raw, shape, exponent):
    value = obj(raw)
    need(value['shape'] == shape and value['scale'] == '2^-%d' % exponent,
         'fixed saved exact-vector shape and scale')
    matrix = value['integer_rows']
    need(type(matrix) is list and len(matrix) == shape[0], 'fixed exact-vector rows')
    out = []
    for row in matrix:
        need(type(row) is list and len(row) == shape[1], 'fixed exact-vector columns')
        for word in row:
            need(type(word) is str and 1 <= len(word) <= 1100, 'bounded integer text')
            number = int(word)
            need(str(number) == word, 'canonical decimal integer')
            out.append(number)
    return out


def i149(word):
    exponent, fraction = (word >> 23) & 255, word & ((1 << 23)-1)
    need(exponent != 255, 'finite saved F32')
    value = fraction if exponent == 0 else ((1 << 23) + fraction) << (exponent-1)
    return -value if word >> 31 else value


def i1074(word):
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52)-1)
    need(exponent != 2047, 'finite saved F64')
    value = fraction if exponent == 0 else ((1 << 52) + fraction) << (exponent-1)
    return -value if word >> 63 else value


def ceil_sqrt(value):
    root = math.isqrt(value)
    return root if root*root == value else root+1


def write_new(path, value):
    raw = (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=True)+'\n').encode()
    need(len(raw) < 4 << 20, 'bounded new after-only output')
    fd = os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        off = 0
        while off < len(raw):
            n = os.write(fd, raw[off:off+65536]); need(n > 0, 'positive output write'); off += n
        os.fsync(fd)
    finally:
        os.close(fd)
    pin = {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    need(read_pin(path,pin) == raw, 'new output complete readback')
    return pin


def interrupted(signum, frame):
    raise TimeoutError('bounded after-only process signal %d' % signum)


def main(expected_freeze):
    for name, pair in [('CPU',(5,6)),('AS',(256<<20,256<<20)),('FSIZE',(4<<20,4<<20)),
                       ('NOFILE',(64,64)),('CORE',(0,0))]:
        resource.setrlimit(getattr(resource,'RLIMIT_'+name),pair)
    cpu = min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
    if os.getpriority(os.PRIO_PROCESS,0) < 15:
        os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    signal.signal(signal.SIGALRM,interrupted); signal.signal(signal.SIGXCPU,interrupted)
    signal.alarm(10)
    freeze_path = HERE/'SAVED_NORM_VERIFICATION_FREEZE.json'
    fs = os.stat(freeze_path,follow_symlinks=False)
    frozen_raw = read_pin(freeze_path,{'bytes':fs.st_size,'sha256':expected_freeze},1<<20)
    frozen = obj(frozen_raw)
    read_pin(Path(__file__),frozen['source'])
    raw = {name:read_pin(pin['path'],pin) for name,pin in frozen['inputs'].items()}
    checkpoint()
    checks, products = 0, 0
    index = obj(raw['actual/OUTPUT_INDEX.json'])
    need(index['index_includes_itself'] is False and len(index['records']) == 13,
         'original 13-record index')
    need(index['raw_bytes_before_index'] == 2085888, 'original total raw bytes')
    need(len({p['name'] for p in index['records']}) == 13, 'unique indexed names')
    total = 0
    for pin in index['records']:
        b = raw['actual/'+pin['name']]
        need(len(b) == pin['bytes'] and hashlib.sha256(b).hexdigest() == pin['sha256'],
             'independent index object identity')
        total += len(b); checks += 1
    need(total == 2085888, 'all indexed bytes retained'); checks += 1
    result, terminal, ops = [obj(raw['actual/'+n]) for n in ('RESULT.json','TERMINAL.json','OPERATIONS.json')]
    need(result['status'] == terminal['status'] == 'COMPLETED_NORM_DIAGNOSTIC'
         and terminal['error'] is None and not terminal['network_or_process_denials'],
         'actual completed diagnostic')
    expected_ops = {'exact_integer_product_terms':3713217,'numpy_matmul_calls':3,
                    'numpy_matmul_scalar_product_terms':2044416,'svd_calls':0}
    need(ops['attempts'] == ops['returned'] == ops['caps'] == expected_ops
         and result['operation_attempts'] == result['operation_returns'] == expected_ops,
         'fixed original operation ledger'); checks += 2
    journal = [obj(line) for line in raw['actual/OPERATIONS.jsonl'].splitlines()]
    need(len(journal) == 30 and [e['sequence'] for e in journal] == list(range(30)),
         'all 30 ordered original operation events'); checks += 1
    yi = rows(raw['actual/DUAL_WITNESS_EXACT.json'],[4,504],55)
    ri = rows(raw['actual/ANCHOR_RELATIVE_TARGET_EXACT.json'],[4,504],447)
    zi = rows(raw['actual/DUAL_K_TRANSPOSE_EXACT.json'],[4,768],204)
    ei = rows(raw['actual/CANDIDATE_IDEAL_EFFECTIVE_MINUS_PARENT_EXACT.json'],[4,768],298)
    yraw = raw['actual/DUAL_WITNESS_F64.f64le']
    need(len(yraw) == 2016*8,'saved F64 witness extent')
    for q,(word,) in zip(yi,struct.iter_unpack('<Q',yraw)):
        need(q << (1074-55) == i1074(word),'saved F64 and exact witness identical'); checks += 1
    n = sum(y*r for y,r in zip(yi,ri)); products += 2016
    ysq = sum(y*y for y in yi); products += 2016
    zsq = sum(z*z for z in zi); products += 3072
    need(ysq > 0 and zsq > 0,'nonzero fixed witness and image')
    dual_squared = F(n*n,zsq << 596); products += 1
    need(dual_squared == frac(result['exact_dual_lower_bound_squared']), 'exact saved dual ratio'); checks += 1
    ceil_y,ceil_z = ceil_sqrt(ysq),ceil_sqrt(zsq)
    approximate = max(F(0),F(abs(n),1 << (55+447))-F(ceil_y,1000*(1 << 55))) / F(ceil_z,1 << 204)
    need(approximate == frac(result['approximate_contract_lower_bound']), 'epsilon 1/1000 conservative rational bound'); checks += 1
    ideal = F(sum(x*x for x in ei),1 << 596); products += 3072
    need(ideal == frac(result['candidate_ideal_parent_difference_squared']), 'saved ideal-vector square sum'); checks += 1
    checkpoint()
    manifest = obj(raw['head_manifest'])
    need(manifest['parent_anchor_is_actual_F32_norm_reference'] is True
         and manifest['effective_BA_real_arithmetic_identity_substituted_for_words'] is False,
         'actual stored parent anchor')
    tensors = {t['name']:t for t in manifest['tensors']}
    parent_norms, parent_words, parent_rows = {},0,None
    expected_shapes = {'parent_scorer_1':[768,768],'parent_scorer_3':[1,768],'parent_act_head_2':[2,256]}
    for name,shape in expected_shapes.items():
        tensor = tensors[name]
        need(tensor['basis'] == 'ACTUAL_STORED_PARENT_EFFECTIVE_NORM_ANCHOR'
             and tensor['dtype'] == 'float32' and tensor['shape'] == shape
             and tensor['layout'] == 'C_CONTIGUOUS_LITTLE_ENDIAN_RAW_WORDS', 'same parent tensor layout')
        blocks,offset = [],0
        for part in tensor['parts']:
            b = raw['parent/'+part['name']]
            need(part['offset'] == offset and len(b) == part['bytes']
                 and hashlib.sha256(b).hexdigest() == part['sha256'], 'ordered original parent part')
            blocks.append(b); offset += len(b); checks += 1
        whole = b''.join(blocks)
        need(offset == tensor['bytes'] == math.prod(shape)*4
             and hashlib.sha256(whole).hexdigest() == tensor['sha256'], 'full actual parent tensor SHA'); checks += 1
        ss = 0
        for count,(word,) in enumerate(struct.iter_unpack('<I',whole),1):
            q = i149(word); ss += q*q
            if count % 8192 == 0: checkpoint()
        parent_words += count; products += count
        parent_norms[name] = F(ss,1 << 298)
        need(parent_norms[name] == frac(result['parent_norm_squared'][name]), 'independent actual parent norm'); checks += 1
        if name == 'parent_scorer_1': parent_rows = whole[:3072*4]
    need(parent_words == 591104 and len(parent_rows) == 3072*4, 'fixed parent word count and four-row offset'); checks += 1
    layer = parent_norms['parent_scorer_1']/40000
    global_budget = sum(parent_norms.values(),F(0))/160000
    need(layer == frac(result['layer_budget_squared']) and global_budget == frac(result['global_budget_squared']),
         'unchanged actual parent layer and global budgets'); checks += 1
    effective = raw['actual/NUMPY_EFFECTIVE_SCORER1_F32.f32le']
    need(len(effective) == len(parent_rows), 'same saved CPU effective row extent')
    cpu_delta_int = 0
    for (w,),(p,) in zip(struct.iter_unpack('<I',effective),struct.iter_unpack('<I',parent_rows)):
        d = i149(w)-i149(p); cpu_delta_int += d*d
    products += 3072
    cpu_delta = F(cpu_delta_int,1 << 298)
    need(cpu_delta == frac(result['numpy_CPU_effective_delta_squared']), 'saved CPU effective minus actual parent'); checks += 1
    max_error = frac(result['candidate_conditional_F32_rounding_max_coordinate'])
    error_squared = frac(result['candidate_conditional_F32_rounding_frobenius_squared_upper'])
    need(max_error >= 0 and error_squared == 3072*max_error*max_error,
         'saved coordinate to Frobenius error bound'); checks += 1
    need(dual_squared > layer and dual_squared > global_budget and result['exact_contract_ideal_weight_budget_infeasible'] is True,
         'strict real-weight budget infeasibility')
    need(approximate > 0 and approximate*approximate > layer and approximate*approximate > global_budget
         and result['approximate_contract_ideal_weight_budget_infeasible'] is True,
         'epsilon approximate real-weight budget infeasibility')
    need(ideal > 1 and error_squared < F(1,1000000) and layer < F(1,100) and global_budget < F(1,100)
         and result['candidate_coarse_rounding_robust_layer_rejection'] is True
         and result['candidate_coarse_rounding_robust_global_rejection'] is True,
         'fixed candidate ordinary F32 coarse triangle bound')
    need(cpu_delta > layer and cpu_delta > global_budget
         and result['numpy_CPU_layer_budget_rejected'] is True
         and result['numpy_CPU_global_budget_rejected_by_selected_layer_alone'] is True,
         'saved CPU candidate budget rejection'); checks += 4
    need(result['universal_machine_weight_infeasibility_claimed'] is False
         and result['Pocket4_ROCm_execution_equivalence_claimed'] is False,
         'machine implementation scope preserved'); checks += 1
    need(products == 604353,'closed listed after-only vector product count')
    # After-only consequence: the actual layer radius is strictly below 1/10.
    # Upper ceil norms make the subtraction larger and the denominator larger.
    residual = max(F(0),F(abs(n),1 << (55+447))-F(ceil_z,10*(1 << 204))) / F(ceil_y,1 << 55)
    need(layer < F(1,100),'fixed radius 1/10 dominates actual layer budget')
    checkpoint()
    report = {'schema':'rank4-saved-norm-after-only-independent-verification-v75','status':'PASS',
      'freeze_sha256':expected_freeze,'checks':checks,'saved_witness_exponent':55,
      'saved_dot_integer':str(n),'saved_Y_squared_integer':str(ysq),'saved_Z_squared_integer':str(zsq),
      'ceil_Y_integer_norm':str(ceil_y),'ceil_Z_integer_norm':str(ceil_z),
      'exact_dual_lower_bound_squared':packed(dual_squared),'epsilon_1_over_1000_lower_bound':packed(approximate),
      'candidate_ideal_difference_squared':packed(ideal),'parent_norm_squared':{k:packed(v) for k,v in parent_norms.items()},
      'layer_budget_squared':packed(layer),'global_budget_squared':packed(global_budget),
      'saved_CPU_effective_delta_squared':packed(cpu_delta),'conditional_F32_error_squared':packed(error_squared),
      'after_only_response_residual_lower_bound_at_radius_1_over_10':packed(residual),
      'after_only_residual_scope':'Fixed original 504-column K and saved Y/R/Z; for every real E with ||E||F <= 1/10, ||R-EK||F is at least this bound. Original source identities establish Z=YK^T; no new matrix product was performed.',
      'listed_independent_vector_product_terms':products,'product_count_scope':'Listed saved-vector dot products/squares and actual parent/CPU delta squares only; scalar Fraction arithmetic, ceil checks, comparisons and all I/O are timed but not counted as listed vector products.',
      'original_operation_count_not_changed':3713217,'original_index_records_verified':13,
      'original_indexed_bytes_verified':2085888,'original_operation_events_verified':30,
      'original_parent_words_independently_squared':parent_words,'new_Y_constructions':0,'new_SVD':0,
      'new_matrix_products':0,'new_models_or_solvers':0,'new_training_or_parameter_writes':0,
      'R_Z_and_candidate_BA_regenerated':False,'conditional_max_coordinate_source_formula_recomputed':False,
      'max_coordinate_bound_basis':'Fixed producer bytes and prior independent source review; only its squared Frobenius scaling and coarse rejection are independently checked here.',
      'current_root_report':frozen['inputs']['root_report'],
      'self_CPU_seconds_before_report_write':time.process_time()-CPU_START,
      'self_wall_seconds_before_report_write':time.monotonic()-WALL_START,
      'resource_limits':{'CPU':[5,6],'AS':256<<20,'alarm':10,'cooperative_CPU':4,'cooperative_wall':8},
      'scope':'After-only arithmetic and byte verification, not a rerun of the scientific construction or a new prospective experiment.'}
    pin = write_new(HERE/'AFTER_ONLY_VERIFICATION.json',report)
    signal.alarm(0)
    print(json.dumps({'status':'PASS','output':pin,'checks':checks,'listed_vector_products':products,
                      'after_only_residual_bound_display':float(residual),'self_CPU_seconds':time.process_time()-CPU_START,
                      'self_wall_seconds':time.monotonic()-WALL_START},sort_keys=True))


if __name__ == '__main__':
    try:
        need(len(sys.argv) == 2 and len(sys.argv[1]) == 64,'one frozen verification identity')
        main(sys.argv[1])
    except BaseException as error:
        try:
            write_new(HERE/'AFTER_ONLY_VERIFICATION_FAILURE.json',{'status':'FAILED','type':type(error).__name__,
                'message':str(error)[:240],'self_CPU_seconds':time.process_time()-CPU_START,
                'self_wall_seconds':time.monotonic()-WALL_START,'no_retry_performed':True})
        finally:
            raise
