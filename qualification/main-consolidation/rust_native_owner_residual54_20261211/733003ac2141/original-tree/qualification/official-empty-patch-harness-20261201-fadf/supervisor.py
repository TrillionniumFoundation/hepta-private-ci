"""Supervise one immutable-image empty-patch task and close its kernel meter."""
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import signal
import sys
import time

from cgroup_owner import CgroupOwner
from fixed_inputs import load_inputs
from host_commands import CommandOwner, failure, require, save_json
from runtime_code import observe
from safe_cleanup import cleanup

def main():
    require(len(sys.argv)==6, "input, official source, output, run id, and enclosing deadline")
    inputs, official, output = [Path(value).resolve() for value in sys.argv[1:4]]
    run_id = sys.argv[4]
    deadline = float(sys.argv[5])
    require(math.isfinite(deadline) and 0 < deadline-time.monotonic() <= 2100, "original enclosing budget")
    require(sys.platform=="linux" and platform.machine()=="x86_64", "fixed Linux x86_64 worker")
    output.mkdir(mode=0o700)
    started = time.monotonic_ns()
    cpu_started = time.process_time_ns()
    result = {"status":"NOT_COMPLETE","task_assigned":1,"task_replacements":0,
              "source_scope":"original official helpers; run_instance is not called",
              "external_model_calls":0,"scientific_admission":"BLOCKED","full_physical_costs_verified":False,
              "docker_daemon_cpu":"UNKNOWN","pull_wire_bytes_and_internal_retries":"UNKNOWN"}
    environment = {key:os.environ[key] for key in ["PATH","LD_LIBRARY_PATH","LANG","LC_ALL"] if key in os.environ}
    environment.update(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1")
    commands = CommandOwner(output/"host-commands",environment,deadline-120)
    client = None
    container = None
    container_create_intended = False
    labels = None
    image = None
    owner = None
    exit_code = 1
    phase = "work"
    def alarm(signum, frame):
        raise TimeoutError("fixed "+phase+" deadline reached")
    signal.signal(signal.SIGALRM,alarm)
    try:
        require(deadline-120 > time.monotonic(),"cleanup interval must remain available")
        signal.setitimer(signal.ITIMER_REAL,deadline-120-time.monotonic())
        baseline, frozen, spec_data, eval_bytes = load_inputs(inputs,official)
        limits = baseline["resource_proposal"]
        require(limits["whole_stage_timeout_seconds"]==2100 and limits["cleanup_reserve_seconds"]==120,
                "fixed total and cleanup-reserved budgets")
        save_json(output/"FROZEN_TASK.json", {"physical_row":1957,
                  "original_instance_id":baseline["original_first_panel_row"]["instance_id"],
                  "spec":spec_data,"eval_sha256":hashlib.sha256(eval_bytes).hexdigest(),
                  "empty_patch_sha256":baseline["patch"]["sha256"]})
        sys.path.insert(0,str(official))
        import docker
        from docker.errors import ImageNotFound, NotFound
        client = docker.DockerClient(base_url="unix:///var/run/docker.sock",version="1.45",timeout=10)
        info = client.info()
        version = client.version()
        save_json(output/"DOCKER_RUNTIME.json", {"info":{key:info.get(key) for key in
            ["ID","DockerRootDir","CgroupDriver","CgroupVersion","OSType","Architecture","KernelVersion","NCPU","MemTotal"]},
            "version":version,"actual_api_version":client.api._version})
        require(info.get("CgroupDriver")=="systemd" and str(info.get("CgroupVersion"))=="2"
                and info.get("OSType")=="linux", "real systemd cgroup-v2 Docker owner")
        root_free = shutil.disk_usage(info["DockerRootDir"]).free
        save_json(output/"RESOURCES_BEFORE.json",{"docker_filesystem_free_bytes":root_free,"limits":limits})
        require(root_free>=limits["minimum_initial_docker_filesystem_free_bytes"], "original Docker disk admission")
        owner = CgroupOwner(output/"cpu-owner",commands,run_id)
        try:
            client.containers.get(owner.name)
        except NotFound:
            pass
        else:
            raise RuntimeError("fixed owned container name already exists")
        # Prove the real owner primitive before the expensive image pull.
        owner.start()
        for name in ["cpuinfo","meminfo"]:
            with (Path("/proc")/name).open("rb") as handle:
                raw = handle.read(1024**2+1)
            require(len(raw)<=1024**2,"bounded real worker inventory")
            with (output/("HOST_"+name)).open("xb") as handle:
                handle.write(raw)
        reference = baseline["image"]["immutable_reference"]
        try:
            prior = client.images.get(reference)
        except ImageNotFound:
            result["exact_image_before_pull"] = "NOT_PRESENT"
        else:
            result["exact_image_before_pull"] = {"id":prior.id,"repo_digests":prior.attrs.get("RepoDigests")}
        result["individual_layer_cache_before_pull"] = "UNKNOWN"
        commands.run("pull-fixed-image",["docker","--host","unix:///var/run/docker.sock","pull","--quiet",reference],output,
                     timeout=limits["pull_timeout_seconds"])
        image = client.images.get(reference)
        save_json(output/"ACTUAL_IMAGE.json",image.attrs)
        expected_repository_digest = reference.removeprefix("docker.io/")
        require(image.id==baseline["image"]["config"]["digest"]
                and image.attrs["RootFS"].get("Type")==baseline["image"]["rootfs"]["type"]
                and image.attrs["RootFS"].get("Layers")==baseline["image"]["rootfs"]["diff_ids"]
                and expected_repository_digest in [item.removeprefix("docker.io/")
                    for item in image.attrs.get("RepoDigests",[])]
                and image.attrs.get("Os")=="linux" and image.attrs.get("Architecture")=="amd64",
                "actual config, complete rootfs, manifest digest, and platform")
        require(not image.attrs["Config"].get("Volumes") and not image.attrs["Config"].get("Entrypoint"),
                "no undeclared image volume or entrypoint")
        labels = {"hepta.operation":owner.name,"hepta.testspec":baseline["generated_members"]["TEST_SPEC.json"]["sha256"],
                  "hepta.patch":baseline["patch"]["sha256"],"hepta.qualification":"controlled-empty-baseline"}
        labels = {**(image.attrs["Config"].get("Labels") or {}),**labels}
        options = {"image":reference,"command":["tail","-f","/dev/null"],"detach":True,"name":owner.name,
                   "user":"root","working_dir":"/testbed","platform":"linux/amd64","labels":labels,
                   "network_mode":"none","nano_cpus":limits["container_nano_cpus"],
                   "mem_limit":limits["container_memory_bytes"],"memswap_limit":limits["container_memory_swap_bytes"],
                   "pids_limit":limits["pids_limit"],"privileged":False,"cap_drop":["ALL"],
                   "security_opt":["no-new-privileges:true"],"cgroup_parent":owner.slice}
        save_json(output/"CREATE_CONTAINER_INTENT.json",options)
        container_create_intended = True
        container = client.containers.create(**options)
        save_json(output/"CREATE_CONTAINER_RESPONSE.json",{"container_id":container.id,"name":container.name})
        container.start()
        container.reload()
        actual = container.attrs
        save_json(output/"RUNNING_CONTAINER.json",actual)
        host = actual["HostConfig"]
        require(actual["Config"]["Labels"]==labels and actual["Image"]==image.id and not actual["Mounts"]
                and host["NetworkMode"]=="none" and host["NanoCpus"]==limits["container_nano_cpus"]
                and host["Memory"]==limits["container_memory_bytes"]
                and host["MemorySwap"]==limits["container_memory_swap_bytes"]
                and host["PidsLimit"]==limits["pids_limit"] and host["Privileged"] is False
                and host["CapDrop"]==["ALL"] and host["SecurityOpt"]==["no-new-privileges:true"]
                and not host.get("DeviceRequests") and not host.get("Binds"), "actual fixed runtime resources")
        owner.bind(container)
        child = Path(__file__).with_name("evaluator_worker.py")
        commands.run("original-evaluator", [sys.executable,"-B",str(child),str(inputs),str(official),
                     str(output/"worker"),container.id],output,
                     timeout=limits["adapter_timeout_seconds"],accepted=(0,1))
        worker = json.loads((output/"worker"/"RESULT.json").read_bytes())
        result["worker"] = worker
        result["status"] = worker["status"]
        result["actual_worker_returncode"] = commands.records[-1]["returncode"]
        exit_code = 0 if worker["status"]=="EXPECTED_EMPTY_BASELINE_OBSERVED" and result["actual_worker_returncode"]==0 else 1
        if worker["status"]=="EXPECTED_EMPTY_BASELINE_OBSERVED" and result["actual_worker_returncode"]!=0:
            result["status"] = "WORKER_EXIT_INCOMPLETE"
    except BaseException as error:
        result.update(status="FAILED_OR_INCOMPLETE",**failure(error))
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        phase = "cleanup"
        if deadline > time.monotonic():
            signal.setitimer(signal.ITIMER_REAL,deadline-time.monotonic())
        commands.deadline = deadline  # The reserved interval is available only to cleanup commands.
        if owner is not None and owner.creation_intended and client is not None:
            try:
                result["container_create_intended"] = container_create_intended
                result["container_recovery_state"] = "NOT_ATTEMPTED"
                if container is None and container_create_intended:
                    require(owner.creation_confirmed and owner.parent_identity is not None,
                            "unknown owner cannot recover an uncertain container create")
                    current = owner.path.stat()
                    require((current.st_dev,current.st_ino)==owner.parent_identity,
                            "same parent generation before container recovery")
                    from docker.errors import NotFound
                    try:
                        recovered = client.containers.get(owner.name)
                    except NotFound:
                        result["container_recovery_state"] = "ABSENT"
                    else:
                        actual = recovered.attrs
                        save_json(output/"RECOVERY_INSPECT.json",actual)
                        require(labels is not None and image is not None
                                and actual["Config"]["Labels"]==labels and actual["Image"]==image.id
                                and actual["HostConfig"]["CgroupParent"]==owner.slice
                                and actual["Name"]=="/"+owner.name,
                                "uncertain creation must match the complete fixed operation identity")
                        container = recovered
                        result["container_recovery_state"] = "MATCHED_FIXED_CREATE_INTENT"
                if container is not None:
                    result["cleanup"] = cleanup(client,container,owner,output/"cleanup")
            except BaseException as error:
                result.update(status="CLEANUP_INCOMPLETE",cleanup_error=failure(error))
                if container is None and container_create_intended:
                    result["container_recovery_state"] = "REFUSED_OR_UNKNOWN"
                exit_code = 1
            try:
                result["container_cpu"] = owner.after_cleanup(client,owner.name)
                if exit_code==0:
                    require(result["container_cpu"]["physical_container_cpu_verified"],"successful run needs actual PID-bound CPU")
            except BaseException as error:
                result.update(status="METER_INCOMPLETE",meter_error=failure(error))
                exit_code = 1
            try:
                owner.release()
            except BaseException as error:
                result.update(status="RELEASE_INCOMPLETE",release_error=failure(error))
                exit_code = 1
        if client is not None:
            try:
                client.close()
            except BaseException as error:
                result.update(status="CLIENT_CLOSE_INCOMPLETE",close_error=failure(error))
                exit_code = 1
        try:
            result["loaded_code_observation"] = observe(output/"loaded-code")
        except BaseException as error:
            result.update(status="CODE_OBSERVATION_INCOMPLETE",code_error=failure(error))
            exit_code = 1
        result.update(supervisor_wall_ns=time.monotonic_ns()-started,
                      supervisor_self_cpu_ns=time.process_time_ns()-cpu_started,
                      host_commands=commands.records,
                      cost_rule="wall spans nest; wait4 child CPU excludes daemon/container; container CPU is separate",
                      source_after_required_by_outer_qualifier=True)
        signal.setitimer(signal.ITIMER_REAL,0)
        if time.monotonic()>=deadline:
            result["status"] = "ENCLOSING_DEADLINE_EXCEEDED"
            exit_code = 1
        save_json(output/"RESULT.json",result)
        print(json.dumps({"status":result["status"],"task_assigned":1,
                          "scientific_admission":"BLOCKED","full_physical_costs_verified":False}))
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
