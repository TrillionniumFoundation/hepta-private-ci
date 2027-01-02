"""One frozen panel and 46 supervised native calls. Never advances state."""
import argparse
import importlib
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from frozen_io_r1 import MIB,need,read,pin,strict,sha,identity,inventory,write,write_json
from runtime_guard_r1 import Guard
from linux_supervision_r1 import HeldChild

START=time.monotonic()
CPU_START=time.process_time()
CALLS={'native_entered':0,'native_returned':0}
METHODS={}
LINK_CAPTURE_BYTES=0
EXPECTED_EXPORTS=('add64','f0','gp_predict_minus','mish_log32_shrjam_r46_v1',
                  'mul64','multiply_high','pack64','shrjam')
EXPECTED_FUNCTIONS=('f0','gp_forecast','add64','mish_log32_shrjam_r46_v1','mul64',
    'multiply_high','pack64','shrjam','gp_pairwise','gp_scan_range','gp_equal_words',
    'gp_copy_words','gp_predict_minus','gp_model_valid')


def budget(root):
    need(time.monotonic()-START<180,'whole driver deadline')
    total=count=0
    logs=LINK_CAPTURE_BYTES
    for path in (root/'evidence').rglob('*'):
        try:info=path.lstat()
        except FileNotFoundError:continue
        need(not stat.S_ISLNK(info.st_mode),'no output symlink')
        if stat.S_ISDIR(info.st_mode):continue
        need(stat.S_ISREG(info.st_mode) and info.st_nlink>=1 and info.st_size<=3*MIB,'ordinary bounded active output')
        total+=info.st_size;count+=1
        if path.name in ('stdout.bin','stderr.bin'):logs+=info.st_size
    need(total<=16*MIB and count<=1024 and logs<=2*MIB,'aggregate raw/count/log caps')


def record_methods(functions):
    codes={fn.__code__:name for name,fn in functions.items()}
    def observe(frame,event,arg):
        if event in ('call','return') and frame.f_code in codes:
            key=codes[frame.f_code]+('_entered' if event=='call' else '_returned')
            METHODS[key]=METHODS.get(key,0)+1
    return observe


def compile_original(guard,protocol,output):
    global LINK_CAPTURE_BYTES
    source_root=guard.inputs/'source'
    compiler=guard.compiler_root
    for name,wanted in protocol['official_interface_inputs'].items():
        pin(compiler/'hepta'/name,wanted)
    sys.path.insert(0,str(compiler))
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program import VerifiedProgram,verify_program
    from hepta.hia_program_native import HIAProgramMachine,emit_program_machine,compile_program_machine
    functions={'assemble_program':assemble_program,'verify_program':verify_program,
               'emit_program_machine':emit_program_machine,'compile_program_machine':compile_program_machine}
    need(sys.getprofile() is None and sys.gettrace() is None,'no earlier tracing')
    commands=[]
    sys.setprofile(record_methods(functions))
    try:
        program=assemble_program(read(source_root/'gaussian_pairwise_forecast.hepta'))
        need(type(program) is VerifiedProgram,'official immutable verified program')
        document=program.as_dict()
        need(document['schema']=='hepta.hia.program.v9'
             and document['module']=='gaussian_pairwise_forecast'
             and tuple(f['name'] for f in document['functions'])==EXPECTED_FUNCTIONS,'canonical function identity')
        need(sum(len(f['blocks']) for f in document['functions'])==118
             and sum(len(b['ops'])+1 for f in document['functions'] for b in f['blocks'])==735,'graph counts')
        write(output/'CANONICAL_CORE.json',program.canonical_bytes)
        write_json(output/'CORE_RECEIPT.json',program.report())
        image=emit_program_machine(program,foreign_buffer_exports=(('f0',19329),))
        write_json(output/'MACHINE_ABI_BEFORE_CHECK.json',{'exports':list(image.exports),
            'profile':image.profile,'foreign_buffer_exports':[list(row) for row in image.foreign_buffer_exports],
            'object':identity(image.object_bytes),'text':identity(image.text_bytes)})
        need(type(image) is HIAProgramMachine and image.exports==EXPECTED_EXPORTS
             and image.profile=='hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1'
             and image.foreign_buffer_exports==(('f0',19329),),'exact scalar/borrowed ABI')
        write(output/'MACHINE_OBJECT.o',image.object_bytes,MIB)
        write(output/'MACHINE_TEXT.bin',image.text_bytes,MIB)
        build=compile_program_machine(image,program=program,output=output/'forecast.so',kind='shared',
            linker=guard.binding['linker']['path'],command_log=commands,
            parent_death_guard=True,timeout_seconds=60)
        write_json(output/'BUILD_RECEIPT.private.json',build)
        need(build['ok'] is True and build['status']=='native_emitted_not_executed'
             and build['claims']['native_execution_qualified'] is False,'compile receipt before native')
    finally:
        sys.setprofile(None)
        write_json(output/'COMPILER_CALLS.json',METHODS)
        write_json(output/'LINK_COMMANDS.private.json',commands)
    for name,count in (('assemble_program',1),('emit_program_machine',2),
                       ('compile_program_machine',1),('verify_program',5)):
        need(METHODS.get(name+'_entered')==METHODS.get(name+'_returned')==count,'actual compiler calls')
    need(len(commands)==2 and all(c['status']=='completed' and c['returncode']==0
         and c.get('process_guard',{}).get('profile')=='linux-pdeathsig-sigkill-exec-v1' for c in commands)
         and commands[0]['argv'][1:]==['--version'],'two bounded GNU ld commands')
    for command in commands:
        for name in ('stdout','stderr'):
            captured=bytes.fromhex(command[name+'_hex'])
            need(command[name+'_complete'] is True and len(captured)==command[name+'_total_bytes'],
                 'complete original linker output bytes')
            LINK_CAPTURE_BYTES+=len(captured)
    need(LINK_CAPTURE_BYTES<=2*MIB,'original linker stdout/stderr counts inside total log budget')
    artifact=pin(output/'forecast.so',{'bytes':build['artifact_bytes'],'sha256':build['artifact_sha256']},MIB)
    need(build['exports']==list(EXPECTED_EXPORTS) and build['foreign_buffer_exports']==[['f0',19329]],
         'linked exports and common extent')
    abi=build['binary_inventory']
    need(abi['schema']=='hepta.elf-shared-abi.v1' and abi['source_exports_rechecked'] is True
         and abi['dynamic_exports']==list(EXPECTED_EXPORTS)
         and abi['unresolved_imports']==sorted(set(abi['unresolved_imports']))
         and set(abi['unresolved_imports'])<=set(protocol['official_owned_libc_import_allowlist']),
         'recorded full owned dynamic import/export surface before native')
    for name,wanted in protocol['official_interface_inputs'].items():
        pin(compiler/'hepta'/name,wanted)
    return identity(artifact)


def native_cases(guard,panel,artifact):
    root=guard.root
    records=[]
    (root/'evidence'/'calls').mkdir(mode=0o700)
    for row in panel['cases']:
        ordinal=row['ordinal']
        need(type(ordinal) is int and ordinal==len(records),'fixed ordered native schedule')
        budget(root)
        directory=root/'evidence'/'calls'/f'{ordinal:02d}'
        directory.mkdir(mode=0o700)
        request={'schema':'forecast.native-one-request.r1','ordinal':ordinal,
            'panel_input':row['input_file'],'source':{'bytes':row['source_bytes'],'sha256':row['source_sha256']},
            'output_bytes':row['out_length'],'work_bytes':row['work_length'],'artifact':artifact}
        request_pin=write_json(directory/'CALL_REQUEST.json',request)
        argv=[guard.binding['python']['path'],'-I','-S','-B','-X',
              'pycache_prefix='+str(root/'empty_bytecode'),str(guard.inputs/'control'/'native_call_once_r1.py'),
              '--root',str(root),'--binding-sha256',guard.binding_sha,'--ordinal',str(ordinal),
              '--request-sha256',request_pin['sha256'],'--parent-pid',str(os.getpid())]
        supervisor=HeldChild(directory,maximum_logs=65536,maximum_observations=256)
        try:
            terminal=supervisor.run(argv,root,guard.binding['child_environment'],2.0,lambda:budget(root))
        finally:
            entered=directory/'CALL_ENTERED.json'
            returned=directory/'CALL_RETURN.json'
            if entered.exists():
                x=strict(read(entered));need(x['ordinal']==ordinal and x['native_entered']==1,'original entered record')
                CALLS['native_entered']+=1
            if returned.exists():
                x=strict(read(returned));need(x['ordinal']==ordinal and x['native_returned']==1,'original returned record')
                CALLS['native_returned']+=1
            write_json(directory/'PARENT_COUNTS.json',dict(CALLS))
        need(terminal['returncode']==0 and terminal['elapsed_seconds']<=2.0
             and not any('FAILURE' in p.name for p in directory.iterdir()),'native child terminal/custody')
        actual=strict(read(directory/'CALL_RETURN.json'))
        child=strict(read(directory/'NATIVE_CHILD_RESULT.json'))
        need(child['status']=='returned_pending_parent' and child['source_and_redzones_ok'] is True,
             'complete child result')
        source=pin(root/'evidence'/'panel'/row['input_file'],request['source'],19329)
        expected_before={'source':b'\xc7'*32+source+b'\xc7'*32,
            'output':b'\xc7'*32+b'\xa5'*row['out_length']+b'\xc7'*32,
            'work':b'\xc7'*32+b'\xa5'*row['work_length']+b'\xc7'*32}
        after={}
        for name,before in expected_before.items():
            need(read(directory/(name+'_before.bin'))==before,'full allocated before bytes')
            after[name]=read(directory/(name+'_after.bin'))
            need(len(after[name])==len(before) and after[name][:32]==before[:32]
                 and after[name][-32:]==before[-32:],'full redzones')
        need(after['source']==expected_before['source'] and after['work']==expected_before['work'],
             'complete read-only state/model and workspace unchanged')
        expected_return=8 if row['core_expected']==0 else (0xffffffff if row['core_expected']==10 else 0xfffffffd)
        need(actual['abi_status']==0 and actual['result_u32']==expected_return
             and int(actual['raw_return'])==expected_return,'exact f0 return including ABI high word')
        if row['core_expected']==0:
            wanted=row['expected']['probability_bits'].to_bytes(8,'little')
            need(after['output']==b'\xc7'*32+wanted+b'\xc7'*32,'all eight result bytes equal Fraction/RNE')
        else:
            need(after['output']==expected_before['output'],'refusal preserves entire output allocation')
        records.append({'ordinal':ordinal,'name':row['name'],'repeat':row['repeat'],
            'classification':row['classification'],'core_expected':row['core_expected'],
            'source':request['source'],'actual':actual,'child_elapsed_seconds':terminal['elapsed_seconds'],
            'output_complete':identity(after['output']),'work_complete':identity(after['work'])})
        budget(root)
    return records


def main(args):
    guard=Guard(args.root,args.binding_sha256)
    root,inputs=guard.root,guard.inputs
    need(resource.getrlimit(resource.RLIMIT_CPU)==(120,125)
         and resource.getrlimit(resource.RLIMIT_AS)==(1024*MIB,1024*MIB),'frozen inherited resources')
    before=guard.inputs_guard()
    protocol_raw=read(inputs/'EXECUTION_PROTOCOL_R1.json')
    protocol=strict(protocol_raw)
    need(protocol['schema']=='gaussian-forecast.execution-protocol.r1','new execution protocol')
    need(sha(read(inputs/'source'/'PROTOCOL_R0.json'))==
         'a75188de42c34505d2e53f8652ccf3b351d8a4befb11dc53d0f176577cc1c2dd','original protocol retained')
    output=root/'evidence'
    need(output.is_dir(),'owned output root')
    write_json(output/'DRIVER_INTENT.json',{'schema':'forecast.driver-intent.r1',
        'protocol_sha256':sha(protocol_raw),'automatic_retries':0,'native_calls_planned':46,
        'new_observations':0,'state_transitions':0,'fits':0,'owner_adoptions':0})
    sys.path.insert(0,str(inputs/'source'))
    import materialize_panel as P
    import forecast_reference as R
    need(Path(P.__file__).resolve()==inputs/'source'/'materialize_panel.py'
         and Path(R.__file__).resolve()==inputs/'source'/'forecast_reference.py','original exact oracle paths')
    panel_summary=P.materialize(inputs/'source'/'inputs',output/'panel')
    need(sum(R.TOTAL_ARITHMETIC.values())<=1000000,'whole reference arithmetic limit before native')
    panel=strict(read(output/'panel'/'PANEL.json'))
    need(panel['distinct_positive_cases']==6 and panel['positive_native_calls']==12
         and panel['negative_native_calls']==34 and panel['total_native_calls']==46,'whole frozen panel')
    write_json(output/'PANEL_PREPARATION_RESULT.json',panel_summary)
    budget(root)
    artifact=compile_original(guard,protocol,output)
    records=native_cases(guard,panel,artifact)
    need(CALLS=={'native_entered':46,'native_returned':46}
         and sum(r['core_expected']==0 for r in records)==12,'complete original calls')
    after=guard.inputs_guard()
    need(before==after,'entire input byte identity after execution')
    result={'schema':'forecast.qualification-result.r1','status':'passed_pending_outer',
        'native_counts':dict(CALLS),'positive_native':12,'negative_native':34,'distinct_positive':6,
        'compiler_counts':dict(METHODS),'artifact':artifact,'cases':records,
        'reference_arithmetic':dict(R.TOTAL_ARITHMETIC),'inputs_before':before,'inputs_after':after,
        'new_observations':0,'state_transitions':0,'Core_VM':0,'fits':0,'owner_adoptions':0,
        'unsafe_alias_calls':0,'source_semantics_or_compiler_universal_proof':False,
        'elapsed_before_result_seconds':time.monotonic()-START,
        'process_CPU_before_result_seconds':time.process_time()-CPU_START}
    write_json(output/'DRIVER_RESULT.json',result)
    budget(root)
    guard.inputs_guard()
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',required=True)
    parser.add_argument('--binding-sha256',required=True)
    args=parser.parse_args()
    try:
        main(args)
    except BaseException as error:
        traceback.print_exc()
        try:
            write_json(Path(args.root)/'evidence'/'FAILURE.driver.json',{'type':type(error).__name__,
                'error':str(error),'traceback':traceback.format_exc(),'native_counts_observed':dict(CALLS),
                'compiler_counts_observed':dict(METHODS),'automatic_retries':0})
        except BaseException:
            pass
        raise SystemExit(1)
