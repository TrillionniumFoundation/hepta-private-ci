"""Record real Docker exec calls while bounding retained decoded output."""
import hashlib
from pathlib import Path
import threading
import time

from host_commands import failure, require, save_json

class ExecObserver:
    def __init__(self, client, container_id, directory, limit):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)
        self.container_id = container_id
        self.limit = limit
        self.retained = 0
        self.calls = {}
        self.lock = threading.Lock()
        self.real_create = client.api.exec_create
        self.real_start = client.api.exec_start
        client.api.exec_create = self.create
        client.api.exec_start = self.start

    def create(self, container, cmd, **kwargs):
        require(container==self.container_id and len(self.calls)<32, "fixed container and exec bound")
        with self.lock:
            index = len(self.calls)
            record = {"index":index,"container":container,"cmd":cmd,"kwargs":kwargs,"state":"INTENT"}
            self.calls["pending-"+str(index)] = record
        save_json(self.directory / f"{index:02d}-create.intent.json", record)
        began = time.monotonic_ns()
        try:
            record["real_call_started"] = True
            value = self.real_create(container, cmd, **kwargs)
            record.update(state="CREATED",exec_id=value["Id"])
            with self.lock:
                self.calls.pop("pending-"+str(index))
                self.calls[value["Id"]] = record
            return value
        except BaseException as error:
            record.update(state="FAILED_OR_UNKNOWN",**failure(error))
            raise
        finally:
            record["host_call_wall_ns"] = time.monotonic_ns()-began
            save_json(self.directory / f"{index:02d}-create.receipt.json", record)

    def start(self, exec_id, detach=False, tty=False, stream=False, socket=False, demux=False):
        require(exec_id in self.calls and not socket and not demux, "observed ordinary exec")
        record = self.calls[exec_id]
        index = record["index"]
        save_json(self.directory / f"{index:02d}-start.intent.json",
                  {"exec_id":exec_id,"detach":detach,"stream_requested":stream,"tty":tty})
        if detach:
            result = self.real_start(exec_id, detach=True, tty=tty, stream=stream)
            save_json(self.directory / f"{index:02d}-start.receipt.json",
                      {"exec_id":exec_id,"state":"DETACHED_RESPONSE","response_type":type(result).__name__})
            return result

        def observed():
            began = time.monotonic_ns()
            received = 0
            saved = 0
            digest = hashlib.sha256()
            actual = None
            outcome = {"exec_id":exec_id,"state":"STARTED","wire_byte_cap_claimed":False}
            try:
                actual = self.real_start(exec_id, detach=False, tty=tty, stream=True)
                outcome["start_response_received"] = True
                with (self.directory / f"{index:02d}-output.bin").open("xb") as handle:
                    for block in actual:
                        require(isinstance(block, bytes), "actual merged Docker bytes")
                        received += len(block)
                        digest.update(block)
                        with self.lock:
                            remaining = self.limit-self.retained
                            retained = block[:max(remaining,0)]
                            self.retained += len(retained)
                        handle.write(retained)
                        handle.flush()
                        saved += len(retained)
                        require(len(block)<=remaining, "retained exec output budget exceeded")
                        yield block
                outcome["state"] = "STREAM_EOF"
            except BaseException as error:
                outcome.update(state="FAILED_OR_INCOMPLETE",**failure(error))
                raise
            finally:
                close_error = None
                if actual is not None and hasattr(actual,"close"):
                    try:
                        actual.close()
                    except BaseException as error:
                        outcome.update(state="CLOSE_FAILED_OR_INCOMPLETE",close_error=failure(error))
                        close_error = error
                outcome.update(decoded_bytes_observed=received,decoded_sha256=digest.hexdigest(),
                               retained_bytes=saved,host_observation_wall_ns=time.monotonic_ns()-began,
                               container_cpu="measured separately by persistent parent cgroup")
                save_json(self.directory / f"{index:02d}-start.receipt.json",outcome)
                if close_error is not None:
                    raise RuntimeError("actual exec stream close failed") from close_error
        return observed() if stream else b"".join(observed())
