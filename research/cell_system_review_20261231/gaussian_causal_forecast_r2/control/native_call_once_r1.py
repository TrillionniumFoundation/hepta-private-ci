"""Exactly one borrowed f0 call, isolated from all expected output/oracle code."""
import argparse
import ctypes
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frozen_io_r1 import MIB, need, read, pin, strict, sha, write, write_json
from runtime_guard_r1 import Guard, isolate


class Allocation:
    def __init__(self, payload):
        self.before = b'\xc7'*32 + payload + b'\xc7'*32
        self.array = ctypes.create_string_buffer(self.before,len(self.before))
        self.base = ctypes.addressof(self.array)
        self.length = len(payload)
        self.pointer = ctypes.c_void_p(self.base+32)

    def complete(self):
        return self.array.raw


def main(args):
    isolate(args.parent_pid,2.0,cpu=(2,3))
    guard = Guard(args.root,args.binding_sha256)
    root, inputs = guard.root, guard.inputs
    need(os.getcwd() == str(root), 'private original child cwd')
    need(args.ordinal in range(46), 'bounded original call ordinal')
    directory = root/'evidence'/'calls'/f'{args.ordinal:02d}'
    request_raw = read(directory/'CALL_REQUEST.json')
    need(sha(request_raw) == args.request_sha256, 'original call request identity')
    request = strict(request_raw)
    need(set(request) == {'schema','ordinal','panel_input','source','output_bytes','work_bytes','artifact'}
         and request['schema'] == 'forecast.native-one-request.r1'
         and type(request['ordinal']) is int and request['ordinal'] == args.ordinal,
         'exact native request schema without oracle data')
    need(request['panel_input'] == f'{args.ordinal:02d}.input.bin', 'exact original panel file')
    need(type(request['output_bytes']) is int and request['output_bytes'] in (7,8,9)
         and type(request['work_bytes']) is int and request['work_bytes'] in (0,1), 'frozen logical extents')
    source = pin(root/'evidence'/'panel'/request['panel_input'],request['source'],19329)
    need(len(source) in (19327,19328,19329), 'bounded complete input')
    artifact = root/'evidence'/'forecast.so'
    original_artifact = pin(artifact,request['artifact'],MIB)
    guard.inputs_guard()
    write_json(directory/'RUNTIME_BEFORE.private.json',guard.observe_runtime(False))
    allocations = [Allocation(source),Allocation(b'\xa5'*request['output_bytes']),
                   Allocation(b'\xa5'*request['work_bytes'])]
    ranges = sorted((b.base,b.base+len(b.before)) for b in allocations)
    need(all(left[1] <= right[0] for left,right in zip(ranges,ranges[1:])), 'three live independent allocations')
    for name,buffer in zip(('source','output','work'),allocations):
        write(directory/(name+'_before.bin'),buffer.before)
    library = ctypes.CDLL(str(artifact),mode=os.RTLD_LOCAL|os.RTLD_NOW)
    function = library.f0
    function.argtypes = [ctypes.c_void_p,ctypes.c_uint64]*3
    function.restype = ctypes.c_uint64
    argv = [item for b in allocations for item in (b.pointer,b.length)]
    write_json(directory/'CALL_ENTERED.json',{'schema':'forecast.native-entered.r1',
        'ordinal':args.ordinal,'artifact_sha256':sha(original_artifact),'native_entered':1,
        'source_bytes':len(source),'output_bytes':allocations[1].length,'work_bytes':allocations[2].length,
        'zero_work_has_independent_live_redzone_allocation':True,'unsafe_alias':False})
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    raw_return = int(function(*argv))
    elapsed, used = time.monotonic_ns()-wall, time.process_time_ns()-cpu
    for name,buffer in zip(('source','output','work'),allocations):
        write(directory/(name+'_after.bin'),buffer.complete())
    record = {'schema':'forecast.native-return.r1','ordinal':args.ordinal,
        'native_entered':1,'native_returned':1,'raw_return':str(raw_return),
        'abi_status':raw_return>>32,'result_u32':raw_return&0xffffffff,
        'native_elapsed_ns':str(elapsed),'native_cpu_ns':str(used),
        'source_unchanged':allocations[0].complete()==allocations[0].before,
        'all_redzones_unchanged':all(b.complete()[:32]==b.before[:32]
            and b.complete()[-32:]==b.before[-32:] for b in allocations)}
    write_json(directory/'CALL_RETURN.json',record)
    need(read(artifact,MIB) == original_artifact, 'loaded artifact unchanged')
    guard.inputs_guard()
    write_json(directory/'RUNTIME_AFTER.private.json',guard.observe_runtime(True))
    write_json(directory/'NATIVE_CHILD_RESULT.json',{'schema':'forecast.native-child-result.r1',
        'ordinal':args.ordinal,'status':'returned_pending_parent','native_entered':1,'native_returned':1,
        'source_and_redzones_ok':record['source_unchanged'] and record['all_redzones_unchanged'],
        'process_cpu_seconds':time.process_time(),'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    need(record['source_unchanged'] and record['all_redzones_unchanged'], 'native mutable bounds')
    # Independent SIGALRM and parent-death SIGKILL remain armed through exit.


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--binding-sha256',required=True)
    parser.add_argument('--ordinal',type=int,required=True)
    parser.add_argument('--request-sha256',required=True)
    parser.add_argument('--parent-pid',type=int,required=True)
    args = parser.parse_args()
    try:
        main(args)
    except BaseException as error:
        traceback.print_exc()
        directory = Path(args.root)/'evidence'/'calls'/f'{args.ordinal:02d}'
        try:
            write_json(directory/'FAILURE.native.json',{'type':type(error).__name__,'error':str(error),
                'traceback':traceback.format_exc(),'no_retry':True})
        except BaseException:
            pass
        raise SystemExit(1)
