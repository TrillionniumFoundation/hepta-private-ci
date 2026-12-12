"""Own a persistent cgroup-v2 parent and read real hierarchical CPU counters."""
import hashlib
import json
import os
from pathlib import Path
import re
import time

from host_commands import failure, require, save_json

def numbers(raw):
    result = {}
    for line in raw.decode("ascii").splitlines():
        key, value = line.split()
        require(key not in result and value.isdecimal(), "unique unsigned kernel counter")
        result[key] = int(value)
    return result

def require_unit_files_absent(raw, targets):
    # The command still requires exit 0. Unlike a filtered query, a complete
    # nonempty inventory does not use systemctl's no-matches exit 1 as absence.
    require(type(raw) is bytes and 0 < len(raw) <= 4 * 1024**2,
            "complete unit-file inventory within the unchanged command output bound")
    text = raw.decode("ascii")
    require(text.endswith("\n"), "complete LF-terminated inventory")
    states = {"enabled", "enabled-runtime", "linked", "linked-runtime", "alias", "masked",
              "masked-runtime", "static", "disabled", "indirect", "generated", "transient", "bad"}
    presets = {"enabled", "disabled", "ignored", "n/a", "-"}
    suffixes = {"service", "socket", "target", "device", "mount", "automount", "swap",
                "timer", "path", "slice", "scope"}
    units = set()
    for line in text.splitlines(keepends=True):
        row = re.fullmatch(r"([A-Za-z0-9:@_.\\-]+)[ \t]+([a-z-]+)[ \t]+([a-z/-]+)[ \t]*\n", line)
        require(row is not None, "exact three-column unit-file row without header or control bytes")
        name, state, preset = row.groups()
        prefix, dot, suffix = name.rpartition(".")
        require(prefix and dot and suffix in suffixes and len(name) < 256,
                "complete systemd unit-file name")
        require(state in states and preset in presets and name not in units,
                "recognized row state/preset and unique unit-file name")
        units.add(name)
    require(len(targets) == 2 and len(set(targets)) == 2 and units.isdisjoint(targets),
            "do not adopt an existing exact unit file")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "unit_files": len(units), "exact_absent_targets": list(targets)}

class CgroupOwner:
    def __init__(self, directory, commands, run_id):
        require(re.fullmatch(r"[0-9]{1,20}", run_id) is not None, "actual workflow run identifier")
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)
        self.commands = commands
        self.name = "heptaempty" + run_id + "a1"
        self.slice = self.name + ".slice"
        self.service = self.name + ".service"
        self.path = Path("/sys/fs/cgroup") / self.slice
        self.creation_intended = False
        self.creation_confirmed = False
        self.parent_identity = None
        self.unit_generation = None
        self.slice_generation = None
        self.pidfd = None
        self.before = None
        self.binding = None

    def snapshot(self, label):
        first = self.path.stat()
        record = {"path":str(self.path), "device":first.st_dev, "inode":first.st_ino, "files":{}}
        for name in ["cpu.stat", "cgroup.events", "cgroup.stat", "cgroup.procs"]:
            raw = (self.path / name).read_bytes()
            with (self.directory / (label + "-" + name)).open("xb") as handle:
                handle.write(raw)
            record["files"][name] = {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                                    "text":raw.decode("ascii")}
        last = self.path.stat()
        require((first.st_dev,first.st_ino)==(last.st_dev,last.st_ino), "stable owned parent")
        record["cpu"] = numbers(record["files"]["cpu.stat"]["text"].encode())
        record["events"] = numbers(record["files"]["cgroup.events"]["text"].encode())
        save_json(self.directory / (label + ".json"), record)
        return record

    def start(self):
        require(Path("/sys/fs/cgroup/cgroup.controllers").is_file(), "real unified cgroup-v2 filesystem")
        require(not self.path.exists(), "new parent namespace only")
        # Listing existing units does not load an implicit slice as `show` can.
        # Absence is a precondition, never proof of ownership or permission to adopt.
        raw = self.commands.run("loaded-unit-inventory",
                ["systemctl","list-units","--all","--full","--plain","--no-legend","--no-pager",
                 self.slice,self.service], self.directory)
        require(raw.strip()==b"", "do not adopt an existing loaded unit")
        raw = self.commands.run("unit-file-inventory",
                ["systemctl","list-unit-files","--all","--full","--plain","--no-legend","--no-pager"],
                self.directory)
        inventory = require_unit_files_absent(raw, (self.slice, self.service))
        save_json(self.directory / "UNIT_FILE_INVENTORY.json", inventory)
        require(not self.path.exists(), "parent still absent before creation intent")
        save_json(self.directory / "CREATE_INTENT.json", {"slice":self.slice,"service":self.service,
                  "holder_executable":"/usr/bin/true","attempt":1})
        self.creation_intended = True
        self.commands.run("create-parent", ["sudo","-n","systemd-run","--unit="+self.service,
            "--slice="+self.slice,"--service-type=oneshot","--remain-after-exit",
            "--property=CPUAccounting=yes","--property=MemoryAccounting=yes",
            "--property=TasksAccounting=yes","/usr/bin/true"], self.directory)
        self.creation_confirmed = True
        ready = False
        for index in range(20):
            raw = self.commands.run("holder-state-"+str(index), ["systemctl","show",self.service,
                "--property=ActiveState","--property=SubState","--property=ControlGroup",
                "--property=InvocationID","--property=Slice","--property=Requires",
                "--property=After"], self.directory,timeout=2)
            properties = dict(line.split("=",1) for line in raw.decode().splitlines())
            if properties.get("ActiveState")=="active" and properties.get("SubState")=="exited":
                require(properties.get("Slice")==self.slice
                        and self.slice in properties.get("Requires","").split()
                        and self.slice in properties.get("After","").split(),
                        "actual active holder requires and follows the exact parent")
                # systemd can prune the exited service cgroup; the active slice is the meter.
                require(properties.get("ControlGroup") in {"", "/"+self.slice+"/"+self.service},
                        "holder cgroup is pruned or belongs to the exact parent")
                require(re.fullmatch(r"[0-9a-f]{32}",properties.get("InvocationID","")) is not None
                        and properties["InvocationID"]!="0"*32,
                        "actual systemd invocation generation")
                parent_raw = self.commands.run("parent-state",["systemctl","show",self.slice,
                    "--property=ActiveState","--property=SubState","--property=ControlGroup",
                    "--property=InvocationID"],self.directory,timeout=2)
                parent = dict(line.split("=",1) for line in parent_raw.decode().splitlines())
                require(parent.get("ActiveState")=="active" and parent.get("SubState")=="active"
                        and parent.get("ControlGroup")=="/"+self.slice,
                        "actual active slice owns the exact metered cgroup")
                require(re.fullmatch(r"[0-9a-f]{32}",parent.get("InvocationID","")) is not None
                        and parent["InvocationID"]!="0"*32,"actual slice invocation generation")
                self.unit_generation = properties["InvocationID"]
                self.slice_generation = parent["InvocationID"]
                stat = self.path.stat()
                self.parent_identity = (stat.st_dev,stat.st_ino)
                save_json(self.directory/"ACTUAL_PARENT_OWNER.json",{"creation_command_returned_zero":True,
                    "invocation_id":self.unit_generation,"device":stat.st_dev,"inode":stat.st_ino,
                    "slice_invocation_id":self.slice_generation,"service_properties":properties,
                    "slice_properties":parent,"service":self.service,"parent":str(self.path)})
                ready = True
                break
            time.sleep(0.1)
        require(ready, "persistent empty holder became ready within fixed bound")
        self.before = self.snapshot("BEFORE")
        require(self.before["events"].get("populated")==0, "empty parent before container creation")

    def bind(self, container):
        container.reload()
        value = container.attrs
        raw_inspect = json.dumps(value,sort_keys=True).encode()
        with (self.directory/"BIND_INSPECT.json").open("xb") as handle:
            handle.write(raw_inspect)
        identifier = container.id
        pid = value["State"]["Pid"]
        require(re.fullmatch(r"[0-9a-f]{64}",identifier) is not None and isinstance(pid,int) and pid>0,
                "actual running Docker container identity")
        require(value["HostConfig"]["CgroupParent"]==self.slice, "actual Docker parent")
        descriptor = os.pidfd_open(pid,0)
        try:
            stat_path = Path("/proc") / str(pid) / "stat"
            first = stat_path.read_bytes()
            actual_group = (stat_path.parent / "cgroup").read_bytes()
            last = stat_path.read_bytes()
            ticks_before = first.rsplit(b") ",1)[1].split()[19]
            ticks_after = last.rsplit(b") ",1)[1].split()[19]
            expected = "0::/"+self.slice+"/docker-"+identifier+".scope\n"
            require(ticks_before==ticks_after and actual_group.decode()==expected,
                    "stable kernel PID generation and exact systemd Docker scope")
            with (self.directory/"BOUND_PIDFD_INFO.txt").open("xb") as handle:
                handle.write(Path(f"/proc/self/fdinfo/{descriptor}").read_bytes())
            self.pidfd = descriptor
        finally:
            if self.pidfd is None:
                os.close(descriptor)
        self.binding = {"container_id":identifier,"pid":pid,"start_ticks":ticks_before.decode(),
                        "kernel_cgroup":actual_group.decode(),"docker_parent":self.slice,
                        "inspect_sha256":hashlib.sha256(raw_inspect).hexdigest(),
                        "kernel_pidfd_held_since_binding":True}
        save_json(self.directory / "ACTUAL_PID_BINDING.json", self.binding)

    def after_cleanup(self, client, container_name):
        from docker.errors import NotFound
        receipt = {"status":"UNQUALIFIED","physical_container_cpu_verified":False,
                   "docker_daemon_cpu":"UNKNOWN","pull_cost":"UNKNOWN","full_cost_verified":False}
        try:
            try:
                client.api.inspect_container(container_name)
            except NotFound:
                receipt["container_absent_after_original_cleanup"] = True
            else:
                raise RuntimeError("owned container still exists after original cleanup")
            after = self.snapshot("AFTER_CLEANUP")
            require(self.before is not None, "initial parent snapshot exists")
            require((self.before["device"],self.before["inode"])==(after["device"],after["inode"]),
                    "same persistent parent through original cleanup")
            require(after["events"].get("populated")==0, "parent has no remaining workload")
            delta = {}
            for key in ["usage_usec","user_usec","system_usec"]:
                before_value = self.before["cpu"][key]
                after_value = after["cpu"][key]
                require(0 <= before_value <= after_value and
                        after_value-before_value <= (2**64-1)//1000, "monotonic bounded CPU delta")
                delta[key] = after_value-before_value
            receipt.update(status="SCOPED_KERNEL_OBSERVATION",delta_usec=delta,
                           cpu_ns={name:amount*1000 for name,amount in delta.items()},
                           physical_container_cpu_verified=self.binding is not None,
                           actual_pid_binding=self.binding)
        except BaseException as error:
            receipt.update(failure(error))
            raise
        finally:
            save_json(self.directory / "CPU_RECEIPT.json",receipt)
        return receipt

    def release(self):
        try:
            if self.creation_intended:
                require(self.creation_confirmed and self.parent_identity is not None,
                        "do not release a unit whose creation/ownership is unknown")
                stat = self.path.stat()
                require((stat.st_dev,stat.st_ino)==self.parent_identity,"same owned parent generation")
                raw = self.commands.run("unit-before-release",["systemctl","show",self.service,
                    "--property=InvocationID","--value"],self.directory,timeout=2)
                require(raw.decode().strip()==self.unit_generation,"same owned unit generation")
                raw = self.commands.run("parent-before-release",["systemctl","show",self.slice,
                    "--property=ActiveState","--property=ControlGroup","--property=InvocationID"],
                    self.directory,timeout=2)
                parent = dict(line.split("=",1) for line in raw.decode().splitlines())
                require(parent.get("InvocationID")==self.slice_generation
                        and parent.get("ControlGroup")=="/"+self.slice
                        and parent.get("ActiveState")=="active","same active owned slice generation")
                require(numbers((self.path/"cgroup.events").read_bytes()).get("populated")==0,
                        "do not remove parent while workload remains")
                self.commands.run("release-parent",["sudo","-n","systemctl","stop",self.service,self.slice],
                                  self.directory,timeout=20)
        finally:
            if self.pidfd is not None:
                os.close(self.pidfd)
                self.pidfd = None
