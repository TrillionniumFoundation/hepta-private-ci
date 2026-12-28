# Read-only excerpts from the pinned installed adapter; this is not a complete executable module.
# Full original SHA256: 0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417

def run(self, job_id):
        job = self._job(job_id)
        if job["state"] != "queued":
            return self.status(job_id)
        source = RUNNER.read_text()
        if sha256(source.encode()) != job["runner_sha256"]:
            raise Conflict("runner_changed_after_submission")
        private_source = None
        if job.get('private_input'):
            private_source = Path(private.__file__).read_text()
            if sha256(private_source.encode()) != job['private_input']['contract']['protocol_sha256']:
                raise IntegrityError('private_protocol_changed_after_submission')
        phases = self._phases(job)
        provider = phases.call('provider_open', lambda: self.provider_factory(self.profile))
        try:
            if not self.ledger.claim(job_id):
                return public_job(self._job(job_id))
            job = self._job(job_id)
            phases.observe('local_dispatch_claimed', {'submit_attempts': job['submit_attempts']})
            payload = identity(job) | {"code": job["code"], "code_sha256": job["code_sha256"],
                "remote_dir": job["remote_dir"], "wall_seconds": job["wall_seconds"],
                "artifacts": job["artifacts"], "max_artifact_bytes": self.profile.max_artifact_bytes,
                "max_output_bytes": self.profile.max_output_bytes}
            if job.get('private_input'):
                payload['private_inputs'] = job['private_input']['contract']
                payload['phase_capture'] = job['private_input'].get('phase_capture')
            wrapper = (private_source + "\n" if private_source else "")
            wrapper += "_HEPTA_PAYLOAD = " + repr(payload) + "\n" + source
            event_path = self.ledger.root / f"{job_id}.iopub.jsonl"
            def record(output):
                fd = os.open(event_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, "ab") as stream:
                    stream.write(canonical(output) + b"\n")
                    stream.flush()
                    os.fsync(stream.fileno())
                # A cancellation may have arrived while the remote claim
                # directory did not yet exist. Initial cloud output is emitted
                # after that directory/status exist, so deliver the same intent.
                current = self._job(job_id)
                if current["cancel_requested_at"] and current["state"] not in TERMINAL:
                    try:
                        self._deliver_cancel(current, provider)
                    except Exception:
                        pass  # Remains requested/unknown; never claim stopped.
            try:
                if private_source is not None:
                    self._stage_private(job, payload, private_source, provider, record, phases)
                phases.call('science_wrapper_execute', lambda: provider.execute(job, wrapper, record))
            except BaseException as exc:
                self.ledger.problem(job_id, type(exc).__name__)
            return self._refresh(job_id, provider, phases)
        finally:
            phases.call('provider_disconnect', provider.close)

def _stage_private(self, job, payload, source, provider, record, phases=phase_receipts.NULL):
        declaration, stage, claim = private.contract(payload)
        # One durable Ledger.claim already fences every stage below. Existing
        # or uncertain remote state is never permission to overwrite/retry.
        def require_claim_absent():
            try:
                provider.read_bytes(str(stage / 'claim.json'))
            except FileNotFoundError:
                pass
            else:
                raise IntegrityError('private_stage_already_exists')
        phases.call('claim_absence_check', require_claim_absent)
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_stage_cancel_requested')
        with self.ledger.connection() as db:
            self.ledger.event(db, job['job_id'], 'private_stage_dispatch_intent')
        preparation = source + "\nprepare_remote(" + repr(payload) + ")\n"
        phases.call('prepare_execute', lambda: provider.execute(dict(job, wall_seconds=30), preparation, record))
        phases.call('prepare_disconnect', provider.close)  # Disconnect only; never interrupt/release.
        def verify_claim():
            observed = private.unique_json(provider.read_bytes(str(stage / 'claim.json')))
            private.require(observed == claim, 'PRIVATE_PREPARATION_IDENTITY_MISMATCH')
        phases.call('claim_verify', verify_claim)
        raw = phases.call('local_archive_verify', lambda: private.regular_bytes(
            job['private_input']['archive_path'], private.MAX_BUNDLE,
            expected=declaration['archive'], owner_private=True))
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_upload_cancel_requested')
        # Context-local optional instrumentation preserves the provider API.
        # Custom providers and old jobs still use the same two-argument call.
        with phase_receipts.bind(phases):
            phases.call('archive_upload', lambda: provider.upload_private_archive(payload, raw))
        if self._job(job['job_id'])['cancel_requested_at']:
            raise AdapterError('private_science_cancel_requested')
        with self.ledger.connection() as db:
            self.ledger.event(db, job['job_id'], 'private_archive_whole_bytes_verified',
                              declaration['archive'])

def upload_private_archive(self, payload, data):
        declaration, stage, claim = private.contract(payload)
        private.require(len(data) == declaration['archive']['bytes'] <= private.MAX_BUNDLE
                        and sha256(data) == declaration['archive']['sha256'], 'PRIVATE_UPLOAD_BYTES')
        def verify_claim():
            private.require(private.unique_json(self.read_bytes(str(stage / 'claim.json'))) == claim,
                            'PRIVATE_UPLOAD_CLAIM')
        phase_receipts.invoke('upload_claim_verify', verify_claim)
        destination = str(stage / 'inputs.zip')
        def require_archive_absent():
            try:
                self.read_bytes(destination)
            except FileNotFoundError:
                pass
            else:
                raise IntegrityError('private_upload_destination_exists')
        phase_receipts.invoke('archive_absence_check', require_archive_absent)
        # A new, explicit bounded payload API. The old 64 KiB control-message
        # method remains unchanged and is not used to carry any input chunks.
        # Standard Jupyter Contents upload: small files omit `chunk`; a
        # multipart file uses 1, 2, ..., -1. Each PUT is issued exactly once.
        # This remains the bounded authenticated Contents request path, never
        # a code payload or the separate 64 KiB control-message API.
        chunk_bytes = 1 << 20
        for offset in range(0, len(data), chunk_bytes):
            file_model = {
                'name': 'inputs.zip', 'path': destination, 'type': 'file',
                'format': 'base64',
                'content': base64.b64encode(data[offset:offset + chunk_bytes]).decode('ascii'),
            }
            if len(data) > chunk_bytes:
                file_model['chunk'] = -1 if offset + chunk_bytes >= len(data) else offset // chunk_bytes + 1
            phase_receipts.invoke('archive_put', lambda model=file_model:
                                  self.contents._request('PUT', destination, json_data=model))
        def verify_readback():
            observed = self.read_bytes(destination)
            private.require(len(observed) == len(data) and sha256(observed) == sha256(data),
                            'PRIVATE_UPLOAD_READBACK_MISMATCH')
        phase_receipts.invoke('archive_readback_verify', verify_readback)
