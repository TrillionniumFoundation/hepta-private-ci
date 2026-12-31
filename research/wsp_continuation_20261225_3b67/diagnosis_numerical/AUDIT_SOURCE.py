"""Rebuilt stdlib saved-data auditor; not a byte restoration of offline v1."""
from pathlib import Path, PurePosixPath
from collections import Counter
from fractions import Fraction
import ast
import hashlib
import io
import json
import math
import os
import resource
import signal
import stat
import struct
import sys
import time
import traceback
import zipfile


def need(ok, label):
    if not ok:
        raise AssertionError(label)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def gitblob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def pairs(values):
    result = {}
    for key, value in values:
        need(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def obj(raw):
    def reject(value):
        raise ValueError('nonfinite JSON: '+value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def read(path):
    path = Path(path)
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and not path.is_symlink(), 'regular input')
    raw = path.read_bytes()
    b = path.lstat()
    need(all(getattr(a, k) == getattr(b, k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')), 'unchanged while reading')
    return raw


def write(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+'\n').encode()
    with Path(path).open('xb') as stream:
        stream.write(raw)


def append(path, value):
    with Path(path).open('ab') as stream:
        stream.write((json.dumps(value, sort_keys=True, allow_nan=False)+'\n').encode())


def equal(a, b, label):
    if isinstance(a, dict) and isinstance(b, dict):
        need(set(a) == set(b), label+' keys')
        for k in a:
            equal(a[k], b[k], label+'/'+k)
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        need(len(a) == len(b), label+' length')
        for i, (x, y) in enumerate(zip(a, b)):
            equal(x, y, label+'/'+str(i))
    elif type(a) is float or type(b) is float:
        need(type(a) in (int,float) and type(b) in (int,float) and math.isfinite(a) and math.isfinite(b), label+' finite')
        need(struct.pack('<d',a) == struct.pack('<d',b), label+' exact F64 bits')
    else:
        need(type(a) is type(b) and a == b, label+' exact value')


def safezip(z, count, expanded):
    names = z.namelist()
    need(len(names) == len(set(names)) <= count, 'ZIP unique bounded members')
    need(sum(x.file_size for x in z.infolist()) <= expanded, 'ZIP expanded bound')
    for info in z.infolist():
        p = PurePosixPath(info.filename)
        need(not p.is_absolute() and '..' not in p.parts and '\\' not in info.filename and
             not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16), 'ZIP safe path')
    return names


class Archive:
    def __init__(self, raw, manifest_pin):
        self.z = zipfile.ZipFile(io.BytesIO(raw))
        names = safezip(self.z,250,33000000)
        need(len(names) == 250, '250 raw archive members')
        m = self.z.read('ORIGINAL_FILE_MANIFEST.json')
        equal(pin(m),manifest_pin,'original manifest')
        m = obj(m)
        self.files = m['files']
        need(len(self.files) == m['file_count'] == 249 and
             sum(x['bytes'] for x in self.files.values()) == m['total_bytes'] == 31913390, '249 payload count/bytes')
        need(set(names) == set(self.files) | {'ORIGINAL_FILE_MANIFEST.json'}, 'exact original payload set')
        for name in self.files:
            need(name.startswith(('numerical_control_v1/','numerical_q1/')), 'original namespace')
            self.raw(name)
        need(self.z.testzip() is None, 'original archive CRC')

    def raw(self,name):
        raw = self.z.read(name)
        equal(pin(raw),self.files[name],'original raw '+name)
        return raw

    def json(self,name):
        return obj(self.raw(name))


class Array:
    def __init__(self,raw):
        need(raw[:8] == b'\x93NUMPY\x01\x00', 'NPY version1.0')
        n = struct.unpack_from('<H',raw,8)[0]
        need(0 < n <= 8192 and 10+n <= len(raw) and raw[10+n-1] == 10, 'NPY header length/terminator')
        h = ast.literal_eval(raw[10:10+n].decode('latin1'))
        need(type(h) is dict and set(h) == {'descr','shape','fortran_order'}, 'NPY header schema')
        self.dtype,self.shape,self.fortran = h['descr'],h['shape'],h['fortran_order']
        need(type(self.shape) is tuple and 1 <= len(self.shape) <= 2 and
             all(type(i) is int and 0 <= i <= 10000 for i in self.shape) and type(self.fortran) is bool, 'NPY shape/order')
        if self.dtype == '<i8':
            self.width = 8
        elif self.dtype == '|b1':
            self.width = 1
        elif type(self.dtype) is str and self.dtype.startswith('<U'):
            chars = int(self.dtype[2:])
            need(1 <= chars <= 64 and self.dtype == '<U'+str(chars), 'NPY UTF32LE width')
            self.width = chars*4
        else:
            raise ValueError('unsupported NPY dtype: object/pickle forbidden')
        self.data = raw[10+n:]
        need(len(self.data) == math.prod(self.shape)*self.width, 'NPY exact data length')

    def ints(self,n):
        need(self.dtype == '<i8' and self.shape == (n,) and not self.fortran, 'int64 prediction/label vector')
        out = [x[0] for x in struct.iter_unpack('<q',self.data)]
        need(all(0 <= i < 10 for i in out), 'ten-class integer domain')
        return out

    def strings(self,n):
        need(self.dtype.startswith('<U') and self.shape == (n,) and not self.fortran, 'identifier Unicode vector')
        out = []
        for i in range(n):
            s = self.data[i*self.width:(i+1)*self.width].decode('utf-32le').rstrip('\0')
            need(s and '\0' not in s,'UTF32LE padding')
            out.append(s)
        return out

    def column(self,column,columns):
        need(self.dtype == '|b1' and self.shape == (10000,columns) and self.fortran, 'official Fortran correctness')
        need(0 <= column < columns and set(self.data) <= {0,1}, 'boolean matrix domain')
        return self.data[column*10000:(column+1)*10000]


def npz(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = safezip(z,100,4000000)
        need(all(n.endswith('.npy') and '/' not in n for n in names), 'NPZ basename keys')
        return {n[:-4]:Array(z.read(n)) for n in names}


def mean10(v):
    # Fixed numpy1.26.4 DOUBLE_pairwise_sum for n=10 followed by division.
    need(len(v) == 10 and all(math.isfinite(x) for x in v), 'ten finite F64 values')
    x = ((v[0]+v[1])+(v[2]+v[3]))+((v[4]+v[5])+(v[6]+v[7]))
    x += v[8]
    x += v[9]
    return x/10


def leftsum(values):
    # Original science Python3.11 sum; local Python may be newer.
    out = 0.0
    for x in values:
        out += x
    return out


def metric(pred,labels):
    need(len(pred) == len(labels), 'metric count')
    matrix = [[0]*10 for _ in range(10)]
    for a,b in zip(pred,labels):
        matrix[b][a] += 1
    totals = [sum(row) for row in matrix]
    need(all(totals), 'all classes represented')
    recall = [matrix[i][i]/totals[i] for i in range(10)]
    return dict(recall=recall,balanced_accuracy=mean10(recall),correct=sum(matrix[i][i] for i in range(10)),
                total=len(labels),confusion_matrix=matrix)


def exact_ba(record):
    c = record['confusion_matrix']
    return sum((Fraction(c[i][i],sum(c[i])) for i in range(10)),Fraction())/10


def fraction(x):
    return dict(numerator=x.numerator,denominator=x.denominator)


def rank_gate(src,rec):
    gain = round(mean10([b-a for a,b in zip(src,rec)]),14)
    loss = round(max(a-b for a,b in zip(src,rec)),14)
    return gain > 0 and round(gain*100,10) >= 0 and loss <= .02


def entry_specs(name,settings):
    if name == 'adam_single_row':
        return [(f'epoch_{epoch:04d}',dict(epoch=epoch)) for epoch in settings['adam']['candidate_epochs']]
    strength = [1.0] if name.endswith('_full') else settings['strengths']
    if name.startswith('qp_'):
        return [(f'qp_{a:.2f}',dict(direction='quadratic',alpha=a)) for a in strength]
    return [(f'{d}_{a:.2f}',dict(direction=d,alpha=a)) for d in settings['direction_order'] for a in strength]


def verify_sources(data,e,protocol,report):
    original = e.json('numerical_q1/RESULT.json')
    science = e.json('numerical_control_v1/NUMERICAL_PROTOCOL.json')
    equal(pin(e.raw('numerical_control_v1/RUN_NUMERICAL.py')),science['source'],'original science source')
    need(science['source']['sha256'] == '39600f4baadb7e88e99878285daeffb5a56492f5661a26867cbd44dd803b8ef4','fixed scientific source')
    need(pin(e.raw('numerical_control_v1/NUMERICAL_PROTOCOL.json'))['sha256'] ==
         original['protocol_sha256'] == 'b905a39bbb6210ce8de35b6bbf1a391e52d953261addd48d89f5b04d99b9ebd5','fixed scientific protocol')
    need(original['status'] == 'completed' and original['historical_npz_reference_missing'] and
         original['data_reference_mode'] == science['data_reference_mode'] ==
         'semantic_reconstruction_historical_npz_missing','original completed scope')
    need(science['upstream_commit'] == '76a4b00513e4d1abb55794efd6617ce3dbd22168','fixed upstream')
    need(original['environment']['python'].startswith('3.11.') and original['environment']['numpy'] == '1.26.4','original arithmetic versions')
    m = obj(data['upstream_manifest'])
    need(m['schema'] == 'hepta.diagnosis-numerical-source-inputs.v1' and isinstance(m['files'],list) and len(m['files']) == 24,'24-source metadata schema')
    equal(m['cases'],science['cases'],'source-manifest cases')
    need(m['upstream_commit'] == science['upstream_commit'],'source-manifest commit')
    records = {v['path']:v for v in m['files']}
    need(len(records) == 24 and set(records) == set(science['upstream_files']) == set(protocol['upstream_files']),'complete24 source mapping')
    for name,r in records.items():
        raw = data['upstream/'+name]
        equal(pin(raw),science['upstream_files'][name],'original source SHA '+name)
        equal(pin(raw),{k:r[k] for k in ('bytes','sha256')},'24-manifest SHA '+name)
        need(gitblob(raw) == r['git_blob'],'24-manifest Git blob '+name)
    cfg = obj(data['upstream/review_followup/manifest.json'])
    equal(cfg['cases'],science['cases'],'upstream cases')
    equal(cfg['settings'],science['upstream_settings'],'upstream settings')
    equal(cfg['historical_analytical'],science['historical_analytical'],'upstream analytical definition')
    need(data['numerics.py'] == data['upstream/submission_analysis/numerics.py'],'numerics exact Git/24-source correspondence')
    git = obj(data['GIT_INPUT_MANIFEST.json'])
    need(git['schema'] == 'hepta.saved-audit-git-inputs.v1' and len(git['files']) == 5,'five exact Git references')
    for r in git['files']:
        raw = data[r['name']]
        equal(pin(raw),{k:r[k] for k in ('bytes','sha256')},'Git raw '+r['name'])
        need(gitblob(raw) == r['blob'],'Git blob '+r['name'])
        if r['repo'] == 'numpy/numpy':
            need(r['name'] == 'numpy_loops_utils.h.src' and r['ref'] == 'v1.26.4' and r['blob'] ==
                 '5640a1f0b646e02f24a812764b41b670bdc99794','NumPy arithmetic reference')
        else:
            need(r['repo'] == 'FabSchmeiss/FromDiagnosisToRepair' and r['ref'] == science['upstream_commit'],'official comparison commit')
    tree = ast.parse(data['uncertainty.py'])
    assignments = [n for n in tree.body if isinstance(n,ast.Assign) and
                   any(isinstance(t,ast.Name) and t.id == 'METHODS' for t in n.targets)]
    need(len(assignments) == 1,'one official METHODS declaration')
    methods = ast.literal_eval(assignments[0].value)
    equal(methods,['SOURCE','ASTRA','ADAM_SINGLE_ROW__budget','ANALYTICAL_LOCALIZED_DAMPED','CONSTRAINED_ROW_DAMPED'],'official method order')
    prep = obj(data['semantic_manifest'])
    need(prep['status'] == 'prepared_semantically_reference_archive_missing','semantic preparation scope')
    equal(prep['dataset_roots'],science['dataset_roots'],'prepared dataset roots')
    equal(prep['repair_paths'],science['repair_paths'],'prepared repair paths')
    sealraw = e.raw('numerical_q1/selection_seal.json')
    equal(pin(sealraw),original['selection_seal'],'selection seal raw')
    seal = obj(sealraw)
    selectedfiles = {n[len('numerical_q1/'):] for n in e.files if n.startswith(('numerical_q1/histories/','numerical_q1/selections/'))}
    need(len(selectedfiles) == 224 and set(seal['files']) == selectedfiles,'224 exact pretest members')
    for name,p in seal['files'].items():
        equal(p,e.files['numerical_q1/'+name],'seal byte identity')
    need(seal['all_nine_sources_selected'] and seal['test_prediction_calls_before_seal'] == 0 and
         seal['protocol_sha256'] == original['protocol_sha256'],'seal scope')
    report['verified_provenance'] = dict(original_members=250,payloads=249,payload_bytes=31913390,
        seals=224,original_upstream_files=24,official_git_inputs=5,original_source=science['source'],
        original_protocol_sha256=original['protocol_sha256'])
    return original,science,prep,methods


def ordering(data,science,original,report):
    lines = [obj(line) for line in data['stdout.log'].splitlines()]
    selections = [(i,x) for i,x in enumerate(lines) if x.get('stage') == 'case_selected']
    tests = [(i,x) for i,x in enumerate(lines) if x.get('stage') == 'case_test_scored']
    ids = [x['id'] for x in science['cases']]
    equal([x['case'] for _,x in selections],ids,'all nine logged selections')
    equal([x['case'] for _,x in tests],ids,'all nine logged tests')
    need(all(x['selections'] == 8 for _,x in selections) and max(i for i,_ in selections) < min(i for i,_ in tests),'all selections precede tests in stdout')
    phases = [x['phase'] for x in original['timings']]
    need(all(x['completed'] for x in original['timings']),'all completed phase records')
    s = [i for i,p in enumerate(phases) if p.endswith('/serialize_selection')]
    t = [i for i,p in enumerate(phases) if '/test_' in p]
    need(len(s) == 9 and t and max(s) < min(t),'all serialization before test data/source/selected phases')
    for name,counters in original['phase_counts'].items():
        need('/test_' in name or counters.get('test_prediction_calls',0) == 0,'no reported early test calls')
    need(original['selection_sealed'] and original['test_after_all_selections_sealed'],'final sealed flags')
    terminal,stream = obj(data['TERMINAL.raw.json']),obj(data['STREAM.raw.json'])
    need(terminal['job_id'] == stream['job_id'] == '1a2aec2be78-d253-29380' and terminal['state'] == 'succeeded' and
         terminal['exit_code'] == 0 and terminal['terminal_publication_confirmed'] and terminal['output_complete'] and terminal['output_durable'],'trusted original terminal')
    need(bytes.fromhex(stream['stdout']['bytes_hex']) == data['stdout.log'] == stream['stdout']['text'].encode() and
         stream['stdout']['offset'] == 0 and stream['stdout']['next_offset'] == len(data['stdout.log']) and
         stream['stdout']['eof'] and stream['stderr']['bytes_hex'] == '' and stream['stderr']['eof'],'complete original log receipt')
    need(terminal['log_bytes']['stdout']['stored'] == len(data['stdout.log']) and terminal['log_bytes']['stderr']['stored'] == 0,'trusted log byte sizes')
    need(lines[-1]['stage'] == 'numerical_terminal' and lines[-1]['status'] == 'completed','original final event')
    equal(lines[-1]['counts'],original['counts'],'original final counters')
    report['ordering'] = dict(all_nine_before_test=True,selection_lines=[i for i,_ in selections],test_lines=[i for i,_ in tests],
        last_selection_phase=max(s),first_test_phase=min(t),
        evidence_scope='fixed executed code, immutable saved seals, original full log/phase order; no new trusted timestamp attestation')


def train_case(e,case,science,prep,shared,output,report):
    cid,ds = case['id'],case['dataset']
    h = e.json('numerical_q1/histories/'+cid+'.json')
    equal(h['case'],case,'case source binding')
    a = npz(e.raw('numerical_q1/histories/'+cid+'_predictions.npz'))
    labels = dict(repair=a['repair_labels'].ints(200),validation=a['validation_labels'].ints(5979 if ds == 'MNIST' else 5980))
    need(Counter(labels['repair']) == Counter({i:20 for i in range(10)}),'balanced200 repair labels')
    equal(pin(a['repair_labels'].data),prep['datasets'][ds]['labels_raw_identity'],'semantic repair labels')
    if ds in shared:
        equal(labels,shared[ds],'same dataset ordered repair/validation labels')
    else:
        shared[ds] = labels
    srcpred = {part:a['source_'+part].ints(len(y)) for part,y in labels.items()}
    src = {part:metric(srcpred[part],y) for part,y in labels.items()}
    for part in labels:
        equal(h['source_'+part],src[part],'source '+part+' metrics')
    diagnosed = min(range(10),key=src['repair']['recall'].__getitem__)
    need(h['diagnosed'] == diagnosed and h['fit_audit']['wrong_row'] == (diagnosed+1)%10,'diagnosis tie and wrong row')
    need(set(h['source_tensors']) == {'features.1.weight','features.1.bias','classifier.weight','classifier.bias'},'source signature fields')
    equal(h['all_candidate_container'],e.files['numerical_q1/histories/'+cid+'_candidate_weights.pt'],'opaque candidate PT/container pin')
    lines = [obj(line) for line in e.raw('numerical_q1/histories/'+cid+'_candidate_metrics.jsonl').splitlines()]
    records = {x['digest']:x for x in lines}
    need(len(records) == len(lines),'unique candidate metric rows')
    equal(records,h['unique_candidates'],'candidate JSONL/history binding')
    need(set(a) == {'repair_labels','validation_labels','source_repair','source_validation'} |
         {key+'_'+part for key in records for part in labels},'exact prediction/cache array set')
    cache = {}
    for key,record in records.items():
        need(len(key) == 64 and all(c in '0123456789abcdef' for c in key) and record['digest'] == key,'candidate digest key')
        norm = record['norm']
        need(type(norm) in (int,float) and math.isfinite(norm) and norm >= 0,'bound recorded norm')
        pred = {part:a[key+'_'+part].ints(len(y)) for part,y in labels.items()}
        metrics = {part:metric(pred[part],y) for part,y in labels.items()}
        for part in labels:
            equal(record[part],metrics[part],'independent candidate '+part)
        lost = sum(s == y and c != y for s,c,y in zip(srcpred['repair'],pred['repair'],labels['repair']))
        protected = sum(y != diagnosed and s == y and c != y for s,c,y in zip(srcpred['repair'],pred['repair'],labels['repair']))
        need(record['lost_repair'] == lost,'lost repair examples')
        cache[key] = dict(norm=norm,metrics=metrics,protected=protected,gate=rank_gate(src['validation']['recall'],metrics['validation']['recall']))
        append(output/'CANDIDATES.jsonl',dict(case=cid,digest=key,metrics=metrics,
            exact_repair_ba=fraction(exact_ba(metrics['repair'])),exact_validation_ba=fraction(exact_ba(metrics['validation'])),
            recorded_norm=norm,norm_independently_recomputed=False,lost_repair=lost,validation_gate=cache[key]['gate']))
    menus = [obj(line) for line in e.raw('numerical_q1/histories/'+cid+'_menu_choices.jsonl').splitlines()]
    equal(menus,h['menus'],'menu JSONL/history binding')
    equal([x['name'] for x in menus],[x['name'] for x in science['menus']],'eight menu order')
    choices,seen = [],set()
    valid_count,entry_count = 0,0
    for menu,definition in zip(menus,science['menus']):
        name = menu['name']
        specs = entry_specs(name,science['upstream_settings'])
        count = definition['candidates']
        need(len(menu['entries']) == len(specs) == menu['candidate_count'] == count and
             menu['source_plus_candidate_validation_budget'] == 1+count <= 10,'fixed candidate budget')
        row = None if name.startswith('analytical_all_') else (diagnosed+1)%10 if name == 'analytical_wrong_row_damped' else diagnosed
        need(menu['editable_row'] == row and menu['editable_scalar_count'] == (320 if row is None else 32),'bound editable support scope')
        eligible = []
        for order,(entry,(tag,metadata)) in enumerate(zip(menu['entries'],specs)):
            entry_count += 1
            need(entry['order'] == order and entry['id'] == tag,'fixed proposal order')
            for key,value in metadata.items():
                equal(entry['metadata'][key],value,'fixed proposal metadata')
            if entry['status'] == 'invalid':
                need(not entry['admissible'] and entry.get('reason') == 'upstream proposal unavailable' and 'digest' not in entry,'unavailable proposal retained')
                continue
            need(entry['status'] == 'evaluated','proposal status')
            valid_count += 1
            key = entry['digest']
            need(key in cache,'candidate reference')
            seen.add(key);v = cache[key]
            constraint = True
            if name.startswith('qp_'):
                detail = entry['metadata']
                error = detail['serialized_protection_max_violation']
                need(type(error) in (int,float) and math.isfinite(error) and error >= 0,'bound QP geometric violation')
                need(detail['protected_predictions_lost'] == v['protected'],'independent protected prediction losses')
                constraint = error <= science['upstream_settings']['constraint']['serialized_violation_tolerance'] and v['protected'] == 0
                need(detail['constraints_valid'] == constraint,'QP Boolean rule')
            good = v['norm'] > 0 and constraint and v['gate']
            need(entry['constraints_pass'] == constraint and entry['admissible'] == good and entry['zero_update'] == (v['norm'] == 0),'independent admissibility')
            if good:
                eligible.append(((round(v['metrics']['validation']['balanced_accuracy'],14),-v['norm'],-order),key,tag))
        best = max(eligible,key=lambda x:x[0]) if eligible else None
        chosen,tag = (best[1],best[2]) if best else ('source','source_fallback')
        gain = 100*mean10([b-a for a,b in zip(src['validation']['recall'],cache[chosen]['metrics']['validation']['recall'])]) if best else 0.0
        choice = dict(case=cid,method=name,selected=chosen,tag=tag,accepted=best is not None,selected_by='validation_only',
                      candidate_count=count,editable_row=row,validation_budget=1+count,val_gain_pp=gain)
        equal(menu['choice'],choice,'independent rank/fallback selection')
        choices.append(choice)
        append(output/'SELECTIONS.jsonl',dict(choice=choice,eligible_count=len(eligible),
            selected_rank=list(best[0]) if best else None,norm_is_bound_original_value=True))
    need(seen == set(cache),'every candidate used by some menu')
    byname = {m['name']:m for m in menus}
    for prefix in ('analytical_local','analytical_all','qp'):
        damped = {x['id']:x for x in byname[prefix+'_damped']['entries']}
        for entry in byname[prefix+'_full']['entries']:
            equal({k:v for k,v in entry.items() if k != 'order'},
                  {k:v for k,v in damped[entry['id']].items() if k != 'order'},'shared full-strength record')
    need(set(h['selection_checkpoints']) == {x['selected'] for x in choices}-{'source'},'unique selected checkpoint set')
    for key,record in h['selection_checkpoints'].items():
        need(record['path'] == 'selections/'+cid+'_'+key+'.pt','selected checkpoint naming')
        equal({k:record[k] for k in ('bytes','sha256')},e.files['numerical_q1/'+record['path']],'opaque selected PT byte binding')
    counts = report['counts']
    counts['candidates'] += len(cache);counts['menus'] += len(choices)
    counts['candidate_entries'] += entry_count;counts['evaluated_entries'] += valid_count
    counts['reused_metrics'] += valid_count-len(cache);counts['selected_checkpoints'] += len(h['selection_checkpoints'])
    counts['metric_recomputations'] += 2+2*len(cache)
    return h,choices


def test_case(e,h,choices,output,report):
    case = h['case'];cid = case['id']
    saved = e.json('numerical_q1/test/'+cid+'.json')
    equal(saved['case'],case,'test case')
    a = npz(e.raw('numerical_q1/test/'+cid+'_predictions.npz'))
    need(set(a) == {'labels','source'} | set(h['selection_checkpoints']),'test only selected unique checkpoints')
    labels = a['labels'].ints(10000)
    pred = {k:v.ints(10000) for k,v in a.items() if k != 'labels'}
    metrics = {k:metric(v,labels) for k,v in pred.items()}
    equal(saved['metrics'],metrics,'independent test metrics')
    src = metrics['source'];rows = []
    need(len(saved['rows']) == len(choices) == 8,'eight test rows')
    for choice,record in zip(choices,saved['rows']):
        selected = metrics[choice['selected']]
        diff = [100*(b-a) for a,b in zip(src['recall'],selected['recall'])]
        row = dict(**choice,dataset=case['dataset'],seed=case['seed'],target_annotation=case['target'],diagnosed=h['diagnosed'],
                   source_sha256=case['source_sha256'],source_test=src,selected_test=selected,
                   deployed_test_gain_pp=mean10(diff),deployed_worst_loss_pp=-min(diff),
                   deployed_target_recall_gain_pp=diff[case['target']],
                   heldout_gate=choice['accepted'] and rank_gate(src['recall'],selected['recall']))
        equal(record,row,'independent test row')
        rows.append(row)
        append(output/'TEST_ROWS.jsonl',dict(row=row,exact_source_ba=fraction(exact_ba(src)),
            exact_selected_ba=fraction(exact_ba(selected)),exact_gain_pp=fraction(100*(exact_ba(selected)-exact_ba(src)))))
    report['counts']['metric_recomputations'] += len(metrics)
    report['counts']['test_vectors'] += len(metrics)
    return rows,labels,pred


def compare_official(data,science,methods,test_data,output,report):
    mapping = [('SOURCE',None),('ADAM_SINGLE_ROW__budget','adam_single_row'),
               ('ANALYTICAL_LOCALIZED_DAMPED','analytical_local_damped'),('CONSTRAINED_ROW_DAMPED','qp_damped')]
    records = []
    for ds,field in [('MNIST','paired_mnist.npz'),('Fashion-MNIST','paired_fashion.npz')]:
        a = npz(data[field])
        need(set(a) == {'correct','labels','case_ids','methods'},'official NPZ keys')
        ids = [c['id'] for c in science['cases'] if c['dataset'] == ds]
        equal(a['case_ids'].strings(len(ids)),ids,'official case-major order')
        equal(a['methods'].strings(5),methods,'official method-major inner order')
        labels = a['labels'].ints(10000)
        for ci,cid in enumerate(ids):
            rows,local_labels,predictions = test_data[cid]
            equal(labels,local_labels,'same ordered official test labels')
            selected = {r['method']:r['selected'] for r in rows}
            for official,local in mapping:
                selected_id = 'source' if local is None else selected[local]
                observed = bytes(int(p == y) for p,y in zip(predictions[selected_id],labels))
                expected = a['correct'].column(ci*5+methods.index(official),len(ids)*5)
                differences = [i for i,(x,y) in enumerate(zip(observed,expected)) if x != y]
                r = dict(case=cid,dataset=ds,official_method=official,local_method=local or 'source',
                    samples=10000,equal=not differences,mismatch_count=len(differences),mismatch_indices=differences,
                    local_correct=sum(observed),official_correct=sum(expected),local_correctness=pin(observed),official_correctness=pin(expected),
                    local_only_correct=sum(x and not y for x,y in zip(observed,expected)),
                    official_only_correct=sum(y and not x for x,y in zip(observed,expected)))
                records.append(r);append(output/'OFFICIAL_COMPARISONS.jsonl',r)
    need(len(records) == 36,'36 comparisons')
    report['official_comparison'] = dict(vectors=36,elements=360000,all_equal=all(r['equal'] for r in records),
        equal_vectors=sum(r['equal'] for r in records),mismatching_elements=sum(r['mismatch_count'] for r in records),
        ASTRA='name/order only, excluded from new-run comparison; zero ASTRA executions',
        mismatches_never_change_original_gates=True)


def summarize(rows,original,science,report):
    summary,contrasts = [],[]
    adam = {r['case']:r for r in rows if r['method'] == 'adam_single_row'}
    for menu in science['menus']:
        subset = [r for r in rows if r['method'] == menu['name']]
        need(len(subset) == 9,'nine cases per menu')
        s = dict(method=menu['name'],cases=9,validation_acceptances=sum(r['accepted'] for r in subset),
            heldout_gate_successes=sum(r['heldout_gate'] for r in subset),
            mean_test_gain_pp=leftsum(r['deployed_test_gain_pp'] for r in subset)/9,
            mean_worst_loss_pp=leftsum(r['deployed_worst_loss_pp'] for r in subset)/9)
        summary.append(s)
        delta = [r['deployed_test_gain_pp']-adam[r['case']]['deployed_test_gain_pp'] for r in subset]
        contrasts.append(dict(method=menu['name'],reference='adam_single_row',cases=[r['case'] for r in subset],
            paired_gain_difference_pp=delta,mean=leftsum(delta)/9,median=sorted(delta)[4],
            wins=sum(x > 0 for x in delta),ties=sum(x == 0 for x in delta),losses=sum(x < 0 for x in delta)))
    equal(original['summary'],summary,'all eight original aggregate summaries')
    report['eight_arm_summary'] = summary
    report['descriptive_nine_point_contrasts'] = contrasts
    report['descriptive_scope'] = 'same published sources/shared test, no new bootstrap, significance, confidence interval or independent-world claim'


def main():
    path = Path(sys.argv[1]).resolve()
    raw = read(path);protocol = obj(raw)
    need(protocol['schema'] == 'hepta.diagnosis-rebuilt-saved-audit-protocol.v2' and protocol['status'] == 'frozen_not_run','new frozen protocol')
    equal(pin(read(__file__)),protocol['source'],'new audit source identity')
    output = Path(protocol['output_directory'])
    need(output.is_absolute() and output.name == 'result_q1','new private output boundary')
    output.mkdir(mode=0o700,exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start,cpu = time.monotonic(),time.process_time()
    report = dict(schema='hepta.diagnosis-rebuilt-saved-audit-result.v2',status='running',source=protocol['source'],protocol=pin(raw),
        new_models=0,new_backward=0,new_scientific_runs=0,PT_deserializations=0,upstream_code_imports=0,original_gates_modified=False,
        original_v1_restored=False,executor_provenance='independently rebuilt after local executor outage; not a byte restoration/minimal diff of v1',
        counts=dict(candidates=0,menus=0,candidate_entries=0,evaluated_entries=0,reused_metrics=0,
                    selected_checkpoints=0,metric_recomputations=0,test_vectors=0))
    def timeout(signum,frame):
        report['timeout_signal'] = signum
        raise TimeoutError('frozen resource deadline')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(60)
    e = None
    try:
        specs = dict(protocol['inputs'])
        for name,p in protocol['upstream_files'].items():
            need(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts,'relative upstream source')
            specs['upstream/'+name] = dict(path=str(Path(protocol['upstream_root'])/name),**p)
        data = {}
        for name,p in specs.items():
            data[name] = read(p['path'])
            equal(pin(data[name]),{k:p[k] for k in ('bytes','sha256')},'input before '+name)
        report['input_pins_before'] = {k:pin(v) for k,v in data.items()}
        report['resources_observed'] = dict(affinity=sorted(os.sched_getaffinity(0)),
            cpu_seconds=list(resource.getrlimit(resource.RLIMIT_CPU)),address_space_bytes=list(resource.getrlimit(resource.RLIMIT_AS)))
        e = Archive(data['archive'],protocol['original_manifest'])
        original,science,prep,methods = verify_sources(data,e,protocol,report)
        need(len(science['cases']) == 9 and len(science['menus']) == 8,'nine by eight scope')
        ordering(data,science,original,report)
        histories,choices,rows,tests,labels = [],[],[],{},{}
        for case in science['cases']:
            h,c = train_case(e,case,science,prep,labels,output,report)
            histories.append(h);choices.extend(c)
        equal(choices,original['candidate_selections'],'all72 selections')
        case_records = [dict(id=h['case']['id'],source_sha256=h['case']['source_sha256'],diagnosed=h['diagnosed'],
            target_annotation=h['case']['target'],unique_candidates=len(h['unique_candidates']),choices=8,source_tensors_unchanged=True) for h in histories]
        equal(case_records,original['cases'],'all original case records')
        for h in histories:
            c = [x for x in choices if x['case'] == h['case']['id']]
            result = test_case(e,h,c,output,report)
            rows.extend(result[0]);tests[h['case']['id']] = result
        equal(rows,original['test_rows'],'all72 test rows')
        equal(report['counts'],dict(candidates=333,menus=72,candidate_entries=378,evaluated_entries=378,reused_metrics=45,
            selected_checkpoints=44,metric_recomputations=737,test_vectors=53),'complete independent counts')
        for key,n in [('unique_candidates_evaluated',333),('candidate_metric_cache_hits',45),('selected_checkpoint_deserializations',44),('test_prediction_calls',53)]:
            need(original['counts'][key] == n,'original reported counter '+key)
        summarize(rows,original,science,report)
        compare_official(data,science,methods,tests,output,report)
        report['scope_limits'] = [
            'Norm, actual tensor support and tensor fingerprint are original-run records bound through JSONL/history, opaque PT bytes, seals and executed source; not independently recomputed.',
            'QP protected-example losses and tolerance Boolean are independently counted; geometric violation/solver solution remain bound original records.',
            'Repair label raw SHA binds semantic manifest; validation labels are shared saved ordered vectors; training IDX not reread.',
            'Historical repair NPZ byte identity remains missing/open; semantic reconstruction and prior data_for array_equal do not replace it.',
            'Original36000 backward is a preserved logged counter, not a new execution or new training measurement.',
            'Original code/seals/log order is saved execution consistency, not a separate trusted timestamp proof.']
        after = {}
        for name,p in specs.items():
            after[name] = pin(read(p['path']))
            equal(after[name],report['input_pins_before'][name],'input after '+name)
        need(read(path) == raw,'protocol unchanged')
        equal(pin(read(__file__)),protocol['source'],'source unchanged')
        report['input_pins_after'] = after
        report['original_inputs_unchanged_after'] = True
        report['status'] = 'passed' if report['official_comparison']['all_equal'] else 'internally_verified_official_differences_preserved'
    except BaseException as exc:
        report.update(status='failed',error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        signal.alarm(0)
        if e is not None:
            e.z.close()
        report.update(wall_seconds=time.monotonic()-start,cpu_seconds=time.process_time()-cpu,
                      max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        report['output_records'] = {p.name:pin(p.read_bytes()) for p in sorted(output.glob('*.jsonl'))}
        write(output/'RESULT.json',report)
        print(json.dumps(dict(status=report['status'],counts=report['counts'],wall_seconds=report['wall_seconds'],
                             new_models=0,new_backward=0,PT_deserializations=0)),flush=True)


if __name__ == '__main__':
    main()
