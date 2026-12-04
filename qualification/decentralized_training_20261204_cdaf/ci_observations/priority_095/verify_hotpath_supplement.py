#!/usr/bin/env python3
"""Verify sealed source/trace projections offline; no native binary execution."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--supplement', type=Path, required=True)
    parser.add_argument('--base', type=Path, required=True)
    args = parser.parse_args()
    with zipfile.ZipFile(args.supplement) as supplement:
        manifest = json.loads(supplement.read('HOTPATH_MANIFEST.json'))
        assert set(supplement.namelist()) == set(manifest) | {'HOTPATH_MANIFEST.json'}
        for name, entry in manifest.items():
            raw = supplement.read(name)
            assert len(raw) == entry['bytes'], name
            assert hashlib.sha256(raw).hexdigest() == entry['sha256'], name
        binding = json.loads(supplement.read('BASE_PACKAGE_BINDING.json'))
        base_raw = args.base.read_bytes()
        assert len(base_raw) == binding['bytes']
        assert hashlib.sha256(base_raw).hexdigest() == binding['sha256']
        bound = json.loads(supplement.read('SAME_THREAD_W1_BOUND.json'))
        with zipfile.ZipFile(args.base) as base:
            raw_report = base.read('extracted/' + bound['report_member'])
        assert len(raw_report) == bound['report_bytes']
        assert hashlib.sha256(raw_report).hexdigest() == bound['report_sha256']
        report = json.loads(raw_report)
        actual_good, actual_failed = [], []
        for phase in report['phases']:
            for index, row in enumerate(phase['independent_history_page_replay']):
                observation = row['native_import_observation']
                work = next(x for x in observation['packets'][0]['phases'] if x['phase'] == 'work')
                host = next(x['calls'] for x in observation['host_checkpoint_attribution']['buckets']
                            if x['owner_phase'] == 'work')
                entry = dict(mode=phase['mode'], page_index=index,
                    work_accepted=work['accepted'], work_cpu_ns=work['thread_cpu_ns'],
                    work_wall_ns=work['wall_ns'], host_checkpoint_cpu_ns=host['thread_cpu_ns'],
                    host_checkpoint_wall_ns=host['wall_ns'], host_checkpoint_completed=host['calls_completed'],
                    host_cpu_fraction=host['thread_cpu_ns']/work['thread_cpu_ns'],
                    remaining_nonhost_cpu_ns=work['thread_cpu_ns']-host['thread_cpu_ns'],
                    fixed_host_cpu_speedup_upper_bound=work['thread_cpu_ns']/host['thread_cpu_ns'])
                (actual_good if work['accepted'] else actual_failed).append(entry)
        assert actual_good == bound['successful_rows']
        assert actual_failed == bound['failed_prefix_rows']
        source_manifest = json.loads(supplement.read('source/hotpath/SOURCE_MANIFEST.json'))
        for entry in source_manifest:
            raw = supplement.read('source/hotpath/' + entry['local_relative'])
            assert len(raw) == entry['bytes']
            assert hashlib.sha256(raw).hexdigest() == entry['sha256']
            assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == entry['git_blob']
        receipt = json.loads(supplement.read('OPENAT2_PROBE_RECEIPT.json'))
        assert hashlib.sha256(supplement.read('probe_openat2_regular.c')).hexdigest() == receipt['source_sha256']
        assert hashlib.sha256(supplement.read('probe_openat2_regular')).hexdigest() == receipt['binary_sha256']
        assert json.loads(supplement.read('OPENAT2_PROBE.stdout')) == receipt['results']
        assert receipt['feature_supported_on_this_host'] is False
    print(json.dumps(dict(verified=True, manifest_entries=len(manifest), source_blobs=len(source_manifest),
                          successful_work_rows=len(actual_good), failed_work_prefix_rows=len(actual_failed),
                          model_inference_or_training=False, native_reexecution=False), sort_keys=True))


if __name__ == '__main__':
    main()
