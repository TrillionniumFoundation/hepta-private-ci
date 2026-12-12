"""Call original cleanup with an explicit, identity-bound host-signal adapter."""
import os
from pathlib import Path
import signal

from host_commands import failure, require, save_json


def cleanup(client, container, owner, directory):
    from docker.errors import NotFound
    import swebench.harness.docker_utils as original
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    report = {"status":"NOT_COMPLETE","original_calls":0,"fallback_remove_calls":0,
              "host_signal_calls":0,"original_source_modified":False,
              "original_container_calls":[],
              "runtime_adapter":"module-local os.kill uses the pidfd held since actual container binding"}
    original_os = original.os
    require(original_os is os,"original cleanup module is not already adapted")

    class BoundSignals:
        def __getattr__(self, name):
            return getattr(original_os,name)

        def kill(self, pid, sig):
            record = {"pid":pid,"signal":int(sig),"state":"INTENT","actual_send_started":False}
            save_json(directory/"HOST_SIGNAL.intent.json",record)
            report["host_signal_calls"] += 1
            try:
                binding = owner.binding
                require(binding is not None and owner.pidfd is not None and pid==binding["pid"]
                        and sig==signal.SIGKILL,"only the held original container process may be signalled")
                actual = client.api.inspect_container(container.id)
                require(actual["Id"]==binding["container_id"] and actual["State"]["Pid"]==pid,
                        "same actual container and process")
                proc = Path("/proc")/str(pid)
                ticks = (proc/"stat").read_bytes().rsplit(b") ",1)[1].split()[19].decode()
                require(ticks==binding["start_ticks"] and (proc/"cgroup").read_text()==binding["kernel_cgroup"],
                        "same bound process generation and cgroup")
                record["actual_send_started"] = True
                signal.pidfd_send_signal(owner.pidfd,signal.SIGKILL,None,0)
                record["state"] = "RETURNED"
            except BaseException as error:
                record.update(state="REFUSED_OR_FAILED",**failure(error))
                raise
            finally:
                save_json(directory/"HOST_SIGNAL.receipt.json",record)

    class ObservedContainer:
        def __getattr__(self, name):
            return getattr(container,name)

        def call(self, name, **kwargs):
            record = {"name":name,"kwargs":kwargs,"state":"INTENT","actual_call_started":False}
            save_json(directory/(name+".intent.json"),record)
            report["original_container_calls"].append(record)
            try:
                record["actual_call_started"] = True
                value = getattr(container,name)(**kwargs)
                record["state"] = "RETURNED"
                return value
            except BaseException as error:
                record.update(state="FAILED",**failure(error))
                raise
            finally:
                save_json(directory/(name+".receipt.json"),record)

        def stop(self, timeout):
            return self.call("stop",timeout=timeout)

        def remove(self, force):
            return self.call("remove",force=force)

    try:
        actual = client.api.inspect_container(container.id)
        require(actual["Id"]==container.id and actual["Config"]["Labels"].get("hepta.operation")==owner.name,
                "cleanup only the intended created container")
        save_json(directory/"ORIGINAL.intent.json",{"container_id":container.id,
                  "source":original.cleanup_container.__code__.co_filename,"runtime_adapter":report["runtime_adapter"]})
        original.os = BoundSignals()
        report["original_calls"] = 1
        original.cleanup_container(client,ObservedContainer(),None)
        report["status"] = "ORIGINAL_RETURNED_WITH_EXPLICIT_SIGNAL_GUARD"
        report["handled_api_errors"] = sum(row["state"]=="FAILED" for row in report["original_container_calls"])
    except BaseException as error:
        report.update(status="ORIGINAL_FAILED",original_error=failure(error))
    finally:
        original.os = original_os
        save_json(directory/"ORIGINAL.receipt.json",report)

    # This independent safety cleanup cannot turn an original-helper failure into a pass.
    try:
        try:
            actual = client.api.inspect_container(container.id)
        except NotFound:
            report["container_absent"] = True
        else:
            require(actual["Id"]==container.id and actual["Config"]["Labels"].get("hepta.operation")==owner.name,
                    "fixed container identity for independent removal")
            save_json(directory/"REMOVE.intent.json",{"container_id":container.id,"force":True,"attempt":1})
            report["fallback_remove_calls"] = 1
            client.api.remove_container(container.id,force=True)
            try:
                client.api.inspect_container(container.id)
            except NotFound:
                report["container_absent"] = True
            else:
                raise RuntimeError("owned container remains after removal")
    except BaseException as error:
        report.update(status="SAFETY_REMOVAL_INCOMPLETE",removal_error=failure(error))
    finally:
        save_json(directory/"RESULT.json",report)
    require(report["status"]=="ORIGINAL_RETURNED_WITH_EXPLICIT_SIGNAL_GUARD"
            and report.get("container_absent") is True,"original cleanup or safety removal failed")
    return report
