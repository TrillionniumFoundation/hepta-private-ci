import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True

def load(name):
    spec = importlib.util.spec_from_file_location('retention_' + name, ROOT / 'candidate' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

STAGE = load('RUN_STAGE')
PIPE = load('SCIENCE_PIPELINE')

class MarkerError(Exception):
    pass

class Stream:
    def __init__(self, *, read_error=None, close_error=None, flush_error=None):
        self.read_error = read_error
        self.close_error = close_error
        self.flush_error = flush_error
        self.events = []
    def read(self, size):
        self.events.append('read')
        if self.read_error:
            raise self.read_error
        return b''
    def flush(self):
        self.events.append('flush')
        if self.flush_error:
            raise self.flush_error
    def fileno(self):
        return 51
    def close(self):
        self.events.append('close')
        if self.close_error:
            raise self.close_error

class Output:
    def __init__(self, stream=None, error=None):
        self.stream = stream or Stream()
        self.error = error
    def open(self, mode):
        if self.error:
            raise self.error
        return self.stream
    def stat(self):
        return type('Stat', (), {'st_size': 0})()
    def __str__(self):
        return 'mock-output'

class FakePath:
    """No filesystem access: only the early pipeline-failure branch is exercised."""
    def __init__(self, value):
        self.value = str(value)
    def __truediv__(self, other):
        return FakePath(self.value + '/' + str(other))
    def __eq__(self, other):
        return isinstance(other, FakePath) and self.value == other.value
    def __str__(self):
        return self.value
    def mkdir(self, **kwargs):
        return None

class RetentionTests(unittest.TestCase):
    def short_write(self, module):
        errors = module.ErrorState(); observed = []
        def write(fd, data):
            count = min(2, len(data)); observed.append(bytes(data[:count])); return count
        with mock.patch.object(module.os, 'open', return_value=51), mock.patch.object(module.os, 'write', side_effect=write), mock.patch.object(module.os, 'fsync') as sync, mock.patch.object(module.os, 'close') as close:
            row = module.write_bytes(Path('mock'), b'abcdef', errors)
        self.assertEqual(b''.join(observed), b'abcdef')
        self.assertEqual(row, {'path':'mock','requested_bytes':6,'written_bytes':6,'opened':True,'fsynced':True,'closed':True,'complete':True})
        self.assertIsNone(errors.first);sync.assert_called_once_with(51);close.assert_called_once_with(51)

    def test_stage_short_writes(self):
        self.short_write(STAGE)

    def test_pipeline_short_writes(self):
        self.short_write(PIPE)

    def test_zero_write_refused(self):
        errors=STAGE.ErrorState()
        with mock.patch.object(STAGE.os,'open',return_value=51),mock.patch.object(STAGE.os,'write',return_value=0) as write,mock.patch.object(STAGE.os,'fsync') as sync,mock.patch.object(STAGE.os,'close') as close:
            with self.assertRaises(OSError) as caught:STAGE.write_bytes(Path('mock'),b'abc',errors)
        self.assertIs(errors.first,caught.exception);self.assertEqual(errors.writes[0]['written_bytes'],0)
        self.assertFalse(errors.writes[0]['complete']);write.assert_called_once();sync.assert_not_called();close.assert_called_once()

    def test_oversized_write_refused(self):
        errors=STAGE.ErrorState()
        with mock.patch.object(STAGE.os,'open',return_value=51),mock.patch.object(STAGE.os,'write',return_value=4),mock.patch.object(STAGE.os,'close') as close:
            with self.assertRaises(OSError):STAGE.write_bytes(Path('mock'),b'abc',errors)
        self.assertEqual(errors.writes[0]['written_bytes'],0);close.assert_called_once()

    def test_write_then_close_fault_keeps_primary(self):
        errors=STAGE.ErrorState();primary=MarkerError('write');secondary=MarkerError('close')
        with mock.patch.object(STAGE.os,'open',return_value=51),mock.patch.object(STAGE.os,'write',side_effect=[1,primary]),mock.patch.object(STAGE.os,'close',side_effect=secondary) as close:
            with self.assertRaises(MarkerError) as caught:STAGE.write_bytes(Path('mock'),b'abc',errors)
        self.assertIs(caught.exception,primary);self.assertIs(errors.first,primary)
        self.assertEqual(errors.writes[0]['written_bytes'],1);self.assertFalse(errors.writes[0]['closed'])
        self.assertEqual([x['object_id'] for x in errors.late_errors],[id(secondary)]);close.assert_called_once()

    def test_fsync_then_close_fault_keeps_primary(self):
        errors=PIPE.ErrorState();primary=MarkerError('fsync');secondary=MarkerError('close')
        with mock.patch.object(PIPE.os,'open',return_value=51),mock.patch.object(PIPE.os,'write',return_value=3),mock.patch.object(PIPE.os,'fsync',side_effect=primary),mock.patch.object(PIPE.os,'close',side_effect=secondary):
            with self.assertRaises(MarkerError) as caught:PIPE.write_bytes(Path('mock'),b'abc',errors)
        self.assertIs(caught.exception,primary);self.assertFalse(errors.writes[0]['complete'])
        self.assertEqual([x['object_id'] for x in errors.late_errors],[id(secondary)])

    def test_open_fault_does_not_close_an_unowned_fd(self):
        errors=STAGE.ErrorState();primary=MarkerError('open')
        with mock.patch.object(STAGE.os,'open',side_effect=primary),mock.patch.object(STAGE.os,'close') as close:
            with self.assertRaises(MarkerError) as caught:STAGE.write_bytes(Path('mock'),b'abc',errors)
        self.assertIs(caught.exception,primary);close.assert_not_called()

    def test_read_then_close_fault_keeps_primary(self):
        errors=PIPE.ErrorState();primary=MarkerError('read');secondary=MarkerError('read-close');stream=Stream(read_error=primary,close_error=secondary)
        with self.assertRaises(MarkerError) as caught:PIPE.file_identity(Output(stream),errors)
        self.assertIs(caught.exception,primary);self.assertEqual(stream.events,['read','close'])
        self.assertEqual([x['object_id'] for x in errors.late_errors],[id(secondary)])

    def test_config_read_close_fault_keeps_first_read_error(self):
        errors=PIPE.ErrorState();primary=MarkerError('config-read');secondary=MarkerError('config-close')
        with self.assertRaises(MarkerError) as caught:PIPE.read_file_bytes(Output(Stream(read_error=primary,close_error=secondary)),errors)
        self.assertIs(caught.exception,primary);self.assertEqual([x['object_id'] for x in errors.late_errors],[id(secondary)])

    def test_expected_proc_missing_does_not_poison_success(self):
        errors=STAGE.ErrorState();missing=FileNotFoundError('vanished')
        with self.assertRaises(FileNotFoundError) as caught:STAGE.read_file_bytes(Output(error=missing),errors,missing_ok=True)
        self.assertIs(caught.exception,missing);self.assertIsNone(errors.first)

    def test_timeout_unexpected_retention_error_keeps_original(self):
        errors=PIPE.ErrorState();record={};primary=subprocess.TimeoutExpired(['fake'],165,output=b'a',stderr=b'b');secondary=MarkerError('retention')
        with mock.patch.object(PIPE.subprocess,'run',side_effect=primary),mock.patch.object(PIPE,'retain_captured',side_effect=secondary):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:PIPE.capture_wrapper(['fake'],{},Path('mock'),errors,record)
        self.assertIs(caught.exception,primary);self.assertEqual([x['object_id'] for x in errors.late_errors],[id(secondary)])

    def test_close_only_fault_is_primary(self):
        errors=PIPE.ErrorState();primary=MarkerError('close');stream=Stream(close_error=primary)
        with self.assertRaises(MarkerError) as caught:PIPE.file_identity(Output(stream),errors)
        self.assertIs(caught.exception,primary);self.assertEqual(errors.late_errors,[])

    def test_cleanup_signal_failure_does_not_skip_wait_or_observation(self):
        errors=STAGE.ErrorState();primary=MarkerError('signal');process=mock.Mock(pid=9123456);process.wait.return_value=0
        with mock.patch.object(STAGE.os,'killpg',side_effect=primary),mock.patch.object(STAGE,'live_owned_group',return_value=[]) as live:
            state=STAGE.cleanup_owned(process,errors)
        self.assertIs(errors.first,primary);process.wait.assert_called_once_with(timeout=5);live.assert_called_once_with(process.pid,errors)
        self.assertFalse(state['complete']);self.assertFalse(state['performed_before_artifact_reads'])

    def test_cleanup_wait_failure_still_checks_group(self):
        errors=STAGE.ErrorState();primary=MarkerError('wait');process=mock.Mock(pid=9123456);process.wait.side_effect=primary
        with mock.patch.object(STAGE.os,'killpg'),mock.patch.object(STAGE,'live_owned_group',return_value=[]) as live:
            state=STAGE.cleanup_owned(process,errors)
        self.assertIs(errors.first,primary);live.assert_called_once();self.assertNotIn('leader_exit_code',state);self.assertFalse(state['complete'])

    def test_cleanup_unknown_descendants_not_complete(self):
        errors=STAGE.ErrorState();primary=MarkerError('observation');process=mock.Mock(pid=9123456);process.wait.return_value=0
        with mock.patch.object(STAGE.os,'killpg'),mock.patch.object(STAGE,'live_owned_group',side_effect=primary):
            state=STAGE.cleanup_owned(process,errors)
        self.assertIs(errors.first,primary);self.assertIsNone(state['live_descendants_after']);self.assertFalse(state['complete'])

    def test_wait_timeout_survives_all_cleanup_faults(self):
        errors=STAGE.ErrorState();primary=subprocess.TimeoutExpired(['fake'],1)
        faults=[MarkerError(x) for x in ['signal','reap','observation','stdout-close','stderr-close']]
        process=mock.Mock(pid=9123456);process.wait.side_effect=[primary,faults[1]]
        a=Stream(close_error=faults[3]);b=Stream(close_error=faults[4])
        with mock.patch.object(STAGE.subprocess,'Popen',return_value=process),mock.patch.object(STAGE.os,'killpg',side_effect=faults[0]),mock.patch.object(STAGE,'live_owned_group',side_effect=faults[2]),mock.patch.object(STAGE.os,'fsync'):
            state=STAGE.run_owned(['fake'],Path('cwd'),{},1,Output(a),Output(b),lambda:None,errors)
        self.assertIs(errors.first,primary);self.assertTrue(state['timed_out']);self.assertEqual(state['exit_code'],124)
        self.assertEqual([x['object_id'] for x in errors.late_errors],[id(x) for x in faults])
        self.assertEqual(a.events,['flush','close']);self.assertEqual(b.events,['flush','close'])
        with self.assertRaises(subprocess.TimeoutExpired) as caught:errors.raise_first()
        self.assertIs(caught.exception,primary);self.assertFalse(state['owned_group_cleanup']['complete'])

    def test_second_log_open_failure_closes_first_without_launch(self):
        errors=STAGE.ErrorState();primary=MarkerError('second-open');a=Stream()
        with mock.patch.object(STAGE.subprocess,'Popen') as launch,mock.patch.object(STAGE.os,'fsync'):
            state=STAGE.run_owned(['fake'],Path('cwd'),{},1,Output(a),Output(error=primary),lambda:None,errors)
        launch.assert_not_called();self.assertIs(errors.first,primary);self.assertEqual(a.events,['flush','close']);self.assertFalse(state['launch_attempted'])

    def test_failed_launch_without_identity_keeps_cleanup_unknown(self):
        errors=STAGE.ErrorState();primary=MarkerError('Popen')
        with mock.patch.object(STAGE.subprocess,'Popen',side_effect=primary),mock.patch.object(STAGE.os,'fsync'),mock.patch.object(STAGE.os,'killpg') as signal:
            state=STAGE.run_owned(['fake'],Path('cwd'),{},1,Output(),Output(),lambda:None,errors)
        self.assertIs(errors.first,primary);self.assertTrue(state['launch_attempted']);self.assertFalse(state['process_started'])
        self.assertFalse(state['owned_group_cleanup']['complete']);signal.assert_not_called()

    def test_successful_owned_cleanup(self):
        errors=STAGE.ErrorState();process=mock.Mock(pid=9123456);process.wait.return_value=0
        with mock.patch.object(STAGE.subprocess,'Popen',return_value=process),mock.patch.object(STAGE.os,'killpg',side_effect=ProcessLookupError()),mock.patch.object(STAGE,'live_owned_group',return_value=[]),mock.patch.object(STAGE.os,'fsync'):
            state=STAGE.run_owned(['fake'],Path('cwd'),{},1,Output(),Output(),lambda:None,errors)
        self.assertIsNone(errors.first);self.assertTrue(state['owned_group_cleanup']['complete']);self.assertTrue(all(x['complete'] for x in state['stream_cleanup'].values()))

    def test_timeout_two_binary_prefixes_retained(self):
        errors=PIPE.ErrorState();record={};primary=subprocess.TimeoutExpired(['fake'],165,output=b'out\xff',stderr=b'err\x00')
        with tempfile.TemporaryDirectory() as d, mock.patch.object(PIPE.subprocess,'run',side_effect=primary):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:PIPE.capture_wrapper(['fake'],{},Path(d),errors,record)
            self.assertEqual((Path(d)/'stage-wrapper.stdout.log').read_bytes(),b'out\xff');self.assertEqual((Path(d)/'stage-wrapper.stderr.log').read_bytes(),b'err\x00')
        self.assertIs(caught.exception,primary);self.assertIs(errors.first,primary)
        self.assertTrue(all(x['partial'] and not x['EOF_confirmed'] and x['write_complete'] for x in record['stage_wrapper_capture'].values()))

    def test_timeout_none_is_not_empty_observed_stream(self):
        errors=PIPE.ErrorState();record={};primary=subprocess.TimeoutExpired(['fake'],165,output=None,stderr=b'')
        with tempfile.TemporaryDirectory() as d,mock.patch.object(PIPE.subprocess,'run',side_effect=primary):
            with self.assertRaises(subprocess.TimeoutExpired):PIPE.capture_wrapper(['fake'],{},Path(d),errors,record)
            self.assertFalse((Path(d)/'stage-wrapper.stdout.log').exists());self.assertEqual((Path(d)/'stage-wrapper.stderr.log').read_bytes(),b'')
        self.assertFalse(record['stage_wrapper_capture']['stdout']['observed']);self.assertTrue(record['stage_wrapper_capture']['stderr']['observed'])

    def test_timeout_both_stream_writes_fail_original_survives(self):
        errors=PIPE.ErrorState();record={};primary=subprocess.TimeoutExpired(['fake'],165,output=b'out',stderr=b'err');faults=[MarkerError('out-write'),MarkerError('err-write')]
        with mock.patch.object(PIPE.subprocess,'run',side_effect=primary),mock.patch.object(PIPE,'write_bytes',side_effect=faults) as write:
            with self.assertRaises(subprocess.TimeoutExpired) as caught:PIPE.capture_wrapper(['fake'],{},Path('mock'),errors,record)
        self.assertIs(caught.exception,primary);self.assertEqual(write.call_count,2);self.assertEqual([x['object_id'] for x in errors.late_errors],[id(x) for x in faults])

    def test_completed_capture_write_fault_does_not_skip_other_stream(self):
        errors=PIPE.ErrorState();record={};primary=MarkerError('out-write');real=PIPE.write_bytes
        def write(path,data,state,**kwargs):
            if 'stdout' in str(path):raise primary
            return real(path,data,state,**kwargs)
        child=subprocess.CompletedProcess(['fake'],0,b'out',b'err')
        with tempfile.TemporaryDirectory() as d,mock.patch.object(PIPE.subprocess,'run',return_value=child),mock.patch.object(PIPE,'write_bytes',side_effect=write):
            with self.assertRaises(MarkerError) as caught:PIPE.capture_wrapper(['fake'],{},Path(d),errors,record)
            self.assertEqual((Path(d)/'stage-wrapper.stderr.log').read_bytes(),b'err')
        self.assertIs(caught.exception,primary);self.assertTrue(record['stage_wrapper_capture']['stderr']['EOF_confirmed'])

    def test_nonzero_completed_child_status_is_retained(self):
        errors=PIPE.ErrorState();record={};child=subprocess.CompletedProcess(['fake'],7,b'',b'bad')
        with tempfile.TemporaryDirectory() as d,mock.patch.object(PIPE.subprocess,'run',return_value=child):
            returned=PIPE.capture_wrapper(['fake'],{},Path(d),errors,record)
        self.assertIs(returned,child);self.assertEqual(record['stage_wrapper_exit_code'],7);self.assertIsNone(errors.first)

    def test_exception_formatting_fault_cannot_replace_primary(self):
        class BadMessage(Exception):
            def __str__(self):raise MarkerError('format')
        errors=PIPE.ErrorState();primary=BadMessage()
        errors.capture('format-test',primary)
        with self.assertRaises(BadMessage) as caught:errors.raise_first()
        self.assertIs(caught.exception,primary);self.assertFalse(errors.first_error['message_available']);self.assertEqual(len(errors.late_errors),1)

    def test_stage_admission_failure_has_typed_null_exit_and_original_error(self):
        errors=STAGE.ErrorState();primary=MarkerError('freeze-read');receipts=[]
        class AdmissionPath(FakePath):
            def __truediv__(self,other):return AdmissionPath(self.value+'/'+str(other))
            def resolve(self):return self
            def is_relative_to(self,other):return True
        def save(path,data,state,**kwargs):
            receipts.append(json.loads(data));return {'complete':True}
        spec={'base':'mock-baseline','gate_directory':'new-private-only','name':'admission','freeze':'freeze.json','freeze_sha256':'frozen'}
        with mock.patch.object(STAGE,'ErrorState',return_value=errors),mock.patch.object(STAGE,'Path',AdmissionPath),mock.patch.object(STAGE,'file_identity',side_effect=primary),mock.patch.object(STAGE,'write_bytes',side_effect=save),mock.patch.object(STAGE.subprocess,'Popen') as launch,mock.patch('builtins.print'):
            with self.assertRaises(MarkerError) as caught:STAGE.main(spec)
        self.assertIs(caught.exception,primary);launch.assert_not_called();self.assertEqual(len(receipts),1)
        self.assertIsNone(receipts[0]['exit_code']);self.assertFalse(receipts[0]['process_started']);self.assertFalse(receipts[0]['complete'])
        self.assertEqual(receipts[0]['first_error']['object_id'],id(primary))

    def test_pipeline_primary_survives_report_and_stderr_faults(self):
        errors=PIPE.ErrorState();primary=MarkerError('source-read');faults=[MarkerError('exception-file'),MarkerError('receipt'),MarkerError('stderr')]
        spec={'base':'/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_stochastic_finite_ndu_candidate_v2','gate_directory':'new-private-only','freeze':'freeze.json','freeze_sha256':'frozen'}
        with mock.patch.object(PIPE,'ErrorState',return_value=errors),mock.patch.object(PIPE.pathlib,'Path',FakePath),mock.patch.object(PIPE,'file_identity',side_effect=primary),mock.patch.object(PIPE,'write_bytes',side_effect=faults[:2]) as writes,mock.patch('builtins.print',side_effect=faults[2]):
            with self.assertRaises(MarkerError) as caught:PIPE.main({'spec':spec})
        self.assertIs(caught.exception,primary);self.assertEqual(writes.call_count,2);self.assertEqual([x['object_id'] for x in errors.late_errors],[id(x) for x in faults])

    def test_real_small_child_timeout_keeps_both_prefixes(self):
        errors=PIPE.ErrorState();record={};real_run=PIPE.subprocess.run
        argv=[sys.executable,'-I','-S','-B','-c',"import os,time; os.write(1,b'local-out\\x00'); os.write(2,b'local-err\\xff'); time.sleep(30)"]
        def bounded(argv,**kwargs):
            self.assertEqual(kwargs.pop('timeout'),165)
            return real_run(argv,timeout=2,**kwargs)
        with tempfile.TemporaryDirectory() as d,mock.patch.object(PIPE.subprocess,'run',side_effect=bounded):
            with self.assertRaises(subprocess.TimeoutExpired) as caught:PIPE.capture_wrapper(argv,{},Path(d),errors,record)
            self.assertEqual((Path(d)/'stage-wrapper.stdout.log').read_bytes(),b'local-out\x00');self.assertEqual((Path(d)/'stage-wrapper.stderr.log').read_bytes(),b'local-err\xff')
        self.assertIs(caught.exception,errors.first);self.assertEqual(errors.late_errors,[])
        self.assertFalse(record['owned_group_cleanup_confirmed']);self.assertIsNone(record['stage_wrapper_exit_code'])

if __name__ == '__main__':
    unittest.main(verbosity=2)
