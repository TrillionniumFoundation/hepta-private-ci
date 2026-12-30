"""Three independently charged offline calls to the unchanged qualified leaf."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from . import audit_codec
from .inputs import KNOWN, read


def write(path, raw):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as handle:
        handle.write(raw); handle.flush(); os.fsync(handle.fileno())


class AuditRunner:
    def __init__(self, paths, trajectory_seal, trajectory_seal_sha):
        self.paths = {k:Path(paths[k]) for k in ("finite_binary","finite_source_freeze","finite_qualification","finite_seal")}
        self.seal,self.seal_sha = Path(trajectory_seal),trajectory_seal_sha
        self.calls,self.failed,self.receipts = 0,False,[]

    def verify(self):
        for key,path in self.paths.items():
            _,actual = read(path,32*1024**2)
            if (actual["bytes"],actual["sha256"]) != KNOWN[key]:
                raise ValueError("offline qualified-native dependency changed")
        raw,identity = read(self.seal,131072)
        seal = json.loads(raw)
        if (identity["sha256"] != self.seal_sha or seal.get("schema") != "hepta.four-baseline-trajectories-sealed.v1"
                or seal.get("trajectory_count") != 27 or seal.get("all_actual_paths_complete") is not True
                or seal.get("new_ndu_deployment_calls") != 0):
            raise ValueError("all actual trajectories must seal before any value audit")
        for row in seal["files"].values():
            _,actual = read(row["path"],16*1024**2)
            if actual != {k:row[k] for k in actual}:
                raise ValueError("sealed actual trajectory changed")

    def call(self, raw, graph, output, deadline):
        if self.failed or self.calls >= 3 or type(raw) is not bytes or raw != audit_codec.encode(graph):
            raise ValueError("only three fixed, nonretryable offline audits are admitted")
        remaining = min(45.0,deadline-time.monotonic())
        if remaining <= 0:
            raise TimeoutError("complete experiment deadline")
        root = Path(output); root.mkdir(mode=0o700,exist_ok=False)
        write(root/"input.tsv",raw)
        process,error,parsed,timeout = None,None,None,False
        began = time.monotonic()
        try:
            self.verify()
            with (root/"input.tsv").open("rb") as inp,(root/"stdout.tsv").open("xb") as out,(root/"stderr.log").open("xb") as err:
                self.calls += 1
                process = subprocess.Popen([str(self.paths["finite_binary"])],stdin=inp,stdout=out,stderr=err)
                try:
                    process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    timeout = True; process.kill(); process.wait(timeout=5)
                finally:
                    if process.poll() is None:
                        process.kill(); process.wait(timeout=5)
            if timeout or process.returncode != 0:
                raise ValueError("offline leaf deadline or exit gate")
            if (root/"stdout.tsv").stat().st_size > 8388608 or (root/"stderr.log").stat().st_size > 1048576:
                raise ValueError("bounded original native logs")
            parsed = audit_codec.parse((root/"stdout.tsv").read_bytes(),graph,raw)
            if not parsed["numerical_gate_passed"]:
                raise ValueError("unchanged offline finite root gap gate")
            self.verify()
        except BaseException as exc:
            self.failed = True
            error = dict(type=type(exc).__name__,message=str(exc)[:1024])
        receipt = dict(schema="hepta.four-baseline-offline-native-call.v1",launch_attempt=self.calls,
            process_started=process is not None,returncode=None if process is None else process.returncode,
            timed_out=timeout,external_deadline_seconds=remaining,native_deadline_seconds=30,
            native_max_operations=10000000,process_group_inherited=True,
            wall_seconds=time.monotonic()-began,whole_tree_quiescence_requires_outer_receipt=True,
            input_sha256=hashlib.sha256(raw).hexdigest(),error=error,files={},
            leaf_stopped=process is None or process.poll() is not None,
            completed_operations=None if parsed is None else parsed["completed_operations"],
            audit_cost_not_added_to_deployed_setup=True,feedback_into_policy=False)
        for name,cap in (("input.tsv",2097152),("stdout.tsv",8388608),("stderr.log",1048576)):
            path = root/name
            if receipt["leaf_stopped"] and path.is_file():
                size = path.stat().st_size
                receipt["files"][name] = dict(bytes=size,sha256=hashlib.sha256(path.read_bytes()).hexdigest() if size <= cap else None)
        write(root/"NATIVE_RECEIPT.json",(json.dumps(receipt,indent=2,sort_keys=True,allow_nan=False)+"\n").encode())
        self.receipts.append(receipt)
        if error is not None:
            raise RuntimeError("offline audit failed; preserve original output without retry")
        return parsed,receipt
