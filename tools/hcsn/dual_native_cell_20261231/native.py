"""Explicit reuse of two retained HIA image generations; no compile/evaluate/adopt calls."""
import importlib
import inspect
from pathlib import Path
import platform
import subprocess
import sys
from .calls import KERNELS, validate_call
from .common import canonical, digest, fail_save, identity, save, sha, syncdir, write_bytes


PIN = "4959d90065628ef211531e7272e74d4f980d11b3"
INSTALLATION = dict(
    backend_sha256="5446ab62b956d27670654321afffeedb9d973990ec44dc1453ab16be7b40728c",
    catalog_sha256="e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
    worker_sha256="a3745b9c1d5814fe0b4511d46a3390560c9a42a7e7fb98d1fcdd8d510240a7cc")


def selected_service(hepta):
    root = Path(hepta).resolve(strict=True)
    commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(root), "status", "--porcelain",
                                    "--untracked-files=no"], text=True)
    if commit != PIN or dirty:
        raise ValueError("exact unchanged Hepta installation required")
    if platform.python_version() != "3.14.4" or platform.machine() != "x86_64":
        raise ValueError("frozen environment differs")
    for name, module in tuple(sys.modules.items()):
        if name == "hepta" or name.startswith("hepta."):
            filename = getattr(module, "__file__", None)
            if filename and not Path(filename).resolve().is_relative_to(root/"hepta"):
                raise ValueError("foreign Hepta namespace already loaded")
    sys.path.insert(0, str(root))
    module = importlib.import_module("hepta.hia_agent_service")
    if Path(inspect.getfile(module)).resolve() != root/"hepta/hia_agent_service.py":
        raise ValueError("selected service source differs")
    return module


def tree_manifest(directory):
    directory = Path(directory)
    result = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("service state symlinks are not admitted")
        if path.is_file():
            result[str(path.relative_to(directory))] = identity(path.read_bytes())
    return result


def check_closed(result):
    if (type(result) is not dict or result.get("closed") is not True or result.get("state") != "closed"
            or result.get("active") != [] or result.get("blocked") != []
            or result.get("released") != ["kernel"]):
        raise RuntimeError("the new owner did not close completely")


class NativePair:
    def __init__(self, hepta, workdir, service_roots, service_manifests, slots, runtime, phase, schedule):
        self.directory = Path(workdir)
        self.directory.mkdir(parents=True, exist_ok=False)
        syncdir(self.directory.parent)
        self.runtime = digest(runtime)
        self.phase, self.schedule, self.sequence = phase, list(schedule), 0
        self.fenced = False
        self.services, self.owners, self.leases = {}, {}, {}
        if phase not in ("main", "cold") or len(schedule) != (9 if phase == "main" else 6):
            raise ValueError("fixed new invocation schedule required")
        save(self.directory/"OPEN_INTENT.json", dict(runtime=runtime, phase=phase,
            schedule=self.schedule, build_native_budget=0, core_vm_budget=0))
        try:
            module = selected_service(hepta)
            for role in ("memory", "stopping"):
                state = Path(service_roots[role]).resolve(strict=True)
                if tree_manifest(state) != service_manifests[role]:
                    raise ValueError("full retained service checkpoint differs")
                service = module.HIAAgentService(state)
                self.services[role] = service
                if service.identities != INSTALLATION:
                    raise ValueError("selected installation differs")
                # This plan selects the original host journal with native numerical kernels.
                # A native journal/alternate compiler profile needs separate accounting.
                if any(getattr(service, name, None) is not None for name in
                        ("producer", "scalar_call_execution", "hosted_scalar", "typed_workspace",
                         "complete_pipeline_source", "_candidate_budget", "_slot_ledger", "_slot_result")):
                    raise ValueError("undeclared service execution selection")
                slot = slots[role]
                if slot["name"] != KERNELS[role]["slot"]:
                    raise ValueError("retained slot is outside the fixed numerical role")
                actual = service.store.db.execute("SELECT * FROM slots WHERE name=?", (slot["name"],)).fetchone()
                if actual is None or dict(actual) != slot["row"]:
                    raise ValueError("retained active slot changed")
                version = service.store.db.execute("SELECT artifact FROM versions WHERE slot=? AND generation=?",
                                                  (slot["name"], slot["generation"])).fetchone()
                if version is None or canonical(__import__("json").loads(version[0])) != canonical(slot["artifact"]):
                    raise ValueError("retained full image reference differs")
                image = service.store.get(slot["artifact"])[0]
                if sha(image) != KERNELS[role]["image"]:
                    raise ValueError("retained numerical image bytes differ")
                owner_name = "dual-cell-v1/"+self.runtime[:16]+"/"+phase+"/"+role
                if service.store.db.execute("SELECT 1 FROM hia_owned_lease_owners_v1 WHERE owner=?",
                                            (owner_name,)).fetchone():
                    raise RuntimeError("this phase owner already exists; inspect, do not replay")
                owner = service.owned_slot_leases(owner_name, dict(schema="hepta.dual-cell-session.v1",
                    runtime=runtime, phase=phase, role=role, schedule=self.schedule,
                    retained_image=slot["artifact"], reused_image_no_build=True))
                self.owners[role] = owner
                if owner._transition is not None:
                    raise ValueError("undeclared native journal transition")
                acquired = owner.acquire("kernel", slot["name"], expected_generation=slot["generation"],
                                         expected_artifact=slot["artifact"])
                self.leases[role] = acquired
                save(self.directory/(role+".ACQUIRED.json"), acquired)
            save(self.directory/"OPEN_DONE.json", dict(runtime=runtime, phase=phase, installation=INSTALLATION,
                leases=self.leases, new_build_native=0, new_core_vm=0))
        except BaseException as error:
            self.fenced = True
            fail_save(self.directory/"OPEN_FAILURE.json", error)
            try:
                self.close()
            except BaseException as cleanup:
                error.add_note("open cleanup also failed: "+repr(cleanup))
            raise

    def invoke(self, role, arguments, key):
        if self.fenced or role not in self.owners:
            raise RuntimeError("new native pair is fenced or closed")
        if self.sequence >= len(self.schedule) or self.schedule[self.sequence] != dict(role=role, key=key):
            raise ValueError("request differs from next frozen owned invocation")
        if type(arguments) is not tuple or len(arguments) != len(KERNELS[role]["kinds"]):
            raise ValueError("complete typed byte arguments required")
        if any(type(x) is not bytes or len(x) > 8192 for x in arguments):
            raise ValueError("bounded immutable native bytes required")
        sequence = self.sequence+1
        directory = self.directory/"calls"/format(sequence, "04d")
        try:
            directory.mkdir(parents=True, exist_ok=False)
            syncdir(directory.parent)
            for index, raw in enumerate(arguments):
                write_bytes(directory/("input_"+str(index)+".bin"), raw)
            save(directory/"INTENT.json", dict(runtime=self.runtime, phase=self.phase, sequence=sequence,
                role=role, key=key, lease=self.leases[role], inputs=[identity(x) for x in arguments]))
            self.sequence = sequence
            receipt = self.owners[role].invoke("kernel", key, KERNELS[role]["function"],
                                             [dict(bytes_hex=x.hex()) for x in arguments])
            save(directory/"RECEIPT.json", receipt)
            buffers = receipt.get("buffers")
            if type(buffers) is not list or len(buffers) != len(arguments):
                raise ValueError("complete actual returned buffers required")
            returned = []
            for index, item in enumerate(buffers):
                data = self.services[role].store.get(item["artifact"])[0]
                write_bytes(directory/("returned_"+str(index)+".bin"), data)
                returned.append(data.hex())
            record = dict(schema="hepta.dual-cell-owned-call.v1", role=role,
                runtime=self.runtime, key=key, lease=self.leases[role], receipt=receipt,
                inputs_hex=[x.hex() for x in arguments], returned_hex=returned)
            validate_call(record, role=role, runtime=self.runtime, key=key, arguments=arguments,
                          expected_lease=self.leases[role])
            save(directory/"COMPLETE.json", record)
            return record
        except BaseException as error:
            self.fenced = True
            fail_save(directory/"EXCEPTION.json", error)
            raise

    def close(self):
        self.fenced = True
        primary = None
        for role in ("memory", "stopping"):
            owner = self.owners.pop(role, None)
            if owner is not None:
                try:
                    result = owner.close()
                    save(self.directory/(role+".CLOSED.json"), result)
                    check_closed(result)
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        primary.add_note("additional owner close failure: "+repr(error))
            service = self.services.pop(role, None)
            if service is not None:
                try:
                    service.close()
                except BaseException as error:
                    if primary is None:
                        primary = error
                    else:
                        primary.add_note("additional service close failure: "+repr(error))
        if primary is not None:
            raise primary
