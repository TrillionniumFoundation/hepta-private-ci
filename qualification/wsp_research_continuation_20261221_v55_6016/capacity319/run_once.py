"""One fixed local algebra diagnosis; no Actor, native call, optimizer, or retry."""
import gzip
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback

KEY = 'wsp601614-aspire-core-and-real319-capacity-20261221-v1'

def need(ok, why):
    if not ok:
        raise ValueError(why)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def unique(pairs):
    out = {}
    for k,v in pairs:
        need(k not in out, 'duplicate JSON key')
        out[k] = v
    return out

def decode(raw, lexemes=False):
    args = {'object_pairs_hook':unique,
            'parse_constant':lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON'))}
    if lexemes:
        args['parse_float'] = str
    return json.loads(raw, **args)

def read_pin(pin):
    p = Path(pin['path'])
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         str(p.resolve(strict=True)) == pin['path'], 'ordinary resolved input')
    need(before.st_size == pin['bytes'] and pin['bytes'] <= 1 << 20, 'bounded input')
    signature = lambda st:(st.st_dev,st.st_ino,st.st_mode,st.st_uid,st.st_gid,
                          st.st_nlink,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    fd = os.open(p, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        current = os.fstat(fd)
        need(signature(current) == signature(before), 'input descriptor before read')
        parts = []
        remaining = before.st_size
        while remaining:
            part = os.read(fd, min(65536, remaining))
            need(bool(part), 'complete input')
            remaining -= len(part)
            parts.append(part)
        need(os.read(fd,1) == b'' and signature(os.fstat(fd)) == signature(before), 'stable bounded input')
    finally:
        os.close(fd)
    raw = b''.join(parts)
    need(signature(p.lstat()) == signature(before) and digest(raw) == pin['sha256'], 'input complete SHA')
    return raw

class Sink:
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.bytes = 0
        self.poisoned = []

    def put(self, name, value, terminal=False):
        need(name in ('PREFLIGHT.json','FIXED_FOUR_CASES.json','CHECKPOINT_BINDING.json',
                      'RANK_PROOF.json','INDEPENDENT_CHECK.json','RESULT.json'), 'fixed output name')
        need(name not in self.files and name not in self.poisoned, 'create-only output')
        raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
        need(len(raw) <= 262144, 'individual output bound')
        need(self.bytes + len(raw) <= (1048576 if terminal else 786432), 'terminal reserve')
        fd = os.open(self.root/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        done = 0
        try:
            while done < len(raw):
                count = os.write(fd,raw[done:])
                need(count > 0,'output progress')
                done += count
                self.bytes += count
            os.fsync(fd)
        except BaseException:
            self.poisoned.append(name)
            raise
        finally:
            os.close(fd)
        need((self.root/name).read_bytes() == raw, 'whole output readback')
        self.files[name] = {'bytes':len(raw),'sha256':digest(raw)}

def inflate(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        data = f.read((2 << 20) + 1)
    need(len(data) <= 2 << 20, 'bounded complete model JSON')
    return data

def main():
    need(len(sys.argv) == 3, 'protocol and hash only')
    ppath = Path(sys.argv[1])
    praw = ppath.read_bytes()
    need(len(praw) <= 65536 and digest(praw) == sys.argv[2], 'frozen protocol')
    p = decode(praw)
    need(p['scientific_key'] == KEY and str(ppath.resolve()) == p['protocol_path'], 'exact identity')
    need(tuple(sys.version_info[:3]) == (3,12,16) and sys.implementation.name == 'cpython',
         'fixed CPython for exact ratio decoding')
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    resource.setrlimit(resource.RLIMIT_CPU,(30,31))
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
    resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
    signal.alarm(40)
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    os.umask(0o077)
    os.nice(15)
    original_affinity = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{original_affinity[0]})
    inputs = {k:read_pin(v) for k,v in p['inputs'].items()}
    sources = {k:read_pin(v) for k,v in p['sources'].items()}
    need(Path(sys.argv[0]).resolve() == Path(p['sources']['runner']['path']), 'frozen runner')
    root, claim = Path(p['output_root']), Path(p['claim_path'])
    need(not root.exists() and not root.is_symlink() and not claim.exists() and not claim.is_symlink(),
         'single request claim and outputs absent')
    claim_raw = (json.dumps({'key':KEY,'protocol_sha256':sys.argv[2],'state':'intent_only',
                            'pid':os.getpid(),'automatic_retry':False},sort_keys=True)+'\n').encode()
    with claim.open('xb') as f:
        f.write(claim_raw)
        f.flush()
        os.fsync(f.fileno())
    root.mkdir(mode=0o700)
    sink = Sink(root)
    counters, stages = {}, []
    passed, rank_proved, error = False, False, None
    try:
        sink.put('PREFLIGHT.json',{'key':KEY,'protocol_sha256':sys.argv[2],
            'inputs':p['inputs'],'sources':p['sources'],
            'original_affinity':original_affinity,'actual_affinity':sorted(os.sched_getaffinity(0)),
            'limits':p['limits'],'new_model_or_reference_imports':0})
        ipath = Path(p['sources']['algebra']['path'])
        spec = importlib.util.spec_from_file_location('frozen_dyadic_capacity', ipath)
        need(spec is not None and spec.loader is not None,'ordinary algebra module')
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        need(module.MODULUS == p['modulus'] and module.MAX_WORK == p['algebra_work_cap'],
             'fixed modular parameters')
        stages.append('four_case_call_intent')
        small = module.fixed_four_cases(counters)
        sink.put('FIXED_FOUR_CASES.json',small)
        stages.append('four_case_complete')
        models = {k:inflate(inputs[k]) for k in ('candidate','parent')}
        lex = {k:decode(v,True) for k,v in models.items()}
        changed = decode(models['candidate'],True)
        changed['network']['w2'][:3] = lex['parent']['network']['w2'][:3]
        changed['network']['b2'][:3] = lex['parent']['network']['b2'][:3]
        need(changed == lex['parent'], 'all non-Q original JSON lexemes unchanged')
        candidate = decode(models['candidate'])
        need(candidate['schema'] == 'joint-policy-v1' and candidate['family'] == 'renewal' and
             candidate['head_dimensions'] == [85,48,4] and candidate['public_dimensions'] == 43,
             'fixed analytic actor structure')
        network = candidate['network']
        need(set(network) == {'w1','b1','w2','b2'} and len(network['w1']) == 48 and
             all(len(row) == 85 for row in network['w1']) and len(network['b1']) == 48 and
             len(network['w2']) == 4 and all(len(row) == 48 for row in network['w2']) and
             len(network['b2']) == 4,'all four network array dimensions')
        words = [[struct.unpack('<Q',struct.pack('<d',network['w2'][j][k]))[0]
                  for j in range(4)] for k in range(48)]
        need(all((word >> 52) & 2047 != 2047 for row in words for word in row),'finite outgoing heads')
        active = [k for k,row in enumerate(words) if any(word & ((1<<63)-1) for word in row)]
        identity = decode(inputs['H_identity'])
        need(identity['H48']['sha256'] == digest(inputs['H']) and identity['shape'] == [319,48]
             and identity['candidate']['sha256'] == digest(inputs['candidate'])
             and identity['world_input']['sha256'] == p['world_sha256']
             and identity['same_tanh_return_object'] is True and identity['bias_one_appended'] is False,
             'original captured H lineage')
        sink.put('CHECKPOINT_BINDING.json',{'candidate_sha256':digest(inputs['candidate']),
            'parent_sha256':digest(inputs['parent']),'H_sha256':digest(inputs['H']),
            'world_sha256':p['world_sha256'],'non_Q_lexemes_identical':True,
            'network_parameter_count':4324,'artifact_parameter_count':candidate['parameter_count'],
            'outgoing_column_words':[[f'{x:016x}' for x in row] for row in words],
            'nonzero_outgoing_columns':active,'new_Actor_or_tanh_calls':0})
        stages.append('real_matrix_decode_intent')
        matrix = module.producer_matrix(inputs['H'],counters)
        stages.append('fixed_row_elimination_intent')
        chosen, processed, pivots = module.choose_independent_rows(matrix,counters)
        rank_proved = len(chosen) == 49
        inverse = None
        if rank_proved:
            stages.append('minor_inverse_intent')
            inverse = module.inverse_minor(matrix,chosen,counters)
        sink.put('RANK_PROOF.json',{'modulus':module.MODULUS,'rows_total':319,'columns':49,
            'processed_rows':processed,'chosen_row_indices':chosen,'pivot_columns':pivots,
            'minor_inverse_residues':inverse,
            'claim':'full_column_rank_49' if rank_proved else 'full_rank_not_proved',
            'no_rank_deficiency_claim_from_failure':True})
        if rank_proved:
            stages.append('independent_original_byte_product_intent')
            check = module.verify_original_minor(inputs['H'],chosen,inverse,counters)
            sink.put('INDEPENDENT_CHECK.json',check)
            stages.append('independent_original_byte_product_complete')
        for pin in list(p['inputs'].values()) + list(p['sources'].values()):
            read_pin(pin)
        need(time.monotonic_ns()-start <= 40_000_000_000 and
             time.process_time_ns()-cpu <= 30_000_000_000,'actual bounded science')
        passed = True
    except BaseException as exc:
        error = {'type':type(exc).__name__,'message':str(exc)[:3000],
                 'traceback':traceback.format_exc()[-12000:]}
    result = {'key':KEY,'completed':passed,'error':error,'stages':stages,'counts':counters,
        'full_rank_49_proved':bool(passed and rank_proved),
        'strict_exact_all_four_readout_absorption_impossible_for_any_nonempty_hidden_subset':
            bool(passed and rank_proved and len(active)==48),
        'contract':'stored319 H; other hidden activations fixed; all four original readouts exact; bias adjustable',
        'does_not_exclude':['approximate absorption','action-only preservation','multiple-body-row edits','new-state representation'],
        'new_calls':{'Actor':0,'tanh':0,'Belief':0,'DP':0,'gradient':0,'native':0,'candidate_creation':0},
        'runtime':{'self_cpu_ns':time.process_time_ns()-cpu,'wall_ns':time.monotonic_ns()-start,
                   'maxrss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
        'outputs_before_result':sink.files,'poisoned_outputs':sink.poisoned,
        'automatic_retry':False,'full_ASPIRE_paper_reproduction':False}
    sink.put('RESULT.json',result,terminal=True)
    signal.alarm(0)
    print(json.dumps({'completed':passed,'full_rank_49_proved':bool(passed and rank_proved),
                      'result':sink.files['RESULT.json'],'output_root':str(root)},sort_keys=True))
    return 0 if passed else 1

if __name__ == '__main__':
    raise SystemExit(main())
