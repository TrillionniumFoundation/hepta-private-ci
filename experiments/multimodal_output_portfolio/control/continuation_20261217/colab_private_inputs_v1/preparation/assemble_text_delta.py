"""Pure text assembly only: never import, parse or execute the proposed modules."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'postimage'
OUT.mkdir(exist_ok=True)
ledger = {}


def start(name):
    body = (ROOT / 'preimage' / name).read_text()
    ledger[name] = {'before_sha256': hashlib.sha256(body.encode()).hexdigest(), 'edits': []}
    return body


def edit(name, body, before, after, count=1):
    assert body.count(before) == count, (name, before[:100], body.count(before), count)
    result = body.replace(before, after)
    ledger[name]['edits'].append({'before': before, 'after': after, 'count': count,
        'pre_sha256': hashlib.sha256(body.encode()).hexdigest(),
        'post_sha256': hashlib.sha256(result.encode()).hexdigest()})
    return result


def finish(name, body):
    original = (ROOT / 'preimage' / name).read_text()
    reverse = body
    for row in reversed(ledger[name]['edits']):
        assert reverse.count(row['after']) == row['count'], (name, 'reverse ambiguity', row['after'][:100])
        reverse = reverse.replace(row['after'], row['before'])
        assert hashlib.sha256(reverse.encode()).hexdigest() == row['pre_sha256']
    assert reverse == original
    ledger[name]['after_sha256'] = hashlib.sha256(body.encode()).hexdigest()
    ledger[name]['bytes'] = len(body.encode())
    (OUT / name).write_text(body)


name = 'hepta_colab.py'
s = start(name)
s = edit(name, s, 'import uuid\n', 'import uuid\nimport colab_private_protocol as private\n')
s = edit(name, s, '    def close(self) -> None: ...\n',
'''    def upload_private_archive(self, job: dict, data: bytes) -> None: ...
    def close(self) -> None: ...
''')
s = edit(name, s, '            """)\n        os.chmod(self.path, 0o600)',
'''            """)
            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            if "private_input_json" not in columns:
                db.execute("ALTER TABLE jobs ADD COLUMN private_input_json TEXT")
            db.commit()
        os.chmod(self.path, 0o600)''')
s = edit(name, s, '        job = dict(row)\n        job["artifacts"]',
'''        job = dict(row)
        private_raw = job.pop("private_input_json", None)
        job["private_input"] = json.loads(private_raw) if private_raw else None
        job["artifacts"]''')
s = edit(name, s, '    def submit(self, profile, idempotency_key, code, artifacts=(), wall_seconds=300):',
             '    def submit(self, profile, idempotency_key, code, artifacts=(), wall_seconds=300, private_snapshot=None):')
s = edit(name, s, '''        request_hash = sha256(canonical({"profile_hash": profile.fingerprint,
            "code": code, "artifacts": names, "wall_seconds": wall_seconds,
            "runner_sha256": runner_sha, "adapter_schema": 1}))''',
'''        request = {"profile_hash": profile.fingerprint, "code": code,
            "artifacts": names, "wall_seconds": wall_seconds,
            "runner_sha256": runner_sha, "adapter_schema": 1}
        if private_snapshot is not None:
            declaration, bundle = private_snapshot
            private.require(wall_seconds == private.PROCESS_PROFILE['wall_seconds']
                and {private.ATTESTATION, private.RESOURCE_ATTESTATION} <= set(names)
                and profile.max_artifact_bytes >= private.MAX_BUNDLE,
                'PRIVATE_SUBMISSION_PROFILE')
            request.update(adapter_schema=2, private_inputs=declaration)
        request_hash = sha256(canonical(request))''')
s = edit(name, s, '''            db.execute("""INSERT INTO jobs(job_id,idempotency_key,profile_hash,profile_json,
                payload_sha256,code_sha256,runner_sha256,code,artifacts_json,wall_seconds,
                endpoint,kernel_id,session_id,remote_dir,state,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",''',
'''            private_record = None
            if private_snapshot is not None:
                archive_path = self.root / (job_id + '.private-inputs.zip')
                private.create_file(archive_path, bundle)
                private_record = canonical({'contract': declaration,
                    'archive_path': str(archive_path)}).decode()
            db.execute("""INSERT INTO jobs(job_id,idempotency_key,profile_hash,profile_json,
                payload_sha256,code_sha256,runner_sha256,code,artifacts_json,wall_seconds,
                endpoint,kernel_id,session_id,remote_dir,state,created_at,updated_at,private_input_json)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",''')
s = edit(name, s, '                 f"{profile.remote_root}/{job_id}", "queued", now, now))',
             '                 f"{profile.remote_root}/{job_id}", "queued", now, now, private_record))')
s = edit(name, s, '                "cloud_receipt": receipt,',
'''                "cloud_receipt": receipt,
                "private_inputs": job['private_input']['contract'] if job.get('private_input') else None,''')
s = edit(name, s, '                                     "artifacts": job["artifacts"]}}',
'''                                     "artifacts": job["artifacts"],
                                     "private_inputs": job['private_input']['contract']
                                         if job.get('private_input') else None}}''')
s = edit(name, s, '''    def submit(self, key, code, artifacts=(), wall_seconds=300):
        return public_job(self.ledger.submit(self.profile, key, code, artifacts, wall_seconds))''',
'''    def submit(self, key, code, artifacts=(), wall_seconds=300, *,
               private_manifest=None, private_context=None):
        frozen = None
        if private_manifest is not None or private_context is not None:
            private.require(private_manifest is not None and private_context is not None,
                            'PRIVATE_MANIFEST_AND_CONTEXT_REQUIRED')
            expected = private.unique_json(private.regular_bytes(private_context, 32768,
                                                                 owner_private=True))
            binding = expected['router_binding']
            email = self.profile.expected_account_email
            private.require(isinstance(email, str) and
                sha256(('colab:' + email.strip().casefold()).encode()) ==
                binding['account_identity_sha256'], 'PRIVATE_ACCOUNT_IDENTITY_MISMATCH')
            declaration, bundle = private.snapshot(private_manifest, expected['manifest_sha256'], binding)
            private.require(declaration == expected, 'PRIVATE_PLAN_SNAPSHOT_MISMATCH')
            frozen = declaration, bundle
        return public_job(self.ledger.submit(self.profile, key, code, artifacts, wall_seconds, frozen))''')
s = edit(name, s, '''        if sha256(source.encode()) != job["runner_sha256"]:
            raise Conflict("runner_changed_after_submission")
        provider = self.provider_factory(self.profile)''',
'''        if sha256(source.encode()) != job["runner_sha256"]:
            raise Conflict("runner_changed_after_submission")
        private_source = None
        if job.get('private_input'):
            private_source = Path(private.__file__).read_text()
            if sha256(private_source.encode()) != job['private_input']['contract']['protocol_sha256']:
                raise IntegrityError('private_protocol_changed_after_submission')
        provider = self.provider_factory(self.profile)''')
s = edit(name, s, '''            wrapper = "_HEPTA_PAYLOAD = " + repr(payload) + "\\n" + source
            event_path''',
'''            if job.get('private_input'):
                payload['private_inputs'] = job['private_input']['contract']
            wrapper = (private_source + "\\n" if private_source else "")
            wrapper += "_HEPTA_PAYLOAD = " + repr(payload) + "\\n" + source
            event_path''')
s = edit(name, s, '''            try:
                provider.execute(job, wrapper, record)
            except BaseException as exc:''',
'''            try:
                if private_source is not None:
                    self._stage_private(job, payload, private_source, provider, record)
                provider.execute(job, wrapper, record)
            except BaseException as exc:''')
s = edit(name, s, '    def _refresh(self, job_id, provider):\n',
'''    def _stage_private(self, job, payload, source, provider, record):
        declaration, stage, claim = private.contract(payload)
        # One durable Ledger.claim already fences every stage below. Existing
        # or uncertain remote state is never permission to overwrite/retry.
        try:
            provider.read_bytes(str(stage / 'claim.json'))
        except FileNotFoundError:
            pass
        else:
            raise IntegrityError('private_stage_already_exists')
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_stage_cancel_requested')
        with self.ledger.connection() as db:
            self.ledger.event(db, job['job_id'], 'private_stage_dispatch_intent')
        preparation = source + "\\nprepare_remote(" + repr(payload) + ")\\n"
        provider.execute(dict(job, wall_seconds=30), preparation, record)
        provider.close()  # Disconnect only; never interrupt/release this kernel.
        observed = private.unique_json(provider.read_bytes(str(stage / 'claim.json')))
        private.require(observed == claim, 'PRIVATE_PREPARATION_IDENTITY_MISMATCH')
        raw = private.regular_bytes(job['private_input']['archive_path'], private.MAX_BUNDLE,
                                    expected=declaration['archive'], owner_private=True)
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_upload_cancel_requested')
        provider.upload_private_archive(payload, raw)
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_science_cancel_requested')
        with self.ledger.connection() as db:
            self.ledger.event(db, job['job_id'], 'private_archive_whole_bytes_verified',
                              declaration['archive'])

    def _refresh(self, job_id, provider):
''')
s = edit(name, s, '''                for name, entry in entries.items():
                    self._validate_entry(job, name, entry)
            self.ledger.reconcile''',
'''                for name, entry in entries.items():
                    self._validate_entry(job, name, entry)
                if receipt['state'] == 'succeeded' and job.get('private_input'):
                    payload = identity(job) | {'private_inputs': job['private_input']['contract'],
                        'remote_dir': job['remote_dir'], 'code_sha256': job['code_sha256']}
                    checked = {}
                    for name in (private.ATTESTATION, private.RESOURCE_ATTESTATION):
                        item = entries[name]
                        body = provider.read_bytes(item['remote_path'])
                        private.require(len(body) <= 65536 and len(body) == item['size']
                            and sha256(body) == item['sha256'], 'PRIVATE_RECEIPT_BYTES')
                        checked[name] = private.unique_json(body)
                    expected = private.attestation(payload, Path(job['remote_dir']) / 'inputs', after=True)
                    private.require(checked[private.ATTESTATION] == expected, 'PRIVATE_FINAL_ATTESTATION')
                    private.verify_resource_receipt(checked[private.RESOURCE_ATTESTATION], payload)
            self.ledger.reconcile''')
s = edit(name, s, '    def close(self):\n        if self.runtime:\n            self.runtime.stop(shutdown_kernel=False)\n',
'''    def upload_private_archive(self, payload, data):
        declaration, stage, claim = private.contract(payload)
        private.require(len(data) == declaration['archive']['bytes'] <= private.MAX_BUNDLE
                        and sha256(data) == declaration['archive']['sha256'], 'PRIVATE_UPLOAD_BYTES')
        private.require(private.unique_json(self.read_bytes(str(stage / 'claim.json'))) == claim,
                        'PRIVATE_UPLOAD_CLAIM')
        destination = str(stage / 'inputs.zip')
        try:
            self.read_bytes(destination)
        except FileNotFoundError:
            pass
        else:
            raise IntegrityError('private_upload_destination_exists')
        # A new, explicit bounded payload API. The old 64 KiB control-message
        # method remains unchanged and is not used to carry any input chunks.
        with tempfile.TemporaryDirectory(prefix='hepta-colab-private-upload-') as tmp:
            source = Path(tmp) / 'inputs.zip'
            private.create_file(source, data)
            self.contents.upload(str(source), destination)
        observed = self.read_bytes(destination)
        private.require(len(observed) == len(data) and sha256(observed) == sha256(data),
                        'PRIVATE_UPLOAD_READBACK_MISMATCH')

    def close(self):
        if self.runtime:
            self.runtime.stop(shutdown_kernel=False)
            self.runtime = None
''')
s = edit(name, s, '    submit.add_argument("--wall-seconds", type=int, default=300)\n',
'''    submit.add_argument("--wall-seconds", type=int, default=300)
    submit.add_argument("--private-input-manifest")
    submit.add_argument("--private-input-context")
''')
s = edit(name, s, '''            result = engine.submit(args.key, Path(args.code_file).read_text(),
                                   args.artifact, args.wall_seconds)''',
'''            code = (Path(args.code_file).read_bytes().decode('utf-8') if args.private_input_manifest
                    else Path(args.code_file).read_text())
            result = engine.submit(args.key, code, args.artifact, args.wall_seconds,
                                   private_manifest=args.private_input_manifest,
                                   private_context=args.private_input_context)''')
finish(name, s)

name = 'remote_runner.py'
s = start(name)
s = edit(name, s, '    exit_code = None\n    with open(root / "stdout.bin"',
'''    exit_code = None
    private_inputs = None
    with open(root / "stdout.bin"''')
s = edit(name, s, '''            proc = subprocess.Popen([sys.executable, "-u", "-c", bootstrap, str(script)],''',
'''            if payload.get('private_inputs') is not None:
                private_inputs = stage_before_child(payload, work)
                bootstrap = child_bootstrap(payload, work, private_inputs)
            proc = subprocess.Popen([sys.executable, "-u", "-c", bootstrap, str(script)],''')
s = edit(name, s, '    entries = {}\n    artifact_errors = []',
'''    if private_inputs is not None and stopped:
        try:
            stage_after_child(payload, work, private_inputs)
        except BaseException:
            state, reason = 'failed', 'private_inputs_or_attestation_changed'
    entries = {}
    artifact_errors = []''')
finish(name, s)

name = 'hepta_compute_base.py'
s = start(name)
s = edit(name, s, 'import uuid\n', 'import uuid\nimport colab_private_protocol as colab_private\n')
s = edit(name, s, 'VERSION = "0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1"',
             'VERSION = "0.1.7-colab-private-inputs-v1-process-limits"')
s = edit(name, s, '               "mount_verification_required", "observations"}',
             '               "mount_verification_required", "observations", "private_inputs", "remote_dir"}')
s = edit(name, s, 'def validate_provider_intent(provider, intent, payload):\n',
'''def colab_private_plan(intent, raw, request_id):
    if (intent.get('requested_provider') != 'colab' or intent.get('accelerator') != 'cpu'
            or intent.get('timeout') != colab_private.PROCESS_PROFILE['wall_seconds'] or raw is None):
        raise RouterError('COLAB_PRIVATE_EXPLICIT_CPU_PROFILE_REQUIRED')
    try:
        return colab_private.plan_contract(raw, request_id)
    except (ValueError, OSError, KeyError, TypeError):
        raise RouterError('COLAB_PRIVATE_MANIFEST_OR_BYTES_REJECTED') from None


def validate_provider_intent(provider, intent, payload):
''')
s = edit(name, s, '''    if provider == "colab" and (intent.get("kaggle_internet") or any(refs.values()) or intent.get("private_input_manifest_sha256")):
        raise RouterError("COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")''',
'''    private_protocol = intent.get('colab_private_input_protocol')
    if private_protocol is not None:
        expected_fields = {'schema', 'archive', 'process_profile', 'protocol_sha256'}
        if (provider != 'colab' or intent.get('requested_provider') != 'colab'
                or intent.get('accelerator') != 'cpu' or intent.get('timeout') != 60
                or not intent.get('private_input_manifest_sha256')
                or not isinstance(private_protocol, dict) or set(private_protocol) != expected_fields
                or private_protocol.get('schema') != colab_private.SCHEMA
                or private_protocol.get('process_profile') != colab_private.PROCESS_PROFILE
                or private_protocol.get('protocol_sha256') != digest(Path(colab_private.__file__).read_bytes())
                or colab_private.RESOURCE_ATTESTATION not in intent['artifacts']):
            raise RouterError('COLAB_PRIVATE_VERSIONED_CONTRACT_REQUIRED')
        if intent.get('kaggle_internet') or any(refs.values()):
            raise RouterError('COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED')
    elif provider == "colab" and (intent.get("kaggle_internet") or any(refs.values()) or intent.get("private_input_manifest_sha256")):
        raise RouterError("COLAB_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")''')
s = edit(name, s, "def verified_execution_path(record, payload):\n", 
'''def verified_execution_path(record, payload):
    if record['provider'] == 'colab' and record['intent'].get('colab_private_input_protocol'):
        validate_provider_intent('colab', record['intent'], payload)
        if record.get('execution_source'):
            raise RouterError('COLAB_PRIVATE_UNEXPECTED_EXECUTION_WRAPPER')
        return record['source']
''')
s = edit(name, s, '             private_input_manifest=None):\n',
             '             private_input_manifest=None, colab_private_inputs_v1=False):\n')
s = edit(name, s, '''        validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = digest(canonical(intent))
        if input_manifest_bytes is not None:''',
'''        if colab_private_inputs_v1:
            if colab_private.RESOURCE_ATTESTATION in names:
                raise RouterError('PRIVATE_RESOURCE_ATTESTATION_NAME_RESERVED')
            intent['colab_private_input_protocol'] = colab_private_plan(intent, input_manifest_bytes, request_id)
            names = sorted(names + [colab_private.RESOURCE_ATTESTATION])
            intent['artifacts'] = names
        validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = digest(canonical(intent))
        if input_manifest_bytes is not None and not colab_private_inputs_v1:''')
s = edit(name, s, '''            code_hash = digest(payload.decode("utf-8").replace("\\r\\n", "\\n").replace("\\r", "\\n").encode())''',
'''            code_hash = (digest(payload) if record['intent'].get('colab_private_input_protocol') else
                digest(payload.decode("utf-8").replace("\\r\\n", "\\n").replace("\\r", "\\n").encode()))
            if record['intent'].get('colab_private_input_protocol'):
                if (not colab_private.router_contract_matches(record, intent.get('private_inputs'))
                        or not colab_private.router_contract_matches(record, job.get('private_inputs'))):
                    raise RouterError('LOCAL_SUBMIT_PRIVATE_INPUT_IDENTITY_MISMATCH')
                record['private_input_execution'] = {key: job[key] for key in
                    ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id', 'remote_dir', 'code_sha256')}
                record['private_input_execution']['private_inputs'] = job['private_inputs']''')
s = edit(name, s, '''                            raise RouterError("PRIVATE_INPUT_MANIFEST_CHANGED")
                    execution_path''',
'''                            raise RouterError("PRIVATE_INPUT_MANIFEST_CHANGED")
                        if record['intent'].get('colab_private_input_protocol'):
                            observed = colab_private_plan(record['intent'], raw, request_id)
                            if observed != record['intent']['colab_private_input_protocol']:
                                raise RouterError('COLAB_PRIVATE_SOURCE_BYTES_CHANGED')
                            context = self.store.job_dir(request_id) / 'colab-private-context.json'
                            body = colab_private.canonical(colab_private.router_contract(record))
                            if context.exists():
                                if colab_private.regular_bytes(context, 32768, owner_private=True) != body:
                                    raise RouterError('COLAB_PRIVATE_CONTEXT_CHANGED')
                            else:
                                colab_private.create_file(context, body)
                    execution_path''')
s = edit(name, s, '''                    if record["intent"].get("private_input_manifest_sha256"):
                        self.call(record, ["batch", "input-prepare"''',
'''                    if record["provider"] == 'kaggle' and record["intent"].get("private_input_manifest_sha256"):
                        self.call(record, ["batch", "input-prepare"''')
s = edit(name, s, '''                        for name in intent["artifacts"]:
                            args.extend(["--artifact", name])
                        submitted''',
'''                        for name in intent["artifacts"]:
                            args.extend(["--artifact", name])
                        if intent.get('colab_private_input_protocol'):
                            args.extend(['--private-input-manifest', record['private_input_manifest'],
                                '--private-input-context', str(self.store.job_dir(request_id) / 'colab-private-context.json')])
                        submitted''')
s = edit(name, s, '''                        record["adapter_job_id"] = job_id
                        self.store.save(record, {"event": "adapter_job_bound"})
                        self.effect(record, "run", self.colab_args(record, "run", "--job-id", job_id), timeout=intent["timeout"] + 120)''',
'''                        if intent.get('colab_private_input_protocol'):
                            if not colab_private.router_contract_matches(record, submitted.get('private_inputs')):
                                raise RouterError('COLAB_PRIVATE_SUBMISSION_CONTRACT_MISMATCH')
                            record['private_input_execution'] = {key: submitted[key] for key in
                                ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id', 'remote_dir', 'code_sha256')}
                            record['private_input_execution']['private_inputs'] = submitted['private_inputs']
                        record["adapter_job_id"] = job_id
                        self.store.save(record, {"event": "adapter_job_bound"})
                        self.effect(record, "run", self.colab_args(record, "run", "--job-id", job_id),
                                    timeout=480 if intent.get('colab_private_input_protocol') else intent['timeout'] + 120)''')
s = edit(name, s, '''    def finish_collection(self, record, directory):
        if record["intent"].get("private_input_manifest_sha256"):''',
'''    def finish_collection(self, record, directory):
        if record['provider'] == 'colab' and record['intent'].get('colab_private_input_protocol'):
            if record.get('outcome', {}).get('compute_succeeded') is True:
                payload = record['private_input_execution']
                if not colab_private.router_contract_matches(record, payload['private_inputs']):
                    raise RouterError('COLAB_PRIVATE_COLLECTION_BINDING')
                before_after = colab_private.regular_bytes(directory / 'artifacts' / INPUT_ATTESTATION, 65536)
                observed = colab_private.unique_json(before_after)
                expected = colab_private.attestation(payload, Path(payload['remote_dir']) / 'inputs', after=True)
                if observed != expected:
                    raise RouterError('COLAB_PRIVATE_COLLECTION_ATTESTATION')
                resources = colab_private.regular_bytes(directory / 'artifacts' / colab_private.RESOURCE_ATTESTATION, 65536)
                colab_private.verify_resource_receipt(colab_private.unique_json(resources), payload)
                record['input_verification'] = {'state': 'all_private_bytes_verified_before_and_after_child',
                    'sha256': digest(before_after), 'resource_receipt_sha256': digest(resources),
                    'resource_scope': 'scientific-child-process', 'cgroup_enforced': False}
            else:
                record['input_verification'] = {'state': 'not_confirmed', 'compute_succeeded': False}
        elif record["intent"].get("private_input_manifest_sha256"):''')
s = edit(name, s, '            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private input manifest; never inline payload chunks")\n',
'''            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private input manifest; never inline payload chunks")
            command.add_argument("--colab-private-inputs-v1", action="store_true",
                                 help="Explicit versioned CPU/60s private-file and child-process contract")
''')
s = edit(name, s, '                              private_input_manifest=args.private_input_manifest)',
             '                              private_input_manifest=args.private_input_manifest, colab_private_inputs_v1=args.colab_private_inputs_v1)')
finish(name, s)

name = 'hepta_compute_adoption.py'
s = start(name)
s = edit(name, s, '             model_sources=(), competition_sources=(), private_input_manifest=None):',
             '             model_sources=(), competition_sources=(), private_input_manifest=None, colab_private_inputs_v1=False):')
s = edit(name, s, '''        base.validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = sha(canonical(intent))
        if input_manifest_bytes is not None:''',
'''        if colab_private_inputs_v1:
            if base.colab_private.RESOURCE_ATTESTATION in names:
                raise base.RouterError('PRIVATE_RESOURCE_ATTESTATION_NAME_RESERVED')
            intent['colab_private_input_protocol'] = base.colab_private_plan(intent, input_manifest_bytes, request_id)
            names = sorted(names + [base.colab_private.RESOURCE_ATTESTATION])
            intent['artifacts'] = names
        base.validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = sha(canonical(intent))
        if input_manifest_bytes is not None and not colab_private_inputs_v1:''')
s = edit(name, s, '            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private dataset declaration")\n',
'''            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private dataset declaration")
            command.add_argument("--colab-private-inputs-v1", action="store_true",
                                 help="Explicit versioned CPU/60s private-file and child-process contract")
''')
s = edit(name, s, '                private_input_manifest=args.private_input_manifest)',
             '                private_input_manifest=args.private_input_manifest, colab_private_inputs_v1=args.colab_private_inputs_v1)')
finish(name, s)

name = 'release_dispatcher.py'
s = start(name)
s = edit(name, s, '        command.add_argument("--wall-seconds", type=int, action=_Once)\n',
'''        command.add_argument("--wall-seconds", type=int, action=_Once)
        command.add_argument("--private-input-manifest", action=_Once)
        command.add_argument("--private-input-context", action=_Once)
''')
finish(name, s)

name = 'account_launcher.py'
s = start(name)
s = edit(name, s, '    entry = configure(args.account, config)\n    state = Path(entry[\'state_dir\'])',
'''    entry = configure(args.account, config)
    private_flags = {'--private-input-manifest', '--private-input-context'}
    if any(value.split('=', 1)[0] in private_flags for value in args.args):
        if args.action != 'run' or not args.args or args.args[0] != 'submit' or not args.provision_key:
            raise ScopedProfileError('PRIVATE_INPUTS_REQUIRE_TASK_PROVISION_KEY')
        # The context cannot bind a different task to an old/default profile.
        # scoped_profile below still performs every original journal/account/
        # bound-session/profile ownership check before the adapter can submit.
        from colab_private_protocol import unique_json, regular_bytes
        contexts = []
        for position, value in enumerate(args.args):
            if value == '--private-input-context' and position + 1 < len(args.args):
                contexts.append(args.args[position + 1])
            elif value.startswith('--private-input-context='):
                contexts.append(value.split('=', 1)[1])
        if len(contexts) != 1:
            raise ScopedProfileError('PRIVATE_INPUT_CONTEXT_REQUIRED_ONCE')
        context = unique_json(regular_bytes(contexts[0], 32768, owner_private=True))
        task_id = context['router_binding']['task_id']
        if (not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}', task_id)
                or args.provision_key != 'hc-' + hashlib.sha256(task_id.encode()).hexdigest()[:40]):
            raise ScopedProfileError('PRIVATE_INPUT_PROVISION_TASK_MISMATCH')
    state = Path(entry['state_dir'])''')
finish(name, s)

name = 'bootstrap_fixed.py'
s = start(name)
s = edit(name, s, 'v13-colab-collection-decoupled-7201', 'v14-colab-private-inputs-process-v1')
s = edit(name, s, '            "reservation_retirement.py"}',
             '            "reservation_retirement.py","colab_private_protocol.py"}')
finish(name, s)

(OUT / 'colab_private_protocol.py').write_bytes((ROOT / 'colab_private_protocol.py').read_bytes())
for name in ('resource_profiles.py',):
    (OUT / name).write_bytes((ROOT / 'preimage' / name).read_bytes())
(ROOT / 'EXACT_SOURCE_DELTAS.json').write_text(json.dumps(ledger, sort_keys=True, indent=2) + '\n')
print(json.dumps({name: {'changes': len(row['edits']), 'sha256': row['after_sha256'], 'bytes': row['bytes']}
                  for name, row in ledger.items()}, sort_keys=True))
