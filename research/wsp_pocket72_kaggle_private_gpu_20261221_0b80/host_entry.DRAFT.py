"""Independent fixed Kaggle contract; cannot act on any earlier request."""
import json
import os
from pathlib import Path
import pwd
import sqlite3
import hepta_compute_base as base
from kaggle_contract import EVENT, ATTEMPT_NAME, NATIVE_INPUT_NAME, PUBLISH_NAMES, need, pin
from kaggle_io import read, unique, jb, new_file
from kaggle_collection import qualify_saved, WRAPPER_MANIFEST

HOME = Path('/home/qian-qi')
RELEASE = HOME / '.hepta-kaggle-adoption-releases/pocket72-kaggle-private-gpu-v1'
STAGE = HOME / 'wsp0b80-pocket72-kaggle-private-t4-sixff-v1'


def read_spec():
    spec = unique(read(RELEASE / 'RELEASE_SPEC.json', 65536, private=True))
    need(spec['event'] == EVENT and spec['science_status'] == 'FROZEN_APPROVED_ONCE'
         and spec['requested_account'] == 'qiqian'
         and spec['requested_provider'] == 'kaggle', 'FIXED_NEW_KAGGLE_OWNER')
    for row in spec['audited_backend_files']:
        read(Path(row['path']), 256 << 10, {k: row[k] for k in ('bytes', 'sha256')})
    return spec


class FixedKaggleGpuRouter(base.Router):
    def __init__(self, spec):
        need(Path(pwd.getpwuid(os.geteuid()).pw_dir) == HOME, 'FIXED_OPERATOR_HOME')
        self.spec = spec
        super().__init__(home=HOME, state=HOME / '.local/state/hepta-compute', launcher=base.Launcher(HOME))

    def owned(self, request_id):
        need(request_id == EVENT, 'ONLY_NEW_KAGGLE_EVENT')
        record = self.store.get(request_id)
        need(record.get('provider') == 'kaggle' and record.get('account') == 'qiqian'
             and record.get('intent') == self.spec['intent']
             and record.get('digest') == self.spec['intent_sha256'], 'NO_OTHER_EVENT_OR_CONTRACT')
        read(Path(record['source']), 256 << 10, self.spec['source_pin'], private=True)
        read(self.store.job_dir(EVENT) / 'private-input-manifest.json', 65536,
             self.spec['manifest_pin'], private=True)
        return record

    def plan(self, request_id, source, **kw):
        need(request_id == EVENT and Path(source) == STAGE / 'kaggle_task.py', 'FIXED_EVENT_AND_SOURCE')
        need(kw.get('provider') == 'kaggle' and kw.get('account') == 'qiqian'
             and kw.get('accelerator') == 'T4' and kw.get('wall_seconds') == 180
             and kw.get('internet') is True and list(kw.get('artifacts', ())) == [ATTEMPT_NAME]
             and Path(kw.get('private_input_manifest', '')) == STAGE / 'PRIVATE_INPUT_MANIFEST.json'
             and all(not kw.get(k) for k in ('dataset_sources', 'kernel_sources', 'model_sources',
                 'competition_sources', 'colab_private_inputs_v1', 'colab_private_gpu_inputs_v1', 'colab_resource_profile')),
             'EXACT_PRIVATE_KAGGLE_REQUEST_ONLY')
        read(Path(source), 256 << 10, self.spec['source_pin'], private=True)
        read(STAGE / 'PRIVATE_INPUT_MANIFEST.json', 65536, self.spec['manifest_pin'], private=True)
        for row in self.spec['private_files']:
            read(STAGE / 'inputs' / row['name'], 1 << 20,
                 {k: row[k] for k in ('bytes', 'sha256')}, private=True)
        record = super().plan(request_id, source, **kw)
        need(record['intent'] == self.spec['intent'] and record['digest'] == self.spec['intent_sha256'],
             'FORMAL_PLAN_EXACT_DIGEST')
        return record

    def execute(self, request_id):
        self.owned(request_id)
        return super().execute(request_id)

    def inspect(self, request_id):
        self.owned(request_id)
        return super().inspect(request_id)

    def collect(self, request_id, max_bytes=4 << 20):
        self.owned(request_id)
        need(max_bytes == 4 << 20, 'FIXED_COMPLETE_COLLECTION_CAP')
        record = super().collect(request_id, max_bytes=max_bytes)
        if record.get('state') != 'COLLECTED': return record
        proof = {'schema': 'hepta-kaggle-sixff-collection-qualification-v1', 'event': EVENT,
                 'qualified': False, 'intent_sha256': record['digest'], 'production_adoption': False}
        try:
            protocol_raw = read(STAGE / 'inputs/SCIENCE_PROTOCOL.json', 65536,
                                self.spec['protocol_pin'], private=True)
            protocol = unique(protocol_raw)
            folder = Path(record['outputs']['directory']) / 'artifacts'
            files = {}
            need(len(record['outputs']['files']) <= len(PUBLISH_NAMES) + 1, 'COLLECTED_FILE_COUNT')
            for row in record['outputs']['files']:
                name = row['name']
                need(name in PUBLISH_NAMES | {WRAPPER_MANIFEST} and name not in files
                     and Path(row['path']) == folder / name, 'COLLECTED_CLOSED_FILE_AXIS')
                cap = (2 << 20) if name == 'SCIENCE_RESULT_BUNDLE.zip' else 65536
                files[name] = read(folder / name, cap, {k: row[k] for k in ('bytes', 'sha256')}, private=True)
            proof = qualify_saved(record, self.spec, protocol, files)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            proof.update(failure_class=type(exc).__name__, code=str(exc)[:512],
                         provider_collection_does_not_imply_scientific_pass=True)
        # This additional interpretation does not rewrite the historical router
        # receipt, scientific artifact, provider terminal state or old contract.
        path = Path(record['outputs']['directory']) / 'kaggle-sixff-qualification.json'
        raw = jb(proof)
        if path.exists(): need(read(path, 65536, private=True) == raw, 'QUALIFICATION_REPLAY_CONFLICT')
        else: new_file(path, raw, 65536)
        return {'router_receipt': record, 'sixff_qualification': proof,
                'qualification_file': {'path': str(path), **pin(raw)}}


def main(argv=None):
    os.umask(0o077)
    args = base.parser().parse_args(argv)
    try:
        need(args.command in ('plan', 'execute', 'inspect', 'collect'), 'NO_ADHOC_AUTH_OR_PROVIDER_COMMAND')
        need(args.state_dir is None, 'NO_STATE_OVERRIDE')
        router = FixedKaggleGpuRouter(read_spec())
        if args.command == 'plan':
            result = router.plan(args.request_id, args.source, provider=args.provider, account=args.account,
                accelerator=args.accelerator, wall_seconds=args.timeout, artifacts=args.artifact,
                internet=args.internet, dataset_sources=args.dataset_source, kernel_sources=args.kernel_source,
                model_sources=args.model_source, competition_sources=args.competition_source,
                private_input_manifest=args.private_input_manifest, colab_private_inputs_v1=args.colab_private_inputs_v1,
                colab_private_gpu_inputs_v1=args.colab_private_gpu_inputs_v1, colab_resource_profile=args.colab_resource_profile)
        elif args.command == 'execute': result = router.execute(args.request_id)
        elif args.command == 'inspect': result = router.inspect(args.request_id)
        else: result = router.collect(args.request_id, max_bytes=args.max_bytes)
        print(json.dumps({'ok': True, 'result': result}, ensure_ascii=False)); return 0
    except base.RouterError as exc:
        print(json.dumps({'ok': False, 'error': {'code': exc.code, 'details': exc.details}})); return 2
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as exc:
        print(json.dumps({'ok': False, 'error': {'code': 'KAGGLE_GPU_LOCAL_CONTRACT_FAILURE',
                          'class': type(exc).__name__, 'reason': str(exc)[:512]}})); return 3


if __name__ == '__main__': raise SystemExit(main())
