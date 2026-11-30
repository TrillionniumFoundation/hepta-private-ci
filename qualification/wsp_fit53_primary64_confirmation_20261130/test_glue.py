"""Three new glue controls. Synthetic metadata and one manufactured3-state world."""
import copy
import io
import json
from pathlib import Path
import resource
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT),str(ROOT/'reference')]
import primary_inputs as I
import draw_schedule as D
import controller as C
import retained_world as W
import retained_batch as R
import fixture_four_arm as F

RECORDS=[]


def legacy(files):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_STORED) as z:
        for n,b in files.items():z.writestr(n,b)
        z.writestr('ARTIFACT_MEMBERS.json',C.canonical(dict(members=[dict(path=n,**C.pin(b)) for n,b in files.items()],unconfirmed_directories_excluded=[])))
    return buffer.getvalue()


def old_fixture():
    h=sorted(D.P.digest(('old'+str(i)).encode()) for i in range(4276));hraw=C.canonical(h)
    old_entropy=b''.join(i.to_bytes(32,'little') for i in range(2048));rows=[]
    for i in range(2048):
        public=dict(x='prior'+str(i));fp=D.P.digest(D.P.canonical(public))
        rows.append(dict(ordinal=i,seed_offset=i*32,seed_sha256=D.P.digest(old_entropy[i*32:(i+1)*32]),public=public,fingerprint=fp))
    table=C.canonical(dict(history_count=4276,history_sha256=D.P.digest(hraw),schedule_fields=['x'],cases=rows,entropy_sha256=D.P.digest(old_entropy)))
    p=dict(old_history=C.pin(hraw),old_worlds=C.pin(table),schedule_fields=['x'],semantic_sources={},
        method_protocol_sha256='1'*64,source_files={},cohort_seal=dict(bytes=0,sha256='2'*64))
    raw=dict(old_cohort_archive=legacy({'HISTORY_UNION.json':hraw}),old_draw_archive=legacy({'WORLDS_FROZEN.json':table,'ENTROPY.bin':old_entropy}),
        original_protocol=C.canonical(dict(schedule_fields=['x'],semantic_sources={})),cohort_archive=b'fixture')
    return raw,p


class GlueControls(unittest.TestCase):
    def test_once_only_draw_complete128_and_collision_prefix(self):
        raw,p=old_fixture();verified={};h=D.history(raw,p,verified,lambda:None)
        self.assertEqual(len(h),6324)
        entropy=b''.join((100000+i).to_bytes(32,'little') for i in range(8192))
        def rows(seeds,fit,domain,batch,fields,work,budget):
            return [dict(index=i,ordinal=batch*64+i,fit=fit,domain=domain,seed_offset=(batch*64+i)*32,
                seed_sha256=D.P.digest(seeds[i*32:(i+1)*32]),public=dict(x='new'+str(batch*64+i)),
                fingerprint=D.P.digest(D.P.canonical(dict(x='new'+str(batch*64+i))))) for i in range(64)]
        for value,successful in ((entropy,True),(b'\0'*262144,False)):
            saved={};work={};events=[]
            def write(name,b):
                self.assertNotIn(name,saved);saved[name]=b;events.append(name);return C.pin(b)
            def record(name,v):return write(name,C.canonical(v))
            def get_entropy(size):
                self.assertEqual(size,262144);self.assertIn('DRAW_INTENT.json',saved);return value
            with patch.object(D.I,'cohort',return_value=({},{})),patch.object(D.S,'partition_rows',rows),patch.object(D.os,'urandom',side_effect=get_entropy) as random:
                if successful:
                    result=D.prepare(raw,p,work,lambda:None,write,record)
                    self.assertEqual(result['worlds'],8192)
                    self.assertEqual(len(json.loads(saved['DRAW_SEAL.json'])['partitions']),128)
                    self.assertEqual(len(json.loads(saved['WORLDS_FROZEN.json'])['cases']),8192)
                else:
                    with self.assertRaisesRegex(ValueError,'seed collision'):D.prepare(raw,p,work,lambda:None,write,record)
                    self.assertNotIn('DRAW_SEAL.json',saved)
                    self.assertIn('ENTROPY.bin',saved)
                self.assertEqual(random.call_count,1)
            RECORDS.append(dict(control='manufactured_once_draw',successful=successful,work=work,
                entropy_provider='deterministic manufactured bytes; no real OS entropy',saved_files=len(saved)))

    def test_original_four_arm_world_readback_and_corruption(self):
        initial=dict(F.VG.WORK);F.VG.WORK.update({k:0 for k in F.VG.WORK})
        work={};read_work={}
        try:
            _,_,heads,pins,base=F.fixture();seeds,part,_=F.partition()
            row=F.S.partition_rows(seeds,53,'IID',0,F.S.SCHEDULE_FIELDS,{},lambda:None)[0]
            def built(ctx,public,model,cap,budget):
                F.VG.WORK['own_graphs']+=1;F.VG.WORK['own_optimal_DPs']+=1
                return F.fixture(public)[0]
            with tempfile.TemporaryDirectory() as d,patch.object(F.S,'replay_partition',return_value=[row]),patch.object(F.VG,'build',built):
                path=Path(d)/'retained'
                # Exactly one manufactured world; the existing64 completion gate correctly refuses it.
                with self.assertRaisesRegex(ArithmeticError,'original call count'):
                    F.B.run_batch(path,seeds,part,F.S.SCHEDULE_FIELDS,base,heads,pins,20000,F.context(),F.VG,F.E,F.DC,work)
                manifest=json.loads((path/'MANIFEST.json').read_bytes());item=manifest['worlds'][0]
                data=(path/item['group']).read_bytes();_,raw_world=F.G.decode(data[item['start']:item['end']],{},lambda:None)
                result=W.verify_world(raw_world,row,pins,read_work)
                self.assertEqual(set(result['utility_f64_le_hex']),set(F.P.ARMS))
                self.assertEqual(set(result['differences_f64_le_hex']),set((*F.P.ARMS[1:],'EDIT_MINUS_DAMPED')))
                bad=bytearray(raw_world);bad[-1]^=1
                with self.assertRaises(ValueError):W.verify_world(bytes(bad),row,pins,{})
            self.assertEqual(read_work['retained_arm_checks_completed'],4)
            self.assertEqual(F.VG.WORK['readout_forward_calls'],4)
            self.assertEqual(F.VG.WORK['complete_policy_DPs'],4)
            RECORDS.append(dict(control='new_reader_one_manufactured_world',original_counters=dict(F.VG.WORK),work=work,readback_work=read_work))
        finally:F.VG.WORK.clear();F.VG.WORK.update(initial)

    def test_failed_owner_before_archive_or_world_and_source_binding(self):
        with tempfile.TemporaryDirectory() as d:
            job=Path(d);(job/'owner').mkdir();(job/'source').mkdir()
            protocol=C.canonical(dict(mode='BATCH'));(job/'source/PROTOCOL.json').write_bytes(protocol)
            request=C.canonical(dict(source_root=str(job/'source'),protocol_sha256=C.pin(protocol)['sha256']))
            (job/'REQUEST.json').write_bytes(request)
            process=dict(child_exit_code=1,child_reaped=True,all_children_absent_echild=True,
                cleanup_certain=True,scientific_cost_complete=True,unexpected_descendants=False,timed_out=False)
            C.record(job/'owner/OWNED_FINAL.json',dict(terminal='FAILED',request_sha256=C.pin(request)['sha256'],
                protocol_sha256=C.pin(protocol)['sha256'],scientific_complete=False,process=process))
            C.record(job/'OUTER_EXIT.json',dict(request_sha256=C.pin(request)['sha256'],exit_code=1,signal=None,
                reaped=True,waited_cpu_seconds=.01,wall_seconds=.02))
            with patch.object(R.zipfile,'ZipFile',side_effect=AssertionError('archive consumer called')):
                with self.assertRaisesRegex(ValueError,'owner'):C.qualified(job)
                with self.assertRaisesRegex(ValueError,'owner'):R.verify(job,{},lambda:None,dict(verified_files=[],verified_worlds=[]))
            file=job/'source/pinned.py';file.write_bytes(b'original')
            C.source_check(job/'source',{'pinned.py':C.pin(b'original')})
            file.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'source changed'):C.source_check(job/'source',{'pinned.py':C.pin(b'original')})
        RECORDS.append(dict(control='failed_external_owner_before_archive',model_calls=0,DP_calls=0))

    def test_preentropy128_plan_and_only_acknowledged_duplicate_release(self):
        with tempfile.TemporaryDirectory() as d:
            temp=Path(d);source=temp/'code';source.mkdir();(source/'run.py').write_bytes(b'pass\n')
            original=temp/'original';original.write_bytes(b'private fixture original')
            cfg={k:str(original) for k in ('cohort_archive','original_protocol','numeric_reader')}
            method=dict(status='FROZEN_BEFORE_UNIQUE_ENTROPY',study_identity='MANUFACTURED',run_defaults={},
                source_files={'run.py':C.pin(b'pass\n')},draw_input_pins={k:C.pin(original.read_bytes()) for k in cfg})
            C.record(temp/'METHOD.json',method);C.record(temp/'CONFIG.json',cfg)
            root=temp/'study';C.prepare(source,temp/'METHOD.json',temp/'CONFIG.json',root)
            self.assertEqual(len(C.read(root/'PRE_ENTROPY_REQUESTS.json')['jobs']),128)
            self.assertEqual(C.read(root/'PRE_ENTROPY_SEAL.json')['entropy_calls'],0)
            job=root/'batches/000';(job/'owner/science').mkdir(parents=True)
            data=C.canonical(dict(status='COMPLETE'));(job/'owner/science/RESULT.json').write_bytes(data)
            payload=b'manufactured payload';(job/'owner/science/payload.bin').write_bytes(payload)
            files={'RESULT.json':C.pin(data),'payload.bin':C.pin(payload)}
            with zipfile.ZipFile(job/'owner/RESULTS.zip','w') as z:
                z.writestr('RESULT.json',data);z.writestr('payload.bin',payload);z.writestr('ARTIFACT_MEMBERS.json',C.canonical(files))
            request=C.canonical(dict(schema='manufactured'));(job/'REQUEST.json').write_bytes(request)
            request_sha=C.pin(request)['sha256'];archive_pin=C.pin((job/'owner/RESULTS.zip').read_bytes())
            q=dict(child_exit_code=0,child_reaped=True,all_children_absent_echild=True,cleanup_certain=True,
                scientific_cost_complete=True,unexpected_descendants=False,timed_out=False)
            C.record(job/'owner/OWNED_FINAL.json',dict(terminal='SUCCEEDED',request_sha256=request_sha,
                scientific_complete=True,process=q,protocol_sha256='3'*64,archive=archive_pin))
            # qualified() extracts the source protocol commitment from the request.
            request=C.canonical(dict(schema='manufactured',protocol_sha256='3'*64));(job/'REQUEST.json').write_bytes(request)
            final=C.read(job/'owner/OWNED_FINAL.json');final['request_sha256']=C.pin(request)['sha256']
            (job/'owner/OWNED_FINAL.json').write_bytes(C.canonical(final));request_sha=final['request_sha256']
            ext=dict(request_sha256=request_sha,exit_code=0,signal=None,reaped=True,waited_cpu_seconds=.01,wall_seconds=.02)
            C.record(job/'OUTER_EXIT.json',ext);C.record(job/'READBACK_EXIT.json',ext)
            C.record(job/'READBACK.json',dict(status='COMPLETE',manufactured=True))
            package=root/'ORIGINAL_batches_000.zip';package.write_bytes(b'manufactured complete package')
            C.record(job/'PACKAGE.json',dict(path=str(package),package=C.pin(package.read_bytes())))
            with self.assertRaises(FileNotFoundError):C.release_duplicates(root,'batches/000')
            self.assertTrue((job/'owner/science/payload.bin').exists())
            reply=temp/'FAKE_LIBRARY_REPLY.json'
            C.record(reply,dict(operation='create_library_file',status='succeeded',file_size_bytes=package.stat().st_size,
                library_file_id='libfile_MANUFACTURED_NOT_AUTHORITY',file_id='file_MANUFACTURED',current_version_number=0))
            C.acknowledge(root,'batches/000',reply)
            (job/'owner/science/payload.bin').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'original payload'):C.release_duplicates(root,'batches/000')
            self.assertTrue((job/'owner/science/RESULT.json').exists())
            (job/'owner/science/payload.bin').write_bytes(payload)
            C.release_duplicates(root,'batches/000')
            self.assertFalse((job/'owner/science').exists());self.assertFalse(package.exists())
            self.assertEqual(original.read_bytes(),b'private fixture original')
            self.assertTrue((job/'READBACK.json').exists());self.assertTrue((job/'owner/OWNED_FINAL.json').exists())
            self.assertEqual(C.saved(job)['status'],'SAVED')
        RECORDS.append(dict(control='preentropy_plan_and_duplicate_release',fake_library_reply_only=True,
            provider_calls=0,real_entropy_calls=0,original_science_files_deleted=0))


if __name__=='__main__':
    started=time.monotonic();result=unittest.main(verbosity=2,exit=False).result
    print(json.dumps(dict(schema='hepta-fit53-primary64-glue-controls-v1',successful=result.wasSuccessful(),
        tests_run=result.testsRun,observations=RECORDS,self_cpu_cumulative_seconds=time.process_time(),
        wall_tests_seconds=time.monotonic()-started,real_entropy_calls=0,private_model_calls=0,provider_calls=0),sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
