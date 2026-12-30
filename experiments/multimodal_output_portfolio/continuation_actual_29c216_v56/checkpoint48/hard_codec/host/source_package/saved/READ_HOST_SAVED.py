"""Whole host originals plus unchanged independent arithmetic; no producer import or cloud call."""
import time
STARTED = time.monotonic()
import os
import signal
signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
signal.setitimer(signal.ITIMER_REAL, max(.001, STARTED+180-time.monotonic()))
import argparse
from pathlib import Path
import sys
import zipfile
sys.dont_write_bytecode = True
HERE = Path(__file__).absolute().parent.parent
sys.path[:0] = [str(HERE/'source'), str(HERE/'saved')]
import hc_common as H
import hcr_input
import hcr_lifecycle
import hcr_archive


class Cache:
    def __init__(self, store, check):
        self.store=store; self.check=check; self.originals={}; self.rows=[]
    def get(self, desc, cap):
        hcr_input.descriptor(desc,cap,H); path=desc['path']
        H.need(path not in self.originals, 'One explicit full read per original; no ambiguous repeated input')
        name='inputs/%03d.original'%len(self.rows)
        row={'source':desc,'cache_name':name,'whole_verified':False,'token':None}; self.rows.append(row)
        stream=self.store.stream(name,cap)
        raw,tok=H.read(Path(path),cap,self.check,{k:desc[k] for k in ('bytes','sha256')},stream.bytes)
        stream.close(); row['whole_verified']=True;row['token']=tok
        self.originals[path]=raw
        return raw
    def revisit(self):
        for row in self.rows:
            self.check(); H.need(row['whole_verified'] is True and H.token(os.lstat(row['source']['path']))==row['token'],
                'Every actual original stable through all saved checks')


def main():
    budget=H.Budget(STARTED);store=out=wanted=before=zip_info=None;manifest_sha=None
    phase='saved-bootstrap';primary=None;cache=None
    state={'functional_attempts':0,'independent_attempts':0,'independent_returned':False,'returned':False,
           'model_or_native_calls':0,'cloud_calls':0,'old_HOLD_reclassified':False}
    modules={'hc_common':'source/hc_common.py','hcr_input':'saved/hcr_input.py',
        'hcr_lifecycle':'saved/hcr_lifecycle.py','hcr_archive':'saved/hcr_archive.py',
        'cbr_main':'saved/cbr_main.py','cbr_atoms':'saved/cbr_atoms.py'}
    forbidden={'cb_producer','cb_fixture','codec_bounds'}
    try:
        p=argparse.ArgumentParser();p.add_argument('--source-manifest-sha256',required=True)
        p.add_argument('--input-sha256',required=True);a=p.parse_args();manifest_sha=a.source_manifest_sha256
        H.need(HERE==H.SOURCE and Path.cwd()==H.ROOT and sys.flags.isolated==1 and sys.dont_write_bytecode,
            'Exact independent isolated local reader')
        wanted=H.limits(40<<20);out=H.ROOT/'first_saved_v1';H.mkdir(out)
        store=H.Store(out/'work',budget.check,32<<20,384)
        r=H.resources(wanted,128<<20,2048);store.json('RESOURCE_BEFORE.json',r);H.check_free(r)
        phase='source-before';before=H.source_snapshot(budget.check,manifest_sha);store.json('SOURCE_BEFORE.json',before)
        source_zip,zip_info=H.source_archive(budget.check,before)
        store.keep('SOURCE_ORIGINALS.zip',source_zip,1<<20)
        mf_raw,_=H.read(H.SOURCE/'SOURCE_MANIFEST.json',128<<10,budget.check)
        store.keep('SOURCE_MANIFEST.original.json',mf_raw,128<<10)
        raw,tok=H.read(H.ROOT/'metadata_saved_v1/work/INPUT.json',128<<10,budget.check)
        store.keep('INPUT.original.json',raw,128<<10)
        H.need(H.pin(raw)['sha256']==a.input_sha256,'Whole root reviewed actual saved INPUT identity')
        value=H.parse(raw);hcr_input.validate(value,before['manifest'],H)
        cache=Cache(store,budget.check);phase='whole-original-archive'
        original_zip=cache.get(value['producer']['archive'],8<<20)
        bodies,member_rows=H.zip_members(original_zip,budget.check,zipfile.ZIP_STORED,7<<20,64,True)
        receipt_raw=cache.get(value['producer']['receipt'],128<<10);receipt=H.parse(receipt_raw)
        report_raw=cache.get(value['producer']['archive_report'],128<<10);report=H.parse(report_raw)
        H.need(receipt['schema']==H.PROFILE+'.functional-receipt' and receipt['passed'] is True
            and receipt['provider']=='heptaruntime-host' and receipt['host']=='rog'
            and receipt['source_manifest_sha256']==manifest_sha and receipt['complete_artifact_set'] is True
            and receipt['primary_error'] is None and receipt['preservation_errors']==[]
            and receipt['archive']==value['producer']['archive']
            and receipt['archive_report']==value['producer']['archive_report']
            and receipt['archive_members']==len(bodies) and receipt['root_actual_admission'] is None
            and receipt['cloud_attestation_claimed'] is False and receipt['old_HOLD_reclassified'] is False
            and receipt['automatic_retry'] is False and receipt['work_close_absolute']==[120,60,180],
            'Complete successful new local producer receipt and exact whole original pins')
        H.need(report['archive']==receipt['archive'] and report['archive_token']==cache.rows[0]['token'],
            'Report names this whole producer archive and the same actual current file token')
        phase='full-source-and-resource-joins'
        closure=hcr_archive.verify(bodies,member_rows,report,receipt,before,source_zip,budget.check,H)
        phase='actual-local-lifecycle'
        life={k:value['producer'][k] for k in ('normal','start','status','read_pages')}
        lifecycle=hcr_lifecycle.verify(life,receipt_raw,bodies['ROOT_REVIEW.original.json'],manifest_sha,cache.get,H)
        for name in ('RESOURCE_BEFORE.json','RESOURCE_AFTER.json'):
            r=H.parse(bodies[name])
            H.need(r['executable']==lifecycle['normal_executable']
                and r['orig_argv']==[lifecycle['normal_executable'],*lifecycle['normal_args']]
                and r['argv']==lifecycle['normal_args'][3:],
                'Both actual process command observations join the original H normal')
        phase='independent-saved-arithmetic'
        H.need(not forbidden.intersection(sys.modules),'No producer/reference/fixture imported by independent reader')
        originals=H.unchanged_inputs(budget.check)
        import cbr_main
        state['independent_attempts']=1
        saved,negative=cbr_main.inspect({n:bodies[n] for n in H.PRODUCER_CAPS},
            H.parse(originals['data/CASE_SPEC.json']),budget.check)
        state['independent_returned']=True
        H.need(H.encode(saved)==bodies['SAVED_CHECKS.json'] and H.encode(negative)==bodies['NEGATIVE_CHECKS.json']
            and saved['passed'] is True and saved['cases']==26 and saved['negatives']==16
            and negative['passed'] is True and len(negative['records'])==16,
            'Full independently obtained arithmetic/negative records equal the original saved records')
        H.need(not forbidden.intersection(sys.modules),'Independent saved checker never imported numerical producer')
        cache.revisit();H.need(H.token(os.lstat(H.ROOT/'metadata_saved_v1/work/INPUT.json'))==tok,'Saved INPUT unchanged')
        store.json('INPUT_READ_INDEX.json',cache.rows)
        result={'schema':H.PROFILE+'.saved-result','passed':True,'source_manifest':before['manifest'],
            'producer_archive':value['producer']['archive'],'whole_archive':closure,'lifecycle':lifecycle,
            'independent_arithmetic':saved,'all16_negative_records':negative,
            'original_math_source_unchanged':True,'producer_reexecution':0,'models_native_H_cloud_calls':0,
            'same_independent_checker_reused_not_a_third_method':True,'old_HOLD_reclassified':False,
            'root_actual_admission':None}
        store.json('RESULT.json',result,4<<20);budget.check();state['returned']=True;phase='saved-complete'
    except BaseException as exc:
        primary=H.error(exc,phase)
        if cache is not None and store is not None:
            try:
                store.json('INPUT_READ_PREFIX.json',cache.rows)
            except BaseException as exc:
                state['input_prefix_preservation_error']=H.error(exc,'save-input-read-prefix')
    finally:
        H.finish(budget,store,out,wanted,manifest_sha,before,zip_info,modules,state,primary,36<<20,'saved')


if __name__=='__main__':
    main()
