"""Read-only complete new adapter gate; no original science or optimizer execution."""
import argparse
import os
from pathlib import Path
import stat

from a16_sources import (admit,activate,digest,need,parse,postcheck_current,read_file,sha)


def inventory(root):
    root = Path(root).absolute()
    need(root.resolve() == root and root.is_dir(), 'Canonical complete private output directory')
    files,bodies,total,directories_seen = {},{},0,0
    def onerror(error):
        raise error
    for base,directories,names in os.walk(root,followlinks=False,onerror=onerror):
        directories_seen += 1
        need(directories_seen <= 192, 'Bounded full output directory traversal')
        for name in directories:
            need(stat.S_ISDIR((Path(base)/name).lstat().st_mode), 'No symlink output directory')
        for name in names:
            path = Path(base)/name
            raw,identity = read_file(path,128*1024**2)
            total += len(raw)
            need(total <= 128*1024**2 and len(files) < 192, 'Original preservation limits unchanged')
            key = path.relative_to(root).as_posix()
            files[key] = {k:identity[k] for k in ('bytes','sha256')}
            bodies[key] = raw
    return files,bodies


def completion(files,bodies,source_sha,input_sha,terminal_sha,original_exit):
    need(type(original_exit) is int and original_exit == 0, 'Actual original adapter process exit zero')
    need('FINALIZATION_FAILURE.private.json' not in files
         and files['TERMINAL.private.json']['sha256'] == terminal_sha, 'Externally fixed final marker and no override')
    terminal,content,listing = (parse(bodies[n]) for n in
                               ('TERMINAL.private.json','RESULT.private.json','OUTPUT_MANIFEST.json'))
    need(terminal['schema'] == 'a16-proposal-portfolio-driver-terminal-v1'
         and terminal['passed'] is True and terminal['finalization_complete'] is True
         and terminal['source_manifest_sha256'] == source_sha
         and terminal['input_specification_sha256'] == input_sha
         and terminal['requires_actual_successful_process_exit'] is True
         and terminal['all_current_files_in_manifest_except_manifest_and_this_terminal'] is True
         and terminal['private_originals_and_outputs'] is True
         and terminal['failure_override_must_be_absent'] == 'FINALIZATION_FAILURE.private.json',
         'Complete new terminal, not a pending content record')
    for key,name in (('content_record','RESULT.private.json'),('output_manifest','OUTPUT_MANIFEST.json')):
        need(terminal[key] == dict(name=name,**files[name]), 'Exact terminal record identity')
    need(listing['schema'] == 'natural-model-law-driver-output-files-v2'
         and listing['all_attempts_complete_and_unchanged'] is True
         and listing['all_existing_directory_files_hashed'] is True
         and listing['absent_write_attempts'] == [] and listing['create_only'] is True
         and listing['private_originals'] is True
         and listing['excludes_this_manifest_and_later_completion_marker'] is True
         and listing['completion_marker'] == 'TERMINAL.private.json'
         and listing['failure_override'] == 'FINALIZATION_FAILURE.private.json',
         'Unchanged complete bounded retention contract')
    rows = listing['files']
    need(set(rows) == set(files)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
         and type(listing['actual_files']) is int and listing['actual_files'] == len(rows)
         and type(listing['actual_bytes']) is int
         and listing['actual_bytes'] == sum(files[k]['bytes'] for k in rows), 'Every retained output accounted for')
    for name,row in rows.items():
        need(set(row) == {'bytes','sha256','write_status','write_attempt'}
             and {k:row[k] for k in ('bytes','sha256')} == files[name] and row['write_status'] == 'complete'
             and row['write_attempt'] == dict(intended=files[name],created=True,durability_confirmed=True),
             'Full complete output and original successful write intention')
    need(content['schema'] == 'a16-proposal-portfolio-driver-content-v1' and content['passed'] is False
         and content['arithmetic_completed'] is True and content['finalization_pending'] is True
         and content['failures'] == [] and content['source_manifest_sha256'] == source_sha
         and content['input_specification_sha256'] == input_sha
         and content['source_and_inputs_fully_rechecked'] is True
         and content['input_specification_unchanged'] is True
         and content['all_original_inputs_rechecked'] is True
         and content['all_source_identities_unchanged'] is True,
         'Successful arithmetic and complete postchecks precede the final terminal')
    return content


class Retained:
    """Compare existing copies; never create, overwrite or fsync a new output."""
    def __init__(self,files,bodies,canonical):
        self.files,self.bodies,self.canonical = files,bodies,canonical

    def write(self,name,raw,cap=1048576):
        need(type(raw) is bytes and len(raw) <= cap and self.bodies[name] == raw,
             'Every retained original is byte-identical to its current admitted source')
        return dict(name=name,**self.files[name])

    def json(self,name,value,cap=1048576):
        if name in ('ORIGINAL_IDENTITIES_BEFORE.json','ORIGINAL_IDENTITIES_AFTER.json'):
            saved = parse(self.bodies[name])
            need(set(saved) == set(value) and all({k:saved[n][k] for k in ('bytes','sha256')}
                 == {k:value[n][k] for k in ('bytes','sha256')} for n in value),
                 'Original byte identities remain equal; historical inode observations are not transplanted')
            return dict(name=name,**self.files[name])
        return self.write(name,self.canonical(value),cap)


def saved_sources(context,files,bodies):
    own = context['words']
    need({n for n in files if n.startswith('source/')} == {'source/'+n for n in own}
         and all(bodies['source/'+n] == raw for n,raw in own.items()), 'Every frozen source snapshot')
    before,after = (parse(bodies[n]) for n in ('SOURCE_IDENTITIES_BEFORE.json','SOURCE_IDENTITIES_AFTER.json'))
    need(before == after and set(before) == set(own)
         and all({k:before[n][k] for k in ('bytes','sha256')} == dict(bytes=len(raw),sha256=sha(raw))
                 for n,raw in own.items()), 'Complete original before/after source observations')


def verify_graph(index,summary,binding,bundle,files,bodies,modules):
    base = 'graphs/graph_%02d' % index
    original = parse(bodies[base+'/ORIGINAL_TREES.private.json'])
    record = parse(bodies[base+'/BINDING.private.json'])
    batch = binding.batches[index]
    need(original['schema'] == 'a16-proposal-eight-original-tree-words-v1'
         and original['prefix'] == batch.prefix and original['checkpoint_sha256'] == batch.checkpoint_sha256
         and original['context_indices'] == list(range(8,16)) and len(original['trees']) == 8,
         'Complete ordered original tree container for this exact candidate')
    trees = []
    for i,row in enumerate(original['trees']):
        need(type(row) is dict and set(row) == {'position','bytes','sha256','exact_bytes_hex'}
             and type(row['position']) is int and row['position'] == i, 'One exact ordered original tree')
        raw = bytes.fromhex(row['exact_bytes_hex'])
        need(raw.hex() == row['exact_bytes_hex'] and row['bytes'] == len(raw) and row['sha256'] == sha(raw)
             and raw == bundle.read(batch.prefix+'/tree_%02d.json' % i,131072),
             'Entire original saved tree words, not only its digest')
        trees.append(raw)
    need(record['schema'] == 'a16-proposal-complete-graph-binding-v1'
         and type(record['complete_original_schedule_position']) is int
         and record['complete_original_schedule_position'] == index, 'Fixed complete schedule position')
    for key,name in (('original_trees','ORIGINAL_TREES.private.json'),('mathematics','MATHEMATICS.private.json.zlib')):
        need(record[key] == dict(name=base+'/'+name,**files[base+'/'+name]), 'Exact full record descriptor')
    packet = modules['a16_records'].unpack_math(bodies[base+'/MATHEMATICS.private.json.zlib'],record['codec'])
    checked = modules['a16_gate_math'].verify_packet(packet,tuple(trees),binding,index,modules)
    wanted_summary = dict(summary)
    need(wanted_summary.pop('binding_record') == dict(name=base+'/BINDING.private.json',
         **files[base+'/BINDING.private.json'])
         and record['summary'] == wanted_summary, 'Complete original graph summary and binding identity')
    need(summary['index'] == index and summary['prefix'] == batch.prefix
         and summary['checkpoint_sha256'] == batch.checkpoint_sha256
         and summary['artifact_binding_sha256'] == binding.identity
         and summary['model_identity'] == checked['model_identity']
         and summary['posterior_identity'] == checked['posterior_identity']
         and summary['counts'] == checked['counts']
         and summary['baseline_metrics'] == packet['baseline']['projection']['metrics']
         and summary['baseline_ce_interval'] == packet['baseline']['ce_interval']
         and summary['request_statuses'] == [dict(contract=c['contract'],status=c['result']['status'],
             physical_differences=c['physical_differences'],ce_gain_interval=c['ce_gain_interval'])
             for c in packet['candidates']], 'Every mathematical summary field agrees with the complete packet')
    clocks = summary['stage_nanoseconds']
    need(set(clocks) == {'original_tree_binding_and_preservation','mathematical_operations_and_mandatory_source_checks',
                        'complete_canonical_codec_roundtrip','complete_compressed_record_write'}
         and all(type(v) is int and v >= 0 for v in clocks.values())
         and summary['source_and_math_codec_times_separated'] is True
         and summary['per_graph_clock_excludes_binding_write_and_following_source_postcheck'] is True,
         'Complete explicit recorded postprocessing timing scope')
    return checked


def verify(output,source_sha,input_sha,terminal_sha,original_exit):
    need(all(digest(v) for v in (source_sha,input_sha,terminal_sha)), 'Three external full identity pins')
    context = admit(source_sha)
    modules = activate(context)
    files,bodies = inventory(output)
    content = completion(files,bodies,source_sha,input_sha,terminal_sha,original_exit)
    saved_sources(context,files,bodies)
    spec_raw = bodies['INPUT_SPECIFICATION.private.json']
    need(sha(spec_raw) == input_sha, 'Original complete input specification')
    spec = modules['a16_admission'].validate_specification(parse(spec_raw))
    need(content['original_archive_sha256'] == spec['archive']['sha256']
         and content['original_audit_terminal_sha256'] == spec['audit_terminal']['sha256']
         and content['mode'] == spec['mode'] and content['arm'] == 'phase_trainable',
         'External originals and completed derived mode agree')
    sink = Retained(files,bodies,modules['a16_law_types'].canonical)
    session,checks = {},[]
    try:
        binding = modules['a16_admission'].admit_proposal_originals(spec,input_sha,context,sink,session)
        need(content['expected_graphs'] == len(binding.batches)
             and content['expected_solver_results'] == 2*len(binding.batches)
             and content['artifact_binding_sha256'] == binding.identity
             and content['complete_original_1_3_5_schedule'] is True
             and len(content['graphs']) == len(binding.batches), 'All versions in the new complete schedule')
        wanted = {'graphs/graph_%02d/%s' % (i,name) for i in range(len(binding.batches))
                  for name in ('ORIGINAL_TREES.private.json','MATHEMATICS.private.json.zlib','BINDING.private.json')}
        need({n for n in files if n.startswith('graphs/')} == wanted, 'No missing, extra or discarded candidate graph')
        for i,summary in enumerate(content['graphs']):
            checks.append(verify_graph(i,summary,binding,session['bundle'],files,bodies,modules))
        count = len(binding.batches)
        expected_progress = dict(stage='complete',pending=None,original_trees_preserved=8*count,
            typed_laws_preserved=8*count,fresh_posterior_graphs_built=count,
            solver_results_preserved=2*count,graphs_completed=count)
        need(content['progress'] == expected_progress, 'Complete exact conversion progress')
        old_before,old_after = (parse(bodies[n]) for n in
                               ('ORIGINAL_IDENTITIES_BEFORE.json','ORIGINAL_IDENTITIES_AFTER.json'))
        need(old_before == old_after, 'All original input observations unchanged during production')
        clocks = content['stage_nanoseconds']
        need(all(type(v) is int and v >= 0 for v in clocks.values())
             and sum(sum(r['stage_nanoseconds'].values()) for r in content['graphs'])
                 <= clocks['all_graph_arithmetic_and_record_preservation'],
             'Per-graph recorded stages fit the encompassing original recorded clock')
    finally:
        modules['a16_admission'].recheck_originals(session,context,sink)
    need(inventory(output)[0] == files, 'Every derived artifact word unchanged throughout its gate')
    postcheck_current()
    return dict(schema='a16-proposal-portfolio-complete-output-gate-v1',passed=True,
        source_manifest_sha256=source_sha,input_specification_sha256=input_sha,
        terminal_sha256=terminal_sha,original_process_exit_code=original_exit,
        complete_output_files=len(files),complete_output_bytes=sum(v['bytes'] for v in files.values()),
        graphs=len(checks),solver_requests=2*len(checks),graph_checks=checks,
        original_full_a16_gate_rechecked=True,independent_optimizer_or_original_science_reexecuted=False,
        numeric_source_law_and_policy_arithmetic_rechecked=True,private_originals_and_outputs=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--inputs-sha256',required=True)
    parser.add_argument('--terminal-sha256',required=True)
    parser.add_argument('--original-process-exit-code',type=int,required=True)
    args = parser.parse_args()
    result = verify(args.output,args.source_manifest_sha256,args.inputs_sha256,args.terminal_sha256,
                    args.original_process_exit_code)
    print(__import__('json').dumps(result,sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
