"""Independent byte/schema/AST review. Never import or execute Q13 candidates."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import json
import os
import stat
import struct
import sys
import traceback
import zipfile
import zlib

ROOT = Path('/workspace/scratch/29c21622cfa1/ndu_text_q13_hia_source_v1')
OUT = Path(__file__).resolve().parent
PINS = {
    'HANDOFF.json': (4765, 'cae3b673cb3d49d05ba45c35403722598d9ae8fa1bd794b7b414d0ad0ed8e7b3'),
    'SOURCE_MANIFEST.json': (20020, 'b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871'),
    'SOURCE_BUNDLE.zip': (173048, '98e42c3c3c17caf2dda7c5a53f5fa04213ebd7529bef6d4bf8cc595e6e871cd2'),
    'core/text_q13.core.json': (22308, '50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad'),
}
CHECKS, READS = [], {}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def need(name, condition):
    CHECKS.append({'check': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError('metadata mismatch: ' + name)


def pairs(xs):
    result = {}
    for k, v in xs:
        if k in result:
            raise ValueError('duplicate JSON key')
        result[k] = v
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def read(rel):
    path = ROOT / rel
    st = path.lstat()
    need('regular:' + rel, stat.S_ISREG(st.st_mode))
    raw = path.read_bytes()
    need('bounded-stable:' + rel, len(raw) == st.st_size and len(raw) <= 2 * 1024 * 1024)
    got = {'path': rel, **pin(raw)}
    if rel in READS:
        need('repeat-identical:' + rel, READS[rel] == got)
    READS[rel] = got
    return raw


def jread(rel):
    return decode(read(rel))


def small_record(x):
    return {k: x[k] for k in ('bytes', 'sha256')}


def fword(x):
    if type(x) is not float:
        raise TypeError('saved JSON F64 must remain a float')
    raw = struct.pack('<d', x)
    if ((int.from_bytes(raw, 'little') >> 52) & 2047) == 2047:
        raise ValueError('nonfinite saved F64')
    return raw.hex()


def words(h, n):
    if type(h) is not str or len(h) != n * 16 or bytes.fromhex(h).hex() != h:
        raise ValueError('saved canonical full-word vector')
    return [h[16*i:16*i+16] for i in range(n)]


def array_words(xs, n):
    if type(xs) is not list or len(xs) != n:
        raise ValueError('saved exact array shape')
    return [fword(x) for x in xs]


def fraction_shape(x):
    # Serialization/canonical token check only: no Fraction evaluation.
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        return False
    if any(type(x[k]) is not str for k in x):
        return False
    n, d = int(x['numerator']), int(x['denominator'])
    return d > 0 and str(n) == x['numerator'] and str(d) == x['denominator']


def main():
    for name, (size, sha) in PINS.items():
        need('task-fixed-pin:' + name, pin(read(name)) == {'bytes': size, 'sha256': sha})
    mf = jread('SOURCE_MANIFEST.json')
    need('manifest-shape-count', mf['schema'] == 'ndu.text-q13-hia.source-manifest.v1'
         and len(mf['members']) == mf['member_count'] == 97)
    need('manifest-total', sum(x['bytes'] for x in mf['members']) == mf['total_bytes'] == 1488538)
    need('source-only-status', mf['status'] == 'FROZEN_SOURCE_ONLY'
         and mf['actual_qualification'] is False and mf['candidate_calls'] == 0)
    original_bytes, py = {}, []
    for m in mf['members']:
        name = m['path']
        pp = PurePosixPath(name)
        need('manifest-safe-unique:' + name,
             name not in original_bytes and not pp.is_absolute() and '..' not in pp.parts
             and str(pp) == name and '\\' not in name)
        raw = read(name)
        need('manifest-member:' + name, pin(raw) == small_record(m))
        original_bytes[name] = raw
        if name.endswith('.py'):
            ast.parse(raw, filename=name)
            py.append({'path': name, **pin(raw)})
    need('nine-python-AST-only', len(py) == 9)

    archive_rows = []
    expected_zip = mf['members'] + [{'path': 'SOURCE_MANIFEST.json', **pin(read('SOURCE_MANIFEST.json'))}]
    with zipfile.ZipFile(ROOT / 'SOURCE_BUNDLE.zip') as archive:
        need('zip-complete-98', archive.namelist() == [x['path'] for x in expected_zip]
             and len(set(archive.namelist())) == 98)
        for m in expected_zip:
            raw = archive.read(m['path'])  # Full member EOF and built-in CRC, no extraction.
            zi = archive.getinfo(m['path'])
            expected = read(m['path'])
            need('zip-full-byte-sha-crc-eof:' + m['path'], raw == expected
                 and pin(raw) == small_record(m) and zi.file_size == len(raw)
                 and zi.CRC == zlib.crc32(raw))
            archive_rows.append({'path': m['path'], **pin(raw), 'crc32': zi.CRC})
    author_archive = jread('SOURCE_BUNDLE_READBACK.json')
    need('author-archive-report-matches', small_record(author_archive['archive']) == pin(read('SOURCE_BUNDLE.zip'))
         and author_archive['members'] == [{k: x[k] for k in ('path', 'bytes', 'sha256')} for x in archive_rows])

    lock = jread('contracts/INPUT_LOCK.json')
    need('input-lock-49', len(lock['members']) == 49 and len({x['path'] for x in lock['members']}) == 49)
    original_input_sources = []
    for m in lock['members']:
        raw = read(m['path'])
        need('input-lock:' + m['path'], pin(raw) == small_record(m))
        source = Path(m['source_path'])
        # Only the explicit existing saved-input sources named by the frozen lock.
        present = source.is_file()
        row = {'path': str(source), 'present': present}
        if present:
            source_raw = source.read_bytes()
            row.update(pin(source_raw))
            need('input-original-exact:' + m['path'], source_raw == raw)
        original_input_sources.append(row)
    upstream = jread('inputs/reference/FILE_MANIFEST.json')
    admission = jread('inputs/reference_control/ROOT_ADMISSION.json')
    result = jread('inputs/reference/RESULT.json')
    need('reference-38-members', len(upstream['members']) == 38 and upstream['members'] == admission['full_members'])
    need('reference-full-manifest-pin', admission['manifest'] == pin(read('inputs/reference/FILE_MANIFEST.json')))
    need('reference-result-pin', admission['result'] == pin(read('inputs/reference/RESULT.json'))
         and admission['result']['sha256'] == lock['original_reference_result_sha256'])
    need('reference-saved-normal', admission['passed'] is True and admission['normal']['exit_code'] == 0
         and admission['normal']['timed_out'] is False and admission['new_candidate_reference_calls'] == 8)
    for channel in ('stdout', 'stderr'):
        need('reference-saved-stream:' + channel,
             pin(read('inputs/reference_control/' + channel + '.original')) == admission['normal'][channel])
    for m in upstream['members']:
        need('reference-member:' + m['path'], pin(read('inputs/reference/' + m['path'])) == small_record(m))
    params = jread('inputs/reference/PARAMETERS.json')
    wraw, braw = read('inputs/reference/T_weight.f64le'), read('inputs/reference/T_bias.f64le')
    need('reference-6392-word-layout', len(wraw) == 48128 and len(braw) == 3008
         and params['words'] == 6392 and params['box'] == 4
         and params['shapes'] == {'T_weight': [4,94,16], 'T_bias': [4,94]})
    for role in ('T_weight','T_bias'):
        need('reference-parameter-pin:' + role, pin(read('inputs/reference/' + params[role]['path'])) == small_record(params[role]))
    group_rows = []
    original_class_words = []
    for row in range(2):
        before = jread('inputs/raw/RAW_before_%d.json' % row)
        after = jread('inputs/raw/RAW_after_%d.json' % row)
        need('original-raw-row:%d' % row, before['row'] == after['row'] == row)
        for k in ('packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word'):
            need('before-after-same-input:%d:%s' % (row,k), before[k] == after[k])
        for when in ('before', 'after'):
            name = 'RAW_%s_%d.json' % (when,row)
            need('upstream-raw-pin:' + name, result['inputs'][name] == pin(read('inputs/raw/' + name)))
        fw = words(before['features_words'],16)
        hw = words(before['original_selected_words'],376)
        bw = words(before['beta_word'],1)[0]
        for slot in range(4):
            stem = 'inputs/reference/REF_%d_%d' % (slot,row)
            req, ret, ck = (jread(stem + '.' + s + '.json') for s in ('REQUEST','RETURN','CHECKS'))
            tag = '%d:%d' % (row,slot)
            need('reference-request-ABI:' + tag, set(req) == {'row','slot','features','head','weights','bias','beta','label','position'})
            need('reference-return-ABI:' + tag, set(ret) == {'affine','counts_at_return','output','partial_sums','predicted_ascii','products','progress','scaled'})
            need('reference-coordinates:' + tag, req['row'] == row and req['slot'] == slot
                 and req['label'] == before['labels'][slot] and req['position'] == before['selected_positions'][slot])
            need('reference-input-F64-words:' + tag, array_words(req['features'],16) == fw
                 and array_words(req['head'],94) == hw[94*slot:94*(slot+1)] and fword(req['beta']) == bw)
            need('reference-check-scope:' + tag, ck['row'] == row and ck['slot'] == slot
                 and ck['target'] == req['label'] and ck['position'] == req['position'])
            need('reference-return-pin:' + tag, small_record(ck['retained_full_return']) == pin(read(stem + '.RETURN.json')))
            need('reference-full-vectors:' + tag, len(req['weights']) == len(req['bias']) == 94
                 and len(ck['real_output_of_rounded_candidate']) == len(ck['F64_minus_real_output']) == 94)
            for field in ('affine','output','scaled'):
                array_words(ret[field],94)
            for field in ('products','partial_sums'):
                need('reference-intermediate-outer-shape:' + tag + ':' + field, len(ret[field]) == 94)
                for xs in ret[field]:
                    array_words(xs,16)
            outputs = []
            for c in range(94):
                offset = (slot*94+c)*16*8
                weight_words = [wraw[offset+8*k:offset+8*k+8].hex() for k in range(16)]
                bias_word = braw[(slot*94+c)*8:(slot*94+c+1)*8].hex()
                need('saved-class-parameter-F64-binding:%d:%d:%d' % (row,slot,c+33),
                     array_words(req['weights'][c],16) == weight_words and fword(req['bias'][c]) == bias_word)
                need('saved-Fraction-token-shape:%d:%d:%d' % (row,slot,c+33),
                     fraction_shape(ck['real_output_of_rounded_candidate'][c]) and fraction_shape(ck['F64_minus_real_output'][c]))
                word = fword(ret['output'][c]); outputs.append(word)
                original_class_words.append({'row':row,'slot':slot,'ascii':c+33,'saved_output_f64le':word,
                                             'original_full_return_sha256': pin(read(stem + '.RETURN.json'))['sha256']})
            group_rows.append({'row':row,'slot':slot,'position':req['position'],'label':req['label'],
                               'request':pin(read(stem + '.REQUEST.json')), 'return':pin(read(stem + '.RETURN.json')),
                               'checks':pin(read(stem + '.CHECKS.json')), 'saved_output_word_count':len(outputs),
                               'saved_output_array_pin':pin(bytes.fromhex(''.join(outputs)))})
    need('all-original-752-output-words-bound', len(original_class_words) == 752 and len(group_rows) == 8)

    core = jread('core/text_q13.core.json')
    catalog = jread('read_documents/CORE_V9_OPCODE_CATALOG.original.json')
    opmap = {x['name']:x for x in catalog['instructions']}
    funcs = {f['name']:f for f in core['functions']}
    need('core-schema-export', core['schema'] == catalog['core_schema'] == 'hepta.hia.program.v9'
         and core['exports'] == ['text_q13'] and set(funcs) == {'sum4','text_q13'})
    op_rows, shifts, counts, calls = [], [], {}, 0
    for fn in core['functions']:
        name = fn['name']; blocks=fn['blocks']; params=fn['params']
        need('core-single-entry:' + name, len(blocks)==1 and blocks[0]['id']==fn['entry']=='entry' and blocks[0]['params']==params)
        env={x['name']:x['type'] for x in params}; const={}; effects=set()
        need('core-param-types:' + name, len(env)==len(params) and len(params)<=6 and set(env.values())=={'u64'})
        for i,op in enumerate(blocks[0]['ops']):
            tag='%s:%d' % (name,i); spec=opmap[op['op']]
            need('core-op-object:' + tag, set(op)=={'op','args','out','attrs'} and len(op['out'])==1 and set(op['attrs'])==set(spec['attributes']))
            ts=[env[x] for x in op['args']]; out=op['out'][0]
            need('core-SSA:' + tag, out['name'] not in env and set(out)=={'name','type'})
            if op['op']=='call':
                callee=funcs[op['attrs']['function']]
                need('core-call-interface:' + tag, name=='text_q13' and callee['name']=='sum4'
                     and ts==[x['type'] for x in callee['params']] and [out['type']]==callee['returns'])
                effects.update(callee['effects']); calls+=1
            else:
                expected=spec['operands']
                good=len(ts)==len(expected)
                for k,(actual,rule) in enumerate(zip(ts,expected)):
                    good &= actual==ts[int(rule[1:])] if rule.startswith('=') else actual in catalog['type_groups'].get(rule,[rule])
                need('catalog-operand-signature:' + tag, good)
                rr=spec['results'][0]
                if rr.startswith('declared:'):
                    good=out['type'] in catalog['type_groups'][rr.split(':')[1]]
                elif rr.startswith('='):
                    good=out['type']==ts[int(rr[1:])]
                else:
                    good=out['type']==rr
                need('catalog-result-signature:' + tag, good)
            if op['op']=='const':
                v=op['attrs']['value']; need('u64-constant:' + tag, type(v) is int and out['type']=='u64' and 0<=v<2**64); const[out['name']]=v
            if op['op']=='int.shr.checked':
                amount=const.get(op['args'][1]); need('constant-safe-shift:' + tag, type(amount) is int and 0<=amount<64)
                shifts.append({'function':name,'index':i,'amount':amount})
            effects.update(spec['effects']); env[out['name']]=out['type']
            op_rows.append({'function':name,'index':i,'opcode':op['op'],'operand_types':ts,'result_type':out['type']})
        term=blocks[0]['term']
        need('core-effects-and-return:' + name, set(fn['effects'])==effects=={'trap'}
             and term['op']=='ret' and [env[x] for x in term['values']]==fn['returns']==['u64'])
        counts[name]=len(blocks[0]['ops'])
    need('core-source-counts', counts=={'sum4':37,'text_q13':26} and calls==4 and len(op_rows)==63)
    need('core-expanded-static-count', counts['text_q13']+calls*counts['sum4']==174)
    guide = read('read_documents/SCALAR_CALL_VALIDATION_GUIDE.original.txt')
    profile=jread('read_documents/SCALAR_VALIDATION_PROFILE.artifact.json')
    boundary=jread('contracts/HIA_PLANNED_BOUNDARY.json')
    hmanifest=jread('read_documents/HIA_MANIFEST.original.json')
    need('proof-profile-static-bounds', 63<=profile['limits']['operations'] and 174<=profile['limits']['expanded_operations']
         and calls<=profile['limits']['source_call_sites'] and 2<=profile['limits']['functions']
         and 6<=profile['limits']['abi_argument_words'])
    need('proof-profile-trap-scope', b'Pure computation and explicit trap only' in guide)
    need('distinct-catalog-scopes-not-conflated', catalog['schema']=='hepta.hia.opcode-catalog.v1'
         and profile['schema']=='hepta.hia.agent.scalar-call-validation-profile.v1'
         and profile['catalog_sha256']==hmanifest['catalog_sha256']==boundary['catalog_sha256'])
    for short, name in [('validation_scalar_calls','SCALAR_VALIDATION_PROFILE.artifact.json'),
                        ('target','TARGET_PROFILE.artifact.json'),('compiler','COMPILER_PROFILE.artifact.json'),
                        ('backend','BACKEND_PROFILE.original.txt')]:
        need('formal-profile-artifact:' + short, pin(read('read_documents/' + name))['sha256']==boundary['profile_artifacts'][short]['sha256'])
    for short in ('SCALAR_VALIDATION_PROFILE','TARGET_PROFILE','COMPILER_PROFILE'):
        display=read('read_documents/' + short + '.original.json'); artifact=read('read_documents/' + short + '.artifact.json')
        need('preserved-display-LF-distinction:' + short, display==artifact+b'\n' and decode(display)==decode(artifact))
    workload=jread('read_documents/WORKLOAD_SCHEMA.original.json')['oneOf'][0]
    need('workload-preserved-formal-SHA', pin(read('read_documents/WORKLOAD_SCHEMA.original.json'))['sha256']==boundary['workload_schema_artifact']['sha256'])
    need('workload-v1-planned-schema', workload['properties']['schema']['const']=='hepta.hia.agent.workload.v1'
         and workload['properties']['cases']['maxItems']==512 and 376<=512
         and 'integer' in [x.get('type') for x in workload['properties']['cases']['items']['properties']['arguments']['items']['anyOf']])
    witness=read('read_documents/EXPORT_TEST_SOURCE.upstream.original.py.txt')
    blob=hashlib.sha1(b'blob '+str(len(witness)).encode()+b'\0'+witness).hexdigest()
    wt=ast.parse(witness); exports=[]
    for node in ast.walk(wt):
        if isinstance(node,ast.Dict):
            for k,v in zip(node.keys,node.values):
                if isinstance(k,ast.Constant) and k.value=='exports' and isinstance(v,ast.List) and all(isinstance(y,ast.Constant) and type(y.value) is str for y in v.elts):
                    exports.append([y.value for y in v.elts])
    need('saved-export-witness', blob=='4866c6ae5c44f92da3b24ecc9a486ca6bea429c4' and ['fn0'] in exports and ['entry'] in exports)
    need('no-official-acceptance-claim', boundary['official_core_admission_obtained'] is False
         and boundary['official_native_refinement_obtained'] is False and boundary['official_loaded_execution_obtained'] is False)
    for x in jread('contracts/DOCUMENT_PINS.json')['members']:
        need('document-pin:' + x['path'], pin(read(x['path']))==small_record(x))
    plan=jread('contracts/FIXED_PLAN.json'); mat=plan['matrix']
    need('planned-counts-only', mat['classes_total']==2*4*94==752 and mat['comparisons_total']==8*93==744
         and mat['named_requests_success_path']==mat['named_returns_success_path']==1+752+8+2==763
         and mat['rounding_returns_total']==752*35==26320 and mat['Core_opcode_returns_total']==752*174==130848
         and mat['Core_function_returns_total']==752*5==3760 and mat['workload_case_counts']==[376,376])
    for name,raw in original_bytes.items():
        need('frozen-source-after:' + name,(ROOT/name).read_bytes()==raw)
    return {
        'schema':'repo-audit.q13.metadata-source-only.v1','passed':True,
        'source_root':str(ROOT),'fixed_pins':{n:{'bytes':v[0],'sha256':v[1]} for n,v in PINS.items()},
        'manifest_members':97,'archive_members':98,'input_members':49,'python_AST_only':py,
        'archive_readback':archive_rows,'original_input_locations':original_input_sources,
        'saved_group_bindings':group_rows,'original_752_F64_word_bindings':original_class_words,
        'static_core_operations':op_rows,'static_shifts':shifts,
        'checks':CHECKS,'check_count':len(CHECKS),'read_identities':list(READS.values()),
        'candidate_imports':0,'candidate_function_calls':0,'quantizer_calls':0,'Core_interpreter_calls':0,
        'new_Fraction_or_affine_or_margin_computations':0,'model_codec_native_H_Git_calls':0,
        'official_HIA_acceptance':False,'new_qualification_results':None,
        'scope':'bytes/CRC/EOF, AST and saved word/schema binding only; no arithmetic qualification or official verifier executed',
    }


if __name__=='__main__':
    try:
        result=main()
    except BaseException as e:
        result={'schema':'repo-audit.q13.metadata-source-only.v1','passed':False,'checks':CHECKS,
                'read_identities':list(READS.values()),'error':{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}}
    data=(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    target=OUT/'METADATA_AND_AST_REVIEW.json'
    with target.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    print(json.dumps({'passed':result['passed'],'checks':len(CHECKS),'output':str(target),**pin(data)},sort_keys=True))
    raise SystemExit(0 if result['passed'] else 1)
