"""Verify retained independent hard-NDU evidence; no model or target calls."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import ast
import gzip
import hashlib
import io
import json
import math
import struct
import zipfile

B=Path(__file__).resolve().parent.parent
P=B/'repo_audit_hard_ndu_readonly_v1'
OUT=Path(__file__).resolve().parent

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def tool(name):
    obj=json.loads((P/name).read_bytes());assert obj['isError'] is False
    if isinstance(obj.get('structuredContent'),dict):return obj['structuredContent']
    assert len(obj['content'])==1 and obj['content'][0]['type']=='text'
    return json.loads(obj['content'][0]['text'])

def frac(v):return Fraction(int(v['numerator']),int(v['denominator']))

def npy_words(raw):
    assert raw[:8]==b'\x93NUMPY\x01\x00'
    n=struct.unpack('<H',raw[8:10])[0]
    header=ast.literal_eval(raw[10:10+n].decode('latin1').strip())
    assert header['descr']=='<f8' and header['fortran_order'] is False
    body=raw[10+n:];assert len(body)==8*math.prod(header['shape'])
    return body,list(struct.unpack('<'+'d'*(len(body)//8),body))

def main():
    packet_raw=(P/'SOURCE_AND_INPUT_PACKET.json').read_bytes()
    assert pin(packet_raw)=={'bytes':131614,'sha256':'d8db6978a66fd55b63f0cf9f82997afc0e2de548039c40eb327d4d0d98aa80ef'}
    packet=json.loads(packet_raw);src=packet['source_files'];manifest=json.loads(src['SOURCE_MANIFEST.json'])
    assert len(src)==14 and set(src)==set(manifest['files'])|{'SOURCE_MANIFEST.json'}
    assert pin(src['SOURCE_MANIFEST.json'].encode())['sha256']==packet['source_manifest_sha256']
    parsed=[]
    for name,expected in manifest['files'].items():
        assert pin(src[name].encode())==expected
        if name.endswith('.py'):ast.parse(src[name],filename=name);parsed.append(name)
    assert len(parsed)==11
    start,status,logs=(tool(n) for n in ['ACTUAL_START.tool.json','ACTUAL_STATUS.tool.json','ACTUAL_LOGS.tool.json'])
    job='1a2b5c20917-d253-397e3'
    assert start['job']['id']==status['job_id']==logs['job_id']==job
    assert start['reused'] is False and start['launch']['ok'] is True
    assert status['state']=='succeeded' and status['exit_code']==0
    assert all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
    assert all(status[k] is False for k in ('automatic_retry','cancelled','timed_out'))
    streams={}
    for name,n in [('stdout',990),('stderr',0)]:
        row=logs[name];raw=bytes.fromhex(row['bytes_hex'])
        assert row['offset']==0 and row['eof'] is True and row['next_offset']==row['size']==len(raw)==n
        assert raw==row['text'].encode()==(P/('ACTUAL_NORMAL_'+name.upper()+'.original')).read_bytes()
        assert status['log_bytes'][name]=={'seen':n,'stored':n}
        assert status['log_synced'][name] is True and status['log_truncated'][name] is False and status['log_errors'][name] is None
        streams[name]=raw
    receipt=json.loads(streams['stdout'])
    assert receipt['passed'] is True and receipt['error'] is None and receipt['finalization_errors']==[]
    compressed=(P/'first_readback_v1.original.zip.transport.gz').read_bytes()
    assert pin(compressed)=={'bytes':1236600,'sha256':'74b64fd523c4b58e8e27896ad1d329b2efcd5a17d4d0c02563a698c58cd61f2d'}
    raw=gzip.decompress(compressed);assert raw==(P/'first_readback_v1.original.zip').read_bytes()
    expected_zip={'bytes':9996716,'sha256':'fde4e52f2635bd8e25761681e20f067106bd45ed8df689ee0af4fb458d9008b3'}
    assert pin(raw)==expected_zip==receipt['archive']['archive_record']
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==59
        mf=json.loads(z.read('FILE_MANIFEST.json'))
        assert mf['inventory_errors']==[] and set(z.namelist())==set(mf['files'])|{'FILE_MANIFEST.json'}
        for name,expected in mf['files'].items():assert pin(z.read(name))==expected
        report=json.loads(z.read('READBACK_RESULT.json'));checks=json.loads(z.read('CHECKS.json'))
        assert report['passed'] is True and checks['passed'] is True
        assert len(checks['checks'])==report['checks_passed']==4475 and all(x['passed'] for x in checks['checks'])
        assert report['audit_normal_job_id']==job and report['original_job_id']=='1a2b5b767aa-d253-3964f'
        assert report['original_source_commit']=='44133e5c7e31363d328297cdafa218616e08c344'
        assert report['original_G_status']=='FAILED' and report['original_G_relabelled'] is False
        assert report['audit_source_manifest_sha256']==packet['source_manifest_sha256'] and report['audit_input_sha256']==packet['input_binding_sha256']
        for name in ['RESULT.json','PROCESS.json','KERNEL_SUMMARY.json','CLOSE_RETURN.original.json']:
            assert z.read('originals/science/'+name)==(B/'root_hard_ndu_actual_v1/originals'/name).read_bytes()
        assert z.read('originals/OUTER_RECEIPT.original.json')==(B/'root_hard_ndu_actual_v1/originals/first_hard_ndu_q1.OUTER_RECEIPT.json').read_bytes()
        ledger=json.loads(z.read('COMPLETE_RETURN_LEDGER.json'));caps=json.loads(z.read('CAPTURE_IDENTITIES.json'))
        assert len(ledger['rows'])==len(caps)==757 and len(ledger['events'])==2
        assert Counter(x['operation']+':'+x['phase'] for x in ledger['rows'])==ledger['callback_counts'] and ledger['paired_operations']==372
        for number,row in enumerate(ledger['rows'],1):
            cap=caps[row['name']];assert cap['capture_sequence']==cap['frame_sequence']==number
            assert cap['complete_value_digest']==row['value_digest'] and all(cap[k]==row[k] for k in ['operation','phase','scope'])
        typed=json.loads(z.read('originals/science/COMPLETE_TYPED_READBACK.json'))
        assert ledger['callback_counts']==typed['callback_counts']
        assert all({k:v for k,v in cap.items() if k not in ('array_records','byte_records')}==typed['captures'][name] for name,cap in caps.items())
        assert [e['tag'] for e in ledger['events']]==['hard_ndu_actual_counts','hard_ndu_complete_return_index']
        assert ledger['events'][1]['data']==ledger['rows'] and ledger['events'][0]['data']==json.loads(z.read('originals/science/ACTUAL_COUNTS.json'))
        gradients=json.loads(z.read('GRADIENT_WORDS.json'));kernel=json.loads(z.read('originals/science/KERNEL_SUMMARY.json'));gw={}
        for key,row in gradients['blocks'].items():
            original=z.read('gradient_originals/'+key+'.npy');body,values=npy_words(original)
            assert pin(original)==row['npy_original'] and pin(body)==row['raw_f64']
            assert [x.hex() for x in values]==row['word_hex']==kernel['parameter_bars'][key]['word_hex']
            assert body.hex()==kernel['parameter_bars'][key]['raw_le_hex'];gw[key]=values
        assert sum(map(len,gw.values()))==gradients['total_words']==72
        fd=json.loads(z.read('FD_SAVED_WORD_ARITHMETIC.json'))
        assert len(fd['rows'])==2 and fd['new_scientific_evaluations']==fd['new_gradient_computations']==0
        for j,row in enumerate(fd['rows']):
            s=row['saved'];contract=fd['fixed_contract'];exact_fd=(Fraction(s['plus_root'])-Fraction(s['minus_root']))/(2*Fraction(contract['step']))
            w=(Fraction(1),Fraction(-1,2),Fraction(-1,2))
            exact_dot=sum(Fraction(x)*a for x,a in zip(gw['actor_b'] if j==0 else gw['actor_w'][42:45],w))
            if j==1:exact_dot+=sum(Fraction(x)*(Fraction(1,64) if n%3==0 else Fraction(-1,128)) for n,x in enumerate(gw['actor_mass']))
            assert exact_fd==frac(row['exact_FD']) and exact_dot==frac(row['exact_gradient_dot'])
            err=abs(exact_fd-Fraction(s['analytic']));bound=Fraction(contract['absolute_tolerance'])+Fraction(contract['relative_tolerance'])*max(abs(exact_fd),abs(Fraction(s['analytic'])))
            assert err==frac(row['exact_saved_word_error']) and bound==frac(row['exact_saved_word_threshold']) and err<=bound
            assert abs(Fraction(s['analytic']))>=Fraction(contract['minimum_absolute_analytic_signal']) and s==kernel['FD'][j]
        result={'schema':'ndu.root-full-independent-delivery-review.v1','passed':True,'audit_job_id':job,
            'audit_normal_complete_durable_bytes':[990,0],'transport':pin(compressed),'whole_audit_archive':expected_zip,
            'all_members_read_to_eof_and_verified':59,'independent_saved_checks':4475,'source_AST_only':len(parsed),
            'complete_capture_identity_links':757,'original_normal_and_small_bytes_match':True,'original_G_failed_preserved':True,
            'gradient_NPY_originals_and_words_checked':72,'exact_saved_word_FD_checks':2,'new_scientific_or_target_calls':0,
            'all_72_coordinate_FD_claimed':False,'whole_IEEE_graph_bound_claimed':False,'full_original_science_archives_local':False,
            'full_original_science_archives_read_by_independent_ROG_audit':report['original_archives'],
            'readback_result':pin(z.read('READBACK_RESULT.json'))}
    (OUT/'ROOT_FULL_DELIVERY_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('passed','all_members_read_to_eof_and_verified','independent_saved_checks','gradient_NPY_originals_and_words_checked','exact_saved_word_FD_checks','new_scientific_or_target_calls')}))

if __name__=='__main__':main()
