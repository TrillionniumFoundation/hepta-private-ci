#!/usr/bin/env python3
"""Six-account router with a separate signed completed-target adoption route.

Eligibility uses current provider observations, not historical job rows.
Explicit inspection can still reconcile the original request without replay.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import re
import stat
import sys
import time

import hepta_compute_base as base
from adoption_controller import Coordinator, Layout
from adoption_security import (canonical, sha, coordinated_lock, create_private,
    json_private, read_private, verify_signed_grant)
from kaggle_adoption_target import validate_grant_scope
from kaggle_transport import AdapterError

ROUTE = "registered_completed_target_adoption"


def extended_inputs_requested(intent):
    return bool(intent.get("kaggle_internet") or intent.get("private_input_manifest_sha256")
                or any(intent.get("kaggle_" + kind + "_sources") for kind in base.INPUT_REFERENCE_KINDS))


class Store(base.Store):
    @contextmanager
    def account_lock(self, provider, account, *, timeout=120):
        if (provider, account) != ("kaggle", "tomas"):
            with super().account_lock(provider, account, timeout=timeout):
                yield
            return
        with ExitStack() as lock:
            try:
                lock.enter_context(coordinated_lock(
                    self.locks / ("account-" + sha(b"kaggle:tomas") + ".lock"), create=True))
            except AdapterError as exc:
                raise base.RouterError(exc.code) from None
            yield


class Router(base.Router):
    def __init__(self, home=None, state=None, launcher=None, *, _coordinator=None):
        layout = _coordinator.layout if _coordinator is not None else Layout.production()
        if home is not None and Path(home).absolute() != layout.home:
            raise base.RouterError("ADOPTION_ROUTER_HOME_OVERRIDE_DENIED")
        expected_state = layout.home / ".local/state/hepta-compute"
        if state is not None and Path(state).absolute() != expected_state:
            raise base.RouterError("ADOPTION_ROUTER_STATE_OVERRIDE_DENIED")
        self.home = layout.home
        self.store = Store(expected_state)
        self.launcher = launcher or base.Launcher(self.home)
        self.adoption = _coordinator or Coordinator(layout)

    def probe(self, provider, account, accelerator, wall_seconds, request_id):
        result = super().probe(provider, account, accelerator, wall_seconds, request_id)
        # An exact positive target protocol does not make an incomplete list
        # complete. Retain the original observation and label a separate route.
        if ((provider, account, accelerator) != ("kaggle", "tomas", "cpu") or
                not 1 <= wall_seconds <= 120 or not result["authenticated"] or
                result["blockers"] != ["NOTEBOOK_LIST_SCOPE"]):
            return result
        ready = self.adoption.readiness()
        result["completed_target_adoption"] = ready
        if ready.get("ready") is True:
            result["ordinary_route_blockers"] = list(result["blockers"])
            result["blockers"] = []
            result.update(ready=True, route=ROUTE, authorization_required_per_request=True,
                          target_capacity=1, target_reusable_pool=False)
        return result

    def plan(self, request_id, source, *, provider=None, account=None, accelerator="T4",
             wall_seconds=120, artifacts=(), internet=False, dataset_sources=(), kernel_sources=(),
             model_sources=(), competition_sources=(), private_input_manifest=None, colab_private_inputs_v1=False,
             colab_resource_profile=None, colab_private_inputs_cpu600_v1=False, colab_private_owned_encoder_v1=False):
        resource_fields = base.colab_resource_request(colab_resource_profile, provider,
                                                     private_input_manifest, colab_private_inputs_v1,
                                                     colab_private_inputs_cpu600_v1, colab_private_owned_encoder_v1)
        # Preserve the base transaction, with the route included in the very
        # first durable row. There is no crash window containing a legacy route.
        if not base.SAFE_ID.fullmatch(request_id): raise base.RouterError("INVALID_REQUEST_ID")
        source = Path(source)
        if not source.is_absolute() or source.is_symlink():
            raise base.RouterError("SOURCE_MUST_BE_ABSOLUTE_REGULAR_FILE")
        with source.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise base.RouterError("SOURCE_MUST_BE_ABSOLUTE_REGULAR_FILE")
            payload = stream.read(base.MAX_SOURCE + 1)
        if not payload or len(payload) > base.MAX_SOURCE: raise base.RouterError("INVALID_SOURCE_SIZE")
        if type(wall_seconds) is not int or not 1 <= wall_seconds <= 43200:
            raise base.RouterError("INVALID_TIMEOUT")
        names = sorted(set(base.artifact_name(value) for value in artifacts))
        input_manifest_bytes = None
        if private_input_manifest is not None:
            if base.INPUT_ATTESTATION in names:
                raise base.RouterError("PRIVATE_INPUT_ATTESTATION_NAME_RESERVED")
            input_manifest_bytes, input_files, input_total = base.read_private_manifest(private_input_manifest, request_id)
            names = sorted(names + [base.INPUT_ATTESTATION])
        intent = {"source_sha256":sha(payload), "timeout":wall_seconds, "accelerator":accelerator,
                  "requested_provider":provider, "requested_account":account, "artifacts":names,
                  "kaggle_internet":internet, "kaggle_private":True}
        intent.update(resource_fields)
        for kind, values in zip(base.INPUT_REFERENCE_KINDS, (dataset_sources, kernel_sources, model_sources, competition_sources)):
            references = base.input_references(values, kind)
            if references:
                intent["kaggle_" + kind + "_sources"] = references
        if input_manifest_bytes is not None:
            intent.update(private_input_manifest_sha256=sha(input_manifest_bytes),
                          private_input_files=input_files, private_input_total_bytes=input_total)
        if colab_private_inputs_v1 or colab_private_inputs_cpu600_v1 or colab_private_owned_encoder_v1:
            if base.colab_private.RESOURCE_ATTESTATION in names:
                raise base.RouterError('PRIVATE_RESOURCE_ATTESTATION_NAME_RESERVED')
            intent['colab_private_input_protocol'] = base.colab_private_plan(intent, input_manifest_bytes, request_id)
            extra = list(base.colab_owned.PREPARATION_ARTIFACTS) if colab_private_owned_encoder_v1 else []
            if set(extra).intersection(names):
                raise base.RouterError('OWNED_PREPARATION_ARTIFACT_NAME_RESERVED')
            names = sorted(names + [base.colab_private.RESOURCE_ATTESTATION] + extra)
            intent['artifacts'] = names
        base.validate_provider_intent(provider or "kaggle", intent, payload)
        fingerprint = sha(canonical(intent))
        if input_manifest_bytes is not None and not (colab_private_inputs_v1 or colab_private_inputs_cpu600_v1 or colab_private_owned_encoder_v1):
            if len(intent.get("kaggle_dataset_sources", [])) >= 50:
                raise base.RouterError("PRIVATE_INPUT_REFERENCE_LIMIT")
            guarded = base.private_input_guard({"request_id":request_id, "digest":fingerprint, "intent":intent},
                                              payload, "a" * 80 + "/hepta-input-" + "0" * 24)
            if len(base.kaggle_execution_source(guarded, "hc-" + "0" * 40, names)) > base.MAX_SOURCE:
                raise base.RouterError("EXECUTION_SOURCE_TOO_LARGE")
        with self.store.request_lock(request_id):
            try: existing = self.store.get(request_id)
            except base.RouterError as exc:
                if exc.code != "REQUEST_NOT_FOUND": raise
            else:
                if existing["digest"] != fingerprint: raise base.RouterError("REQUEST_INTENT_CONFLICT")
                return existing
            provider_key = "hc-" + sha(request_id.encode())[:40]
            evaluation = self.evaluate(provider=provider, account=account, accelerator=accelerator,
                wall_seconds=wall_seconds, request_id=provider_key)
            for candidate in evaluation["candidates"]:
                try:
                    base.validate_provider_intent(candidate["provider"], intent, payload)
                    if candidate.get("route") == ROUTE and extended_inputs_requested(intent):
                        raise base.RouterError("ADOPTION_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")
                except base.RouterError as exc:
                    candidate["blockers"].append(exc.code)
                    candidate["ready"] = False
            candidates = [x for x in evaluation["candidates"] if x["ready"]]
            if not candidates: raise base.RouterError("NO_READY_ACCOUNT", {"evaluation":evaluation})
            frozen = self.store.job_dir(request_id) / "source.py"
            base.atomic_write(frozen, payload)
            if input_manifest_bytes is not None:
                base.atomic_write(frozen.parent / "private-input-manifest.json", input_manifest_bytes)
            with self.store.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                selected = candidates[0]
                record = {"schema":"hepta-compute-job-v1", "router_version":base.VERSION + "+adoption-v1",
                    "request_id":request_id, "provider_request_id":provider_key, "provision_key":provider_key,
                    "digest":fingerprint, "provider":selected["provider"], "account":selected["account"],
                    "intent":intent, "account_identity_sha256":selected["account_identity_sha256"],
                    "execution_configuration":{"network":("enabled" if internet else "disabled") if selected["provider"] == "kaggle" else "provider_default",
                        "visibility":"private_notebook" if selected["provider"] == "kaggle" else "authenticated_account_runtime"},
                    "source":str(frozen), "state":"PLANNED", "created_at":base.now(), "updated_at":base.now(),
                    "lease_until":time.time()+900, "evaluation":evaluation, "effects":{}, "receipts":{},
                    "events":[{"at":base.now(), "event":"planned"}]}
                if input_manifest_bytes is not None:
                    record["private_input_manifest"] = str(frozen.parent / "private-input-manifest.json")
                if selected.get("route") == ROUTE:
                    ready = selected["completed_target_adoption"]
                    record["adoption"] = {"route":ROUTE, "authorization_state":"REQUIRED",
                        "target":ready["target"], "authority_sha256":ready["authority_sha256"],
                        "controller_id":ready["controller_id"], "max_artifact_bytes":65536,
                        "target_reusable_pool":False}
                base.add_kaggle_artifact_envelope(record, frozen.parent)
                db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?,?)", (request_id, fingerprint, record["provider"],
                    record["account"], record["state"], record["lease_until"], canonical(record).decode()))
            return record

    def _binding(self, record):
        return {"request_id":record["request_id"], "intent_sha256":record["digest"]}

    def _adoption_record(self, record):
        if extended_inputs_requested(record["intent"]):
            raise base.RouterError("ADOPTION_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED")
        adoption = record.get("adoption")
        if (not isinstance(adoption, dict) or adoption.get("route") != ROUTE or
                (record["provider"], record["account"], record["intent"]["accelerator"]) != ("kaggle", "tomas", "cpu") or
                record["provider_request_id"] != "hc-" + sha(record["request_id"].encode())[:40] or
                sha(canonical(record["intent"])) != record["digest"]):
            raise base.RouterError("ADOPTION_ROUTER_BINDING_CHANGED")
        return adoption

    def adoption_intent(self, request_id):
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            adoption = self._adoption_record(record)
            if record["state"] != "PLANNED" or record["effects"] or record["lease_until"] <= time.time():
                raise base.RouterError("ADOPTION_ROUTER_PLAN_NOT_ACTIVE")
            try:
                intent = self.adoption.prepare_authorization_intent(record["provider_request_id"], record["source"],
                    timeout=record["intent"]["timeout"], max_artifact_bytes=adoption["max_artifact_bytes"],
                    router_binding=self._binding(record))
                if (intent["target"] != adoption["target"] or intent["authority_sha256"] != adoption["authority_sha256"] or
                        intent["intent"]["source_sha256"] != record["intent"]["source_sha256"]):
                    raise base.RouterError("ADOPTION_ROUTER_BINDING_CHANGED")
                path = self.store.job_dir(request_id) / "mac-signing-intent.json"
                body = canonical(intent) + b"\n"
                if path.exists():
                    if read_private(path) != body: raise base.RouterError("ADOPTION_ROUTER_INTENT_CHANGED")
                else: create_private(path, body)
                return {"schema":"hepta-compute-adoption-signing-handoff-v1", "request_id":request_id,
                    "provider_request_id":record["provider_request_id"], "intent_file":str(path),
                    "intent_sha256":sha(body), "intent":intent, "authorization_state":"REQUIRED",
                    "cloud_mutation_performed":False}
            except AdapterError as exc: raise base.RouterError(exc.code) from None

    def _validate_plan_binding(self, record, plan):
        a = self._adoption_record(record)
        target = plan.get("target_identity", {})
        signed = plan.get("intent", {})
        if (plan.get("request_id") != record["provider_request_id"] or plan.get("router_binding") != self._binding(record) or
                target.get("notebook_id") != a["target"]["notebook_id"] or
                target.get("registration_sha256") != a["target"]["registration_sha256"] or
                target.get("authority_sha256") != a["authority_sha256"] or
                signed.get("source_sha256") != record["intent"]["source_sha256"] or
                signed.get("timeout_seconds") != record["intent"]["timeout"] or
                signed.get("max_artifact_bytes") != a["max_artifact_bytes"]):
            raise base.RouterError("ADOPTION_ROUTER_SIGNED_PLAN_MISMATCH")

    def authorize_adoption(self, request_id, grant_id):
        with self.store.request_lock(request_id):
            record = self.store.get(request_id)
            a = self._adoption_record(record)
            if record["state"] != "PLANNED" or record["effects"] or record["lease_until"] <= time.time():
                raise base.RouterError("ADOPTION_ROUTER_PLAN_NOT_ACTIVE")
            try:
                # Verify the router binding BEFORE the coordinator permanently
                # admits a target; a valid grant for another task cannot burn it.
                envelope, _ = json_private(self.adoption._grant_file(grant_id))
                grant = validate_grant_scope(verify_signed_grant(envelope, self.adoption._authority()), self.adoption.registration)
                if (grant["request_id"] != record["provider_request_id"] or grant["router_binding"] != self._binding(record) or
                        grant["target"] != a["target"] or grant["authority_sha256"] != a["authority_sha256"] or
                        grant["intent"]["source_sha256"] != record["intent"]["source_sha256"] or
                        grant["intent"]["timeout_seconds"] != record["intent"]["timeout"] or
                        grant["intent"]["max_artifact_bytes"] != a["max_artifact_bytes"]):
                    raise base.RouterError("ADOPTION_ROUTER_SIGNED_PLAN_MISMATCH")
                plan = self.adoption.plan(grant_id, record["source"])
                self._validate_plan_binding(record, plan)
                a.update(authorization_state="VERIFIED", grant_id=grant_id, plan_sha256=plan["plan_sha256"],
                         authorization_sha256=plan["authorization_sha256"])
                self.store.save(record, {"event":"dedicated_mac_adoption_authorization_verified"})
                return record
            except AdapterError as exc: raise base.RouterError(exc.code) from None

    def _authorized(self, record, *, allow_expired):
        a = self._adoption_record(record)
        if a.get("authorization_state") != "VERIFIED":
            raise base.RouterError("ADOPTION_MAC_AUTHORIZATION_REQUIRED")
        try:
            plan, plan_sha, _, _ = self.adoption._load_plan(record["provider_request_id"], allow_expired=allow_expired)
            self._validate_plan_binding(record, plan)
            if plan_sha != a.get("plan_sha256") or plan.get("authorization_sha256") != a.get("authorization_sha256"):
                raise base.RouterError("ADOPTION_ROUTER_SIGNED_PLAN_MISMATCH")
        except AdapterError as exc: raise base.RouterError(exc.code) from None

    def execute(self, request_id):
        # This first check never creates a remote-effect record. The call below
        # repeats all binding checks under the base execution/account locks.
        record = self.store.get(request_id)
        if record.get("adoption"):
            self._authorized(record, allow_expired=bool(record["effects"]))
        return super().execute(request_id)

    def call(self, record, args, timeout=90):
        if not record.get("adoption"): return super().call(record, args, timeout=timeout)
        self._authorized(record, allow_expired=args[:2] != ["batch", "submit"] or bool(record["effects"].get("submit")))
        if len(args) < 2 or args[0] != "batch": raise base.RouterError("ADOPTION_ROUTER_COMMAND_INVALID")
        verb, rid = args[1], record["provider_request_id"]
        def option(name, default=None):
            return args[args.index(name)+1] if name in args else default
        if verb != "account" and option("--request-id") != rid:
            raise base.RouterError("ADOPTION_ROUTER_PROVIDER_KEY_CHANGED")
        try:
            if verb == "account": return self.adoption.account()
            if verb == "submit": return self.adoption.execute(rid)
            if verb in ("status", "resume"): return self.adoption.observe(rid, resume=verb == "resume")
            if verb == "logs": return self.adoption.logs(rid, cursor=option("--cursor"), limit=int(option("--limit", "65536")))
            if verb == "artifacts": return self.adoption.collect(rid, max_bytes=int(option("--max-bytes", "65536")))
            raise base.RouterError("ADOPTION_ROUTER_COMMAND_UNSUPPORTED")
        except AdapterError as exc:
            details = {}
            cursor = exc.details.get("next_cursor")
            if exc.code == "LOG_REPLACED" and isinstance(cursor, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}:\d+", cursor):
                details["next_cursor"] = cursor
            raise base.RouterError(exc.code, details) from None

    def collect(self, request_id, max_bytes=64 * 1024 * 1024):
        record = self.store.get(request_id)
        if not record.get("adoption"): return super().collect(request_id, max_bytes=max_bytes)
        a = self._adoption_record(record)
        if type(max_bytes) is not int or max_bytes < 1: raise base.RouterError("INVALID_COLLECTION_BYTE_LIMIT")
        # A caller may impose a lower cap; it can never raise the signed cap.
        budget = min(max_bytes, a["max_artifact_bytes"])
        self._authorized(record, allow_expired=True)
        if record["state"] == "COLLECTED":
            with self.store.request_lock(request_id), self.store.account_lock("kaggle", "tomas"):
                record = self.store.get(request_id)
                try: self.adoption.collect(record["provider_request_id"], max_bytes=budget)
                except AdapterError as exc: raise base.RouterError(exc.code) from None
                output = record.get("outputs", {})
                expected_root = self.store.job_dir(request_id) / "outputs"
                if output.get("directory") != str(expected_root): raise base.RouterError("RETAINED_OUTPUT_DIRECTORY_UNVERIFIED")
                total = 0
                for item in list(output.get("files", [])) + list(output.get("logs", {}).values()):
                    path = Path(item.get("path", ""))
                    if not path.is_absolute() or expected_root not in path.parents:
                        raise base.RouterError("RETAINED_OUTPUT_PATH_UNSAFE")
                    try: body = read_private(path, limit=budget)
                    except AdapterError as exc: raise base.RouterError(exc.code) from None
                    if len(body) != item.get("bytes") or sha(body) != item.get("sha256"):
                        raise base.RouterError("RETAINED_OUTPUT_INTEGRITY_MISMATCH")
                    if "name" in item: total += len(body)
                if total > budget: raise base.RouterError("ARTIFACT_COLLECTION_LIMIT")
                return record
        return super().collect(request_id, max_bytes=budget)


def parser():
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Adoption order: plan (REQUIRED) -> adoption-intent -> Mac hepta-kaggle-authorize -> "
        "ROG import-authorization -> authorize-adoption (VERIFIED) -> execute -> inspect/collect. "
        "One registered CPU target permits one new frozen request permanently."))
    parser.add_argument("--version", action="version", version=base.VERSION + "+adoption-v1")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("evaluate", "plan"):
        command = commands.add_parser(name)
        command.add_argument("--provider", choices=base.PROVIDERS)
        command.add_argument("--account")
        command.add_argument("--accelerator", choices=("T4", "cpu"), default="T4")
        command.add_argument("--timeout", type=int, default=120)
        command.add_argument("--json", action="store_true", help="JSON is always emitted")
        if name == "plan":
            command.add_argument("--request-id", required=True)
            command.add_argument("--source", type=Path, required=True)
            command.add_argument("--artifact", action="append", default=[])
            command.add_argument("--internet", action="store_true", help="Explicitly allow network access for this frozen Kaggle task")
            for label in base.INPUT_REFERENCE_KINDS:
                command.add_argument("--" + label + "-source", action="append", default=[])
            command.add_argument("--private-input-manifest", type=Path, help="Complete task-owned private dataset declaration")
            command.add_argument("--colab-resource-profile", choices=(base.resources.PUBLIC_ML, base.resources.PRIVATE_CPU600, base.resources.PRIVATE_OWNED_ENCODER),
                                 help="Closed public-ML, private CPU600 or independent owned-provider1560 resource contract")
            command.add_argument("--colab-private-inputs-v1", action="store_true",
                                 help="Explicit versioned CPU/60s private-file and child-process contract")
            command.add_argument("--colab-private-inputs-cpu600-v1", action="store_true",
                                 help="Independent private CPU600/16GiB-AS contract; requires its named resource profile")
            command.add_argument("--colab-private-owned-encoder-v1", action="store_true",
                                 help="Independent owned preparation900 + private science600; parent1560")
    for name in ("plan-close-private-stage-cpu600", "close-private-stage-cpu600", "inspect-close-private-stage-cpu600",
                 "plan-close-private-stage-cpu600-current-v2", "close-private-stage-cpu600-current-v2",
                 "inspect-close-private-stage-cpu600-current-v2"):
        command = commands.add_parser(name)
        command.add_argument("--request-id", required=True)
        if name not in ("plan-close-private-stage-cpu600", "plan-close-private-stage-cpu600-current-v2"):
            command.add_argument("--expected-plan-sha256", required=True)
    for name in ("execute", "inspect", "collect", "adoption-intent", "authorize-adoption", "retire-private-stage-absent"):
        help_text = {"adoption-intent":"Export the frozen intent for the current Mac to sign",
                     "authorize-adoption":"Verify the transported Mac signature and freeze the provider plan"}.get(name)
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--request-id", required=True)
        if name == "collect": command.add_argument("--max-bytes", type=int, default=64 * 1024 * 1024)
        if name == "authorize-adoption": command.add_argument("--grant-id", required=True)
    from hepta_compute_batch import add_parsers
    add_parsers(commands)
    return parser


def main(argv=None, *, _router=None):
    os.umask(0o077)
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        args = parser().parse_args(argv)
        router = _router or Router()
        if args.command.startswith("batch-"):
            from hepta_compute_batch import dispatch
            out = dispatch(router, args)
        elif args.command in ("plan-close-private-stage-cpu600", "close-private-stage-cpu600", "inspect-close-private-stage-cpu600",
                 "plan-close-private-stage-cpu600-current-v2", "close-private-stage-cpu600-current-v2",
                 "inspect-close-private-stage-cpu600-current-v2"):
            out = router.cpu600_stage_close(args.command, args.request_id, getattr(args, "expected_plan_sha256", None))
        elif args.command == "adoption-intent": out = router.adoption_intent(args.request_id)
        elif args.command == "authorize-adoption": out = router.authorize_adoption(args.request_id, args.grant_id)
        elif args.command == "evaluate":
            out = router.evaluate(provider=args.provider, account=args.account, accelerator=args.accelerator, wall_seconds=args.timeout)
        elif args.command == "plan":
            out = router.plan(args.request_id, args.source, provider=args.provider, account=args.account,
                accelerator=args.accelerator, wall_seconds=args.timeout, artifacts=args.artifact,
                internet=args.internet, dataset_sources=args.dataset_source, kernel_sources=args.kernel_source,
                model_sources=args.model_source, competition_sources=args.competition_source,
                private_input_manifest=args.private_input_manifest, colab_private_inputs_v1=args.colab_private_inputs_v1,
                colab_resource_profile=args.colab_resource_profile,
                              colab_private_inputs_cpu600_v1=args.colab_private_inputs_cpu600_v1,
                               colab_private_owned_encoder_v1=args.colab_private_owned_encoder_v1)
        elif args.command == "execute": out = router.execute(args.request_id)
        elif args.command == "inspect": out = router.inspect(args.request_id)
        elif args.command == "retire-private-stage-absent": out = router.retire_private_stage_absent(args.request_id)
        else: out = router.collect(args.request_id, max_bytes=args.max_bytes)
        print(canonical({"ok":True, "result":out}).decode())
        return 0
    except (base.RouterError, AdapterError) as exc:
        print(canonical({"ok":False, "error":{"code":exc.code, "details":exc.details if isinstance(exc, base.RouterError) else {}}}).decode())
        return 2
    except Exception as exc:
        print(canonical({"ok":False, "error":{"code":"ADOPTION_ROUTER_LOCAL_FAILURE", "type":type(exc).__name__}}).decode())
        return 3


if __name__ == "__main__": raise SystemExit(main())
