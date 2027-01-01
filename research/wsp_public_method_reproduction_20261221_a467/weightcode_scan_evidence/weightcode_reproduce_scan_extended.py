#!/usr/bin/env python3
"""Replay the unchanged WeightCode SCAN program with an explicit CPU budget.

This replays a published program, not a new LLM-synthesis trial. Every upstream
source file is rechecked against GitHub's pinned tree. The extra launcher counts
forward calls without changing the weight program, forward code, or arrays.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import sys
import time
import traceback


def json_write(path,value):
    def encode(obj):
        if hasattr(obj,'tolist'):
            return obj.tolist()
        raise TypeError(type(obj).__name__)
    path.write_text(json.dumps(value,indent=2,sort_keys=True,default=encode)+'\n')


def source_copy(source,dest,manifest):
    records=[]
    dest.mkdir()
    for item in manifest['files']:
        rel=Path(item['path'])
        if rel.is_absolute() or '..' in rel.parts:
            raise ValueError('Invalid manifest path')
        raw=(source/rel).read_bytes()
        actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        if actual!=item['sha']:
            raise ValueError(f'Source blob mismatch: {rel}: {actual} != {item["sha"]}')
        target=dest/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
        records.append({'path':str(rel),'git_blob_sha1':actual,'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)})
    return records


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source-root',type=Path,required=True)
    ap.add_argument('--assets-root',type=Path,required=True)
    ap.add_argument('--manifest',type=Path,required=True)
    ap.add_argument('--profile-wrapper',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--program-wall-seconds',type=float,default=1800)
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    started=time.time()
    intent={'status':'started','upstream_unchanged':True,'program_unchanged':True,
            'forward_unchanged':True,'llm_calls':0,'program_wall_seconds':args.program_wall_seconds,
            'threads':1,'prior_result':'Original 300-second replay timed out; this attempt extends wall limit.',
            'argv':sys.argv,'python':sys.version,'platform':platform.platform(),'started_unix':started}
    json_write(args.out/'intent.json',intent)
    calls=[]
    phase='setup'
    def profile(frame,event,arg):
        code=frame.f_code
        if event=='call' and code.co_name in ('forward','_forward_chunk') and code.co_filename.endswith('/forward.py'):
            x=frame.f_locals.get('x')
            calls.append({'phase':phase,'function':code.co_name,'shape':list(x.shape),'at_seconds':time.time()-started})
    try:
        manifest=json.loads(args.manifest.read_text())
        if manifest['commit']!='297c24db4b63c09a78d3552ac5f90865eaf95c9a':
            raise ValueError('Unexpected source commit')
        source=args.out/'upstream'
        records=source_copy(args.source_root,source,manifest)
        json_write(args.out/'source_identity.json',{'repository':manifest['repository'],'commit':manifest['commit'],'files':records})
        downloads=args.out/'downloads'
        shutil.copytree(args.assets_root,downloads,ignore=shutil.ignore_patterns('__pycache__'))
        for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'):
            os.environ[key]='1'
        sys.path.insert(0,str(source))
        import numpy as np
        from weightcode.examples import scan as S
        from weightcode.examples.replay import replay_session,recorded_experience_sha256
        from weightcode.baselines.instance_io import load_instance
        from weightcode.harness.seqskill import scan_experience
        from weightcode.sandbox.program import UnisolatedRunner
        from weightcode.evalkit import scanskill as K
        from weightcode.common.identity import save_params

        sys.setprofile(profile)
        instance=load_instance(downloads/'hf'/'weights'/'instances'/S.INSTANCE_ID)
        new,old=S.test_rows(downloads/'scan',instance.private)
        session_dir=downloads/'hf'/'records'/'sessions'/S.SESSION_ID
        phase='experience_rebuild'
        experience=scan_experience(instance)
        if experience[1]['content_sha256']!=recorded_experience_sha256(session_dir):
            raise ValueError('Experience mismatch')
        profiler=args.out/'profile_wrapper.py'
        shutil.copyfile(args.profile_wrapper,profiler)
        launcher=args.out/'profiled-python'
        launcher.write_text('#!/bin/sh\nexec '+shlex.quote(sys.executable)+' -I -u '+shlex.quote(str(profiler))+' "$@"\n')
        launcher.chmod(0o700)
        runner=UnisolatedRunner(python=launcher,memory_bytes=8*2**30,threads=1)
        ready={'source_commit':manifest['commit'],'numpy_version':np.__version__,
               'base_params_sha256':instance.params_sha256,'program_sha256':S.PROGRAM_SHA256,
               'expected_child_sha256':S.CHILD_SHA256,'test_sha256':S.TEST_SHA256,
               'experience_sha256':experience[1]['content_sha256'],
               'test_new':S.N_TEST_NEW,'test_old':S.N_TEST_OLD,'runner':runner.as_dict()}
        json_write(args.out/'ready.json',ready)
        print(json.dumps({'phase':'replay_started',**ready}),flush=True)
        phase='replay'
        t0=time.monotonic()
        replay=replay_session(instance,session_dir,S.PROGRAM_SHA256,S.CHILD_SHA256,runner,args.out/'replay',experience=experience,wall_s=args.program_wall_seconds)
        replay_seconds=time.monotonic()-t0
        json_write(args.out/'replay_result.json',{'elapsed_seconds':replay_seconds,**replay.record})
        save_params(args.out/'reproduced_model.npz',replay.child)
        print(json.dumps({'phase':'replay_completed','seconds':replay_seconds,'exact':replay.exact,'child_sha256':replay.child_sha256,'n_changed':replay.n_changed}),flush=True)
        phase='heldout'
        t1=time.monotonic()
        readout=K.scan_readout_arrays(new,old,instance.forward,instance.params,replay.child,K.EVALUATION_BATCH)
        readout_seconds=time.monotonic()-t1
        json_write(args.out/'heldout_readout.json',readout)
        summary={'status':'complete','method':'published program replay with extended wall limit',**ready,
                 'program_wall_seconds':args.program_wall_seconds,'replay':replay.record,
                 'replay_seconds':replay_seconds,'heldout_seconds':readout_seconds,
                 'wall_seconds':time.time()-started,'llm_calls':0,
                 'new':{k:readout['new'][k] for k in ('n','em_base','em_child','fixed','broken')},
                 'old':{k:readout['old'][k] for k in ('n','em_base','em_child','fixed','broken')},
                 'gain_points':readout['gain_points'],'clean_points':readout['clean_points'],'paper':S.PAPER,
                 'matches_paper':bool(replay.exact and abs(readout['gain_points']-S.PAPER['gain_points'])<1e-9 and abs(readout['clean_points']-S.PAPER['clean_points'])<1e-9)}
        json_write(args.out/'result.json',summary)
        print(json.dumps(summary),flush=True)
        return 0 if summary['matches_paper'] else 2
    except BaseException as exc:
        failure={'status':'failed','type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc(),'wall_seconds':time.time()-started}
        json_write(args.out/'failure.json',failure)
        print(json.dumps(failure),flush=True)
        return 1
    finally:
        sys.setprofile(None)
        json_write(args.out/'parent_forward_counts.json',{'calls':calls,'wall_seconds':time.time()-started})


if __name__=='__main__':
    raise SystemExit(main())
