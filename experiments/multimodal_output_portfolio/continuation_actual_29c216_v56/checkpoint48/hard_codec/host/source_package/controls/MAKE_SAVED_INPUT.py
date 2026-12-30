"""Publish one root-signed exact saved INPUT; only metadata and whole original bytes are read."""
import time
STARTED=time.monotonic()
import os
import signal
signal.signal(signal.SIGALRM,lambda *_:os._exit(124))
signal.setitimer(signal.ITIMER_REAL,max(.001,STARTED+180-time.monotonic()))
import argparse
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).absolute().parent.parent
sys.path[:0]=[str(HERE/'source'),str(HERE/'saved')]
import hc_common as H
import hcr_input


def main():
    budget=H.Budget(STARTED);out=store=wanted=before=zip_info=None;mfsha=None;primary=None;phase='metadata-bootstrap'
    state={'functional_attempts':0,'independent_attempts':0,'returned':False,
           'model_or_native_calls':0,'cloud_calls':0,'old_HOLD_reclassified':False}
    modules={'hc_common':'source/hc_common.py','hcr_input':'saved/hcr_input.py'}
    try:
        parser=argparse.ArgumentParser();parser.add_argument('--source-manifest-sha256',required=True)
        parser.add_argument('--input-sha256',required=True);a=parser.parse_args();mfsha=a.source_manifest_sha256
        H.need(HERE==H.SOURCE and Path.cwd()==H.ROOT and sys.flags.isolated==1 and sys.dont_write_bytecode,
               'Exact new isolated metadata path')
        wanted=H.limits(8<<20);out=H.ROOT/'metadata_saved_v1';H.mkdir(out)
        store=H.Store(out/'work',budget.check,4<<20,64)
        r=H.resources(wanted,32<<20,1024);store.json('RESOURCE_BEFORE.json',r);H.check_free(r)
        raw=sys.stdin.buffer.read((128<<10)+1)
        H.need(len(raw)<=128<<10 and sys.stdin.buffer.read(1)==b'' and H.pin(raw)['sha256']==a.input_sha256,
               'Complete root-signed input original stdin and SHA')
        store.keep('INPUT.json',raw,128<<10)
        phase='source-before';before=H.source_snapshot(budget.check,mfsha);store.json('SOURCE_BEFORE.json',before)
        source_zip,zip_info=H.source_archive(budget.check,before);store.keep('SOURCE_ORIGINALS.zip',source_zip,1<<20)
        mf_raw,_=H.read(H.SOURCE/'SOURCE_MANIFEST.json',128<<10,budget.check)
        store.keep('SOURCE_MANIFEST.original.json',mf_raw,128<<10)
        phase='whole-descriptor-validation';rows=hcr_input.validate(H.parse(raw),before['manifest'],H)
        index=[]
        for role,desc,cap in rows:
            body,tok=H.read(Path(desc['path']),cap,budget.check,{k:desc[k] for k in ('bytes','sha256')})
            index.append({'role':role,'original':desc,'token':tok,'whole_bytes_sha_eof_verified':True})
        for row in index:
            budget.check();H.need(H.token(os.lstat(row['original']['path']))==row['token'],'All descriptor originals stable')
        store.json('ORIGINAL_DESCRIPTOR_INDEX.json',index)
        store.json('RESULT.json',{'schema':H.PROFILE+'.saved-metadata-result','passed':True,
            'input':{'path':str(store.root/'INPUT.json'),**H.pin(raw)},'source_manifest':before['manifest'],
            'full_originals':len(index),'all_flags_from_root_original':True,
            'scientific_or_saved_checker_calls':0,'saved_result':None})
        state['returned']=True
    except BaseException as exc:
        primary=H.error(exc,phase)
    finally:
        H.finish(budget,store,out,wanted,mfsha,before,zip_info,modules,state,primary,5<<20,'saved-metadata')


if __name__=='__main__':
    main()
