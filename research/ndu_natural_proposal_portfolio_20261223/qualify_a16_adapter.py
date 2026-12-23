"""Prospective stdlib-only new-adapter qualification; no natural data or ML."""
import argparse
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
import sys
import time
import traceback

from a16_sources import ROOT,RESEARCH,admit,activate,load_once,need,postcheck_current,sha


class Prefixed:
    def __init__(self,output,prefix):
        self.output,self.prefix = output,prefix

    def write(self,name,raw,cap=1048576):
        return self.output.write(self.prefix+'/'+name,raw,cap)

    def json(self,name,value,cap=1048576):
        return self.output.json(self.prefix+'/'+name,value,cap)


def checks(context,modules,output,rows):
    fixture = load_once('a16_fixture',ROOT/'a16_fixture.py',context['words']['adapter/a16_fixture.py'])
    driver = load_once('a16_driver',ROOT/'a16_driver.py',context['words']['adapter/a16_driver.py'])
    gate = load_once('a16_gate',ROOT/'a16_gate.py',context['words']['adapter/a16_gate.py'])
    model_types,law_types = modules['a16_model_types'],modules['a16_law_types']
    graphs,math_gate = modules['a16_graphs'],modules['a16_gate_math']
    source_sha = context['source_manifest_sha256']
    protocols = json.loads(context['words']['adapter/QUALIFICATION_PROTOCOL.json'])
    names = protocols['case_order']
    reject_count = 0
    def done(name,**values):
        need(name == names[len(rows)],'Fixed prospective case order')
        row = dict(case=name,passed=True,**values)
        output.json('cases/%02d.json' % len(rows),row,65536)
        rows.append(row)
    def reject(name,function):
        nonlocal reject_count
        try:
            function()
        except (ValueError,KeyError,TypeError) as error:
            raw = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
                max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
            output.write('rejections/%02d_%s.txt' % (reject_count,name),raw,262144)
            reject_count += 1
            return
        raise AssertionError('Malformed synthetic case was accepted: '+name)
    scenarios,outputs = {},{}
    for count,case in zip((1,3,5),names[:3]):
        scenario = fixture.synthetic_artifact(count,context)
        scenarios[count] = scenario
        inputs = dict(schema='explicit-synthetic-a16-original-inputs-v1',
            scope=scenario['fixture_scope'],artifact=scenario['binding'].to_private_record(),
            mock_original_terminal_hex=scenario['binding'].audit_terminal_bytes.hex(),
            mock_original_gate_hex=scenario['binding'].audit_gate_bytes.hex(),
            complete_synthetic_tree_bytes={k:v.hex() for k,v in scenario['trees'].items()},
            complete_synthetic_media_bytes={k:v.hex() for k,v in scenario['media'].items()})
        packed,metadata = modules['a16_records'].pack_math(inputs)
        prefix = 'scenario_%d' % count
        output.write(prefix+'/SYNTHETIC_INPUTS.private.json.zlib',packed,12*1024**2)
        output.json(prefix+'/SYNTHETIC_INPUTS_CODEC.json',metadata,65536)
        progress = dict(original_trees_preserved=0,typed_laws_preserved=0,
            fresh_posterior_graphs_built=0,solver_results_preserved=0,graphs_completed=0)
        result = graphs.convert_all(dict(binding=scenario['binding'],
            bundle=fixture.FixtureBundle(scenario['trees'])),modules,Prefixed(output,prefix),progress)
        outputs[count] = result
        need(len(result) == count and progress['graphs_completed'] == count
             and progress['solver_results_preserved'] == 2*count, 'Complete fixed synthetic schedule')
        for row in result:
            need(row['baseline_metrics']['fee'] == F(1069,4096),'Independent hand-derived expected full fee')
        done(case,graphs=count,solver_requests=2*count,full_outer_original_attestation_mocked=True)
    five = scenarios[5]
    initial_laws,_,initial_posterior,initial_model = graphs.build_complete_graph(fixture.witnesses(five,0),modules)
    laws,_,posterior,model = graphs.build_complete_graph(fixture.witnesses(five,1),modules)
    need(len(initial_model.nodes) == 15 and len(model.nodes) == 18
         and initial_model.identity != model.identity,'Changed observed bytes require fresh checkpoint groups')
    masses = {member.conditional_mass for p in posterior.posteriors for member in p.members}
    need(F(1,3) in masses and F(1,6) in masses,'General exact posterior denominators retained')
    done(names[3],initial_states=15,later_states=18,conditional_one_third_and_one_sixth=True)
    for state in posterior.decision_states:
        value = law_types.record(posterior.actor_inputs(state.public_state_id))
        need(set(value) == {'history','observation'} and 'context_index' not in value
             and 'target_sha256' not in value and 'source' not in value,'Actor cannot see private source labels')
    done(names[4],actor_only_public_history_and_observation=True)

    reject('mutable_law',lambda:replace(laws[0],states=list(laws[0].states)))
    reject('mutable_finite_model',lambda:replace(model,nodes=list(model.nodes)))
    done(names[5])
    reject('unknown_action',lambda:laws[0].predict(laws[0].root_state_id,'unknown'))
    reject('missing_action',lambda:replace(laws[0],action_laws=laws[0].action_laws[:-1]))
    atom = laws[0].predict(laws[0].root_state_id,law_types.Action.STOP).atoms[0]
    reject('double_fee',lambda:replace(atom,terminal_full_fee=atom.terminal_full_fee+F(1,64)))
    done(names[6])
    binding = five['binding']
    reject('missing_graph',lambda:replace(binding,batches=binding.batches[:-1]))
    reject('extra_graph',lambda:replace(binding,batches=binding.batches+(binding.batches[-1],)))
    done(names[7])
    cp = replace(binding.checkpoints[-1],predecessor_sha256=binding.checkpoints[0].whole_sha256)
    reject('wrong_uncommitted_parent',lambda:replace(binding,checkpoints=binding.checkpoints[:-1]+(cp,)))
    value = deepcopy(binding.terminal['schedule']['supervised_selection'])
    value.update(selected_step=32,selected_checkpoint_sha256=binding.checkpoints[2].whole_sha256)
    reject('changed_first_pass',lambda:modules['a16_evidence'].selection(value,'supervised',
        {c.stage:c for c in binding.checkpoints},binding.checkpoints[0].whole_sha256))
    done(names[8])
    reject('legacy_complete_pass',lambda:replace(laws[0].source,
        independent_reader_manifest_sha256=modules['a16_evidence'].INHERITED_READER_SHA))
    reject('legacy_prefix',lambda:replace(laws[0].source,batch_prefix='train_initial'))
    done(names[9])
    witness = fixture.witnesses(five,1)[0]
    reject('changed_tree_word',lambda:replace(witness,original_tree_bytes=witness.original_tree_bytes+b'\n'))
    cp = replace(binding.checkpoints[1],whole_sha256=fixture.tagged('wrong-checkpoint'),
        checked_json=law_types.canonical(dict(json.loads(binding.checkpoints[1].checked_json),
                                             whole_sha256=fixture.tagged('wrong-checkpoint'))))
    reject('changed_checkpoint',lambda:replace(binding,
        checkpoints=(binding.checkpoints[0],cp,*binding.checkpoints[2:])))
    done(names[10])
    terminal = deepcopy(binding.terminal)
    terminal['mode'] = terminal['schedule']['mode'] = 'qualify-only'
    raw_terminal = law_types.canonical(terminal)
    old_gate = json.loads(binding.audit_gate_bytes)
    old_gate['audit_result'] = dict(name='TERMINAL.private.json',bytes=len(raw_terminal),sha256=sha(raw_terminal))
    reject('qualification_claims_five_graphs',lambda:replace(binding,audit_terminal_bytes=raw_terminal,
                                                           audit_gate_bytes=law_types.canonical(old_gate)))
    done(names[11])
    record_path = output.root/'scenario_5/graphs/graph_01/BINDING.private.json'
    metadata = json.loads(record_path.read_bytes())
    stored = (output.root/'scenario_5/graphs/graph_01/MATHEMATICS.private.json.zlib').read_bytes()
    packet = modules['a16_records'].unpack_math(stored,metadata['codec'])
    need(model_types.canonical(packet) == __import__('zlib').decompress(stored),'All saved canonical mathematical words')
    wrong = deepcopy(metadata['codec']);wrong['logical']['sha256'] = '0'*64
    reject('logical_sha',lambda:modules['a16_records'].unpack_math(stored,wrong))
    for label,raw in (('trailing_stream',stored+b'extra'),('truncated_stream',stored[:-1])):
        wrong = deepcopy(metadata['codec']);wrong['stored'] = dict(bytes=len(raw),sha256=sha(raw))
        reject(label,lambda raw=raw,wrong=wrong:modules['a16_records'].unpack_math(raw,wrong))
    done(names[12],complete_logical_fields_not_omitted=True)
    process = modules['a16_process']
    command = ['/usr/bin/python3','-B','/synthetic/reader/audit_proposal.py']
    args = ('/synthetic/archive.zip','1'*64,'/synthetic/config.json','/synthetic/build.json',
            '2'*64,'/synthetic/bank','3'*64,'/synthetic/audit')
    for flag,arg in zip(process.AUDIT_FLAGS,args):
        command.extend((flag,arg))
    stdout,stderr = b'{"passed":true}\n',b''
    receipt = dict(schema='first-independent-proposal-process-original-v1',argv=command,
        exit_code=0,timed_out=False,wall_seconds=1.0,stdout=process.identity(stdout),stderr=process.identity(stderr),
        automatic_retry=False,actual_scientific_model_executed=False)
    process.process(law_types.canonical(receipt),stdout,stderr,'audit_proposal.py',process.AUDIT_FLAGS)
    output.json('fixtures/PROCESS_RECORD_SCHEMA.json',dict(receipt=receipt,
        stdout_hex=stdout.hex(),stderr_hex=stderr.hex(),synthetic_no_child_executed=True),65536)
    reject('bool_exit',lambda:process.process(law_types.canonical(dict(receipt,exit_code=False)),
        stdout,stderr,'audit_proposal.py',process.AUDIT_FLAGS))
    reject('invented_returncode',lambda:process.process(law_types.canonical(dict(receipt,returncode=0)),
        stdout,stderr,'audit_proposal.py',process.AUDIT_FLAGS))
    reject('changed_stream',lambda:process.process(law_types.canonical(receipt),
        stdout+b'x',stderr,'audit_proposal.py',process.AUDIT_FLAGS))
    done(names[13],exact_process_record_and_stream_interface=True,
         aggregate_control_and_real_original_archive_gate_executed=False)

    for count in (1,3,5):
        current = scenarios[count]
        for index in range(count):
            base = output.root/('scenario_%d/graphs/graph_%02d' % (count,index))
            metadata = json.loads((base/'BINDING.private.json').read_bytes())
            packet = modules['a16_records'].unpack_math((base/'MATHEMATICS.private.json.zlib').read_bytes(),
                                                       metadata['codec'])
            trees = tuple(w.original_tree_bytes for w in fixture.witnesses(current,index))
            checked = math_gate.verify_packet(packet,trees,current['binding'],index,modules)
            need(checked['passed'] is True,'All complete synthetic source-law and physical-flow records')
    changed = deepcopy(packet)
    changed['baseline']['projection']['terminal_mass'][0][1][0] = '99999'
    reject('changed_terminal_mass',lambda:math_gate.verify_packet(changed,trees,current['binding'],index,modules))
    done(names[14],complete_graphs_reconstructed=9,full_source_leaves=5256,
         source_law_reconstruction_and_policy_arithmetic=True,optimizer_or_exp_log_reexecution=False)
    output.write('guard_originals/sentinel.bin',b'unchanged-synthetic-original',64)
    original = output.root/'guard_originals'
    before = (original/'sentinel.bin').read_bytes()
    spec = dict(audit_root=str(original),archive=dict(path=str(original/'archive.zip')))
    reject('inside_original',lambda:driver.new_output(context['io'],original/'must-not-exist',spec,
                                                       original/'inputs.json'))
    reject('inside_sources',lambda:driver.new_output(context['io'],RESEARCH/'__a16_rejected_synthetic_output',
                                                      spec,original/'inputs.json'))
    need((original/'sentinel.bin').read_bytes() == before and not (original/'must-not-exist').exists()
         and not (RESEARCH/'__a16_rejected_synthetic_output').exists(),'Reject before touching original/source directories')
    done(names[15],source_and_original_pre_mkdir_guards=True,full_actual_cli_admission_executed=False)
    files,bodies = completion_fixture(gate,source_sha,fixture.tagged('input-spec'),model_types.canonical)
    gate.completion(files,bodies,source_sha,fixture.tagged('input-spec'),files['TERMINAL.private.json']['sha256'],0)
    reject('false_process_exit',lambda:gate.completion(files,bodies,source_sha,fixture.tagged('input-spec'),
                                                     files['TERMINAL.private.json']['sha256'],False))
    overridden = dict(files,**{'FINALIZATION_FAILURE.private.json':dict(bytes=1,sha256='0'*64)})
    reject('failure_override',lambda:gate.completion(overridden,bodies,source_sha,fixture.tagged('input-spec'),
                                                    files['TERMINAL.private.json']['sha256'],0))
    wrong = dict(bodies)
    pending = json.loads(wrong['RESULT.private.json']);pending['passed'] = True
    wrong['RESULT.private.json'] = model_types.canonical(pending)
    reject('pending_success_claim',lambda:gate.completion(files,wrong,source_sha,fixture.tagged('input-spec'),
                                                         files['TERMINAL.private.json']['sha256'],0))
    output.json('fixtures/COMPLETION_METADATA.json',dict(files=files,
        bodies={k:v.hex() for k,v in bodies.items()},outer_real_process_attestation_mocked=True),65536)
    done(names[16],synthetic_terminal_manifest_exit_contract=True,real_adapter_process_executed=False)
    postcheck_current()
    need(not any(n.split('.')[0] in ('torch','numpy','scipy','mpmath') for n in sys.modules),
         'No scientific library imported during pure source/math qualification')
    done(names[17],source_postcheck=True,candidate_scientific_execution=False,expected_rejections=reject_count)
    done(names[18],**result_fraction_finalization_case(context,modules,output,driver,gate,
        outputs[5],source_sha,fixture.tagged('fraction-result-input')))
    postcheck_current()
    need(len(rows) == len(names) == 19,'All prospective cases completed exactly once')


def result_fraction_finalization_case(context,modules,output,driver,gate,summaries,source_sha,input_sha):
    """Exercise the production RESULT writer with actual synthetic convert_all returns."""
    need(len(summaries) == 5 and all(type(v) is F for row in summaries
         for v in row['baseline_ce_interval']), 'Unencoded exact Fraction summaries reach the writer')
    need(any(v.denominator > 1 for row in summaries for v in row['baseline_ce_interval']),
         'Nonintegral fractions cannot accidentally masquerade as JSON integers')
    content = dict(schema='a16-proposal-portfolio-driver-content-v1',passed=False,
        arithmetic_completed=True,finalization_pending=True,failures=[],
        source_manifest_sha256=source_sha,input_specification_sha256=input_sha,
        source_and_inputs_fully_rechecked=True,input_specification_unchanged=True,
        all_original_inputs_rechecked=True,all_source_identities_unchanged=True,
        graphs=summaries,fixture_scope='synthetic summaries; original archive and process admission mocked')
    try:
        context['io'].canonical(content)
    except TypeError as error:
        need('Fraction' in str(error), 'The original serializer regression is specifically Fraction')
        legacy = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        output.write('fraction_result/LEGACY_SERIALIZER_REJECTION.original.txt',legacy,262144)
    else:
        raise AssertionError('The regression fixture did not expose the original Fraction failure')
    stored = driver.preserve_result(Prefixed(output,'fraction_result'),content,modules)
    raw = (output.root/stored['name']).read_bytes()
    saved = json.loads(raw)
    need(stored == dict(name='fraction_result/RESULT.private.json',bytes=len(raw),sha256=sha(raw)),
         'Real bounded writer returns the complete exact emitted bytes')
    def expected_words(value):
        if type(value) is F:
            return [str(value.numerator),str(value.denominator)]
        if type(value) in (list,tuple):
            return [expected_words(item) for item in value]
        if type(value) is dict:
            return {key:expected_words(item) for key,item in value.items()}
        need(value is None or type(value) in (bool,int,str), 'No implicit lossy fixture conversion')
        return value
    need(saved == expected_words(content), 'Every nested fraction, field and graph is retained exactly')
    for row in saved['graphs']:
        binding_record = row['binding_record']
        binding_raw = (output.root/binding_record['name']).read_bytes()
        need(binding_record['bytes'] == len(binding_raw) and binding_record['sha256'] == sha(binding_raw),
             'Already retained synthetic graph binding identity')
        expected_summary = dict(row)
        expected_summary.pop('binding_record')
        need(json.loads(binding_raw)['summary'] == expected_summary,
             'Final summary uses exactly the preexisting graph-record rational representation')
    actual_inventory = output.inventory()['files']
    files,bodies,retained = {},{},{}
    for name in ('RESULT.private.json','LEGACY_SERIALIZER_REJECTION.original.txt'):
        relative = 'fraction_result/'+name
        body = (output.root/relative).read_bytes()
        row = actual_inventory[relative]
        need(row['write_status'] == 'complete'
             and {k:row[k] for k in ('bytes','sha256')} == dict(bytes=len(body),sha256=sha(body)),
             'Every actual subset word has a complete original write intention and durability record')
        files[name] = dict(bytes=len(body),sha256=sha(body))
        bodies[name] = body
        retained[name] = row
    listing = dict(schema='natural-model-law-driver-output-files-v2',
        all_attempts_complete_and_unchanged=True,all_existing_directory_files_hashed=True,
        absent_write_attempts=[],create_only=True,private_originals=True,
        excludes_this_manifest_and_later_completion_marker=True,completion_marker='TERMINAL.private.json',
        failure_override='FINALIZATION_FAILURE.private.json',actual_files=len(files),
        actual_bytes=sum(row['bytes'] for row in files.values()),files=retained)
    prefix = Prefixed(output,'fraction_result')
    item = prefix.json('OUTPUT_MANIFEST.json',listing,262144)
    body = (output.root/item['name']).read_bytes()
    files['OUTPUT_MANIFEST.json'] = dict(bytes=len(body),sha256=sha(body))
    bodies['OUTPUT_MANIFEST.json'] = body
    terminal = dict(schema='a16-proposal-portfolio-driver-terminal-v1',passed=True,finalization_complete=True,
        source_manifest_sha256=source_sha,input_specification_sha256=input_sha,
        requires_actual_successful_process_exit=True,
        all_current_files_in_manifest_except_manifest_and_this_terminal=True,private_originals_and_outputs=True,
        failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
        content_record=dict(name='RESULT.private.json',**files['RESULT.private.json']),
        output_manifest=dict(name='OUTPUT_MANIFEST.json',**files['OUTPUT_MANIFEST.json']))
    item = prefix.json('TERMINAL.private.json',terminal,65536)
    body = (output.root/item['name']).read_bytes()
    files['TERMINAL.private.json'] = dict(bytes=len(body),sha256=sha(body))
    bodies['TERMINAL.private.json'] = body
    checked = gate.completion(files,bodies,source_sha,input_sha,files['TERMINAL.private.json']['sha256'],0)
    need(checked == saved, 'Unchanged completion parser accepts the full exact summary encoding')
    return dict(production_RESULT_writer_used=True,complete_synthetic_graphs=5,
        actual_fraction_summaries_preserved=True,legacy_serializer_failure_retained=True,
        all_per_graph_binding_summary_words_equal=True,original_bounded_write_used=True,
        completion_metadata_and_process_exit_explicitly_synthetic=True,
        actual_full_driver_admission_or_CLI_executed=False,extra_optimizer_calls_in_this_case=0)


def completion_fixture(gate,source_sha,input_sha,canonical):
    content = dict(schema='a16-proposal-portfolio-driver-content-v1',passed=False,
        arithmetic_completed=True,finalization_pending=True,failures=[],
        source_manifest_sha256=source_sha,input_specification_sha256=input_sha,
        source_and_inputs_fully_rechecked=True,input_specification_unchanged=True,
        all_original_inputs_rechecked=True,all_source_identities_unchanged=True)
    raw = canonical(content)
    files = {'RESULT.private.json':dict(bytes=len(raw),sha256=sha(raw))}
    bodies = {'RESULT.private.json':raw}
    listing = dict(schema='natural-model-law-driver-output-files-v2',
        all_attempts_complete_and_unchanged=True,all_existing_directory_files_hashed=True,
        absent_write_attempts=[],create_only=True,private_originals=True,
        excludes_this_manifest_and_later_completion_marker=True,completion_marker='TERMINAL.private.json',
        failure_override='FINALIZATION_FAILURE.private.json',actual_files=1,actual_bytes=len(raw),
        files={'RESULT.private.json':dict(**files['RESULT.private.json'],write_status='complete',
            write_attempt=dict(intended=files['RESULT.private.json'],created=True,durability_confirmed=True))})
    raw = canonical(listing);files['OUTPUT_MANIFEST.json'] = dict(bytes=len(raw),sha256=sha(raw))
    bodies['OUTPUT_MANIFEST.json'] = raw
    terminal = dict(schema='a16-proposal-portfolio-driver-terminal-v1',passed=True,finalization_complete=True,
        source_manifest_sha256=source_sha,input_specification_sha256=input_sha,
        requires_actual_successful_process_exit=True,
        all_current_files_in_manifest_except_manifest_and_this_terminal=True,private_originals_and_outputs=True,
        failure_override_must_be_absent='FINALIZATION_FAILURE.private.json',
        content_record=dict(name='RESULT.private.json',**files['RESULT.private.json']),
        output_manifest=dict(name='OUTPUT_MANIFEST.json',**files['OUTPUT_MANIFEST.json']))
    raw = canonical(terminal);files['TERMINAL.private.json'] = dict(bytes=len(raw),sha256=sha(raw))
    bodies['TERMINAL.private.json'] = raw
    return files,bodies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    need(sys.dont_write_bytecode and sys.flags.optimize == 0, 'Use -B and keep qualification assertions enabled')
    started = time.monotonic_ns()
    context = admit(args.source_manifest_sha256)
    modules = activate(context)
    destination = args.output.absolute()
    need(destination.resolve() == destination and not destination.exists()
         and not destination.is_relative_to(RESEARCH), 'Fresh private qualification output outside all sources')
    class Output(context['io'].PrivateOutput):
        finalizing = False
        def write(self,name,raw,cap=1048576):
            if not self.finalizing:
                need(self.total+len(raw) <= 120*1024**2 and len(self.attempts) < 176,
                     'Retain finite failure/finalization reservation')
            return super().write(name,raw,cap)
    output = Output(destination,tuple(context['paths'].values()))
    rows,errors = [],[]
    def failure(error,stage):
        output.finalizing = True
        raw = ''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()).encode()
        name = 'FAILURE_%02d.txt' % len(errors)
        record = dict(stage=stage,type=type(error).__name__,traceback=name,original_traceback_retained=False)
        errors.append(record)
        try:
            output.write(name,raw,8*1024**2)
            record['original_traceback_retained'] = True
        except BaseException as lost:
            sys.stderr.write(raw.decode())
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(lost,capture_locals=False,
                max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
    try:
        for name,raw in context['words'].items():
            output.write('source/'+name,raw,262144)
        output.json('SOURCE_IDENTITIES_BEFORE.json',context['identities'],262144)
        output.json('REQUEST.json',dict(source_manifest_sha256=args.source_manifest_sha256,
            protocol_sha256=sha(context['words']['adapter/QUALIFICATION_PROTOCOL.json']),
            automatic_retry=False,real_bank_or_outcomes_read=False,actual_neural_execution=False),65536)
        checks(context,modules,output,rows)
    except BaseException as error:
        failure(error,'prospective-synthetic-cases')
    finally:
        try:
            output.json('SOURCE_IDENTITIES_AFTER.json',postcheck_current(),262144)
        except BaseException as error:
            failure(error,'all-source-postcheck')
    value = dict(schema='a16-new-adapter-synthetic-qualification-content-v1',passed=False,
        verification_passed=not errors,finalization_pending=True,source_manifest_sha256=args.source_manifest_sha256,
        cases=rows,case_count=len(rows),failures=errors,
        all_original_outer_checkpoint_archive_runtime_attestation_mocked=True,
        actual_driver_original_admission_and_full_cli_gate_executed=False,
        old_physical_short_write_or_fsync_tests_repeated=False,
        actual_model_or_natural_data_used=False,natural_bank_or_outcomes_read=False,
        synthetic_complete_model_arithmetic=True,automatic_retry=False,
        prefinalization_nanoseconds=time.monotonic_ns()-started)
    output.finalizing = True
    try:
        item = output.json('QUALIFICATION_CONTENT.private.json',value,1024**2)
        manifest = output.finish(require_complete=not errors)
        terminal = dict(schema='a16-new-adapter-synthetic-qualification-terminal-v1',
            passed=not errors,finalization_complete=True,source_manifest_sha256=args.source_manifest_sha256,
            content_record=item,output_manifest=manifest,real_process_exit_zero_still_required=True,
            failure_override_must_be_absent='FINALIZATION_FAILURE.private.json')
        output.json('TERMINAL.private.json',terminal,65536)
    except BaseException as error:
        failure(error,'complete-retention-finalization')
        try:
            output.json('FINALIZATION_FAILURE.private.json',dict(passed=False,failures=errors,
                finalization_complete=False,overrides_any_terminal_success=True),1024**2)
            output.json('FAILED_OUTPUT_INVENTORY.private.json',output.inventory(),4*1024**2)
        except BaseException as lost:
            sys.stderr.write(''.join(traceback.TracebackException.from_exception(lost,capture_locals=False,
                max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format()))
    print(json.dumps(dict(passed=not errors,cases=len(rows),actual_science_executed=False),sort_keys=True))
    return 0 if not errors else 1


if __name__ == '__main__':
    raise SystemExit(main())
