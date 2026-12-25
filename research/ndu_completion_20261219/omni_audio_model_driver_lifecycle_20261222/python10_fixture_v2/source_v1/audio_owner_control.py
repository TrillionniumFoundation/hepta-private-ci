"""Glue for the existing Owner. Never launches, signals, waits or reaps a process."""
from pathlib import Path
import time
from audio_mailbox import Mailbox
from audio_endpoint import PROFILE
from audio_memory import attach_memory, completed_memory
from full_common import identity, require


class AudioOwnerControl:
    def __init__(self, directory, run_id, freeze_sha, publication):
        self.box = Mailbox(directory)
        self.run_id, self.freeze_sha, self.publication = run_id, freeze_sha, publication
        self.ready = None
        self.cancel = None
        self.attached = None
        self.attached_memory = None
        self.memory_io = {}
        self.terminal_written = False
        self.terminal_value = None
        self.next_poll = 0.0

    def poll(self, actual_pid):
        now = time.monotonic()
        if now < self.next_poll:
            return None
        self.next_poll = now + 0.5
        cancel = self.box.read("CANCEL.json")
        if cancel is not None:
            value, _ = cancel
            require(set(value) == {"schema", "run_id", "reason"} and
                    value["schema"] == PROFILE + ".cancel" and value["run_id"] == self.run_id and
                    value["reason"] in ("host_cancelled", "request_deadline", "unload"),
                    "audio_cancellation_for_this_owner")
            self.cancel = cancel
            return value["reason"]
        if self.ready is None:
            ready = self.box.read("READY.json")
            if ready is not None:
                value, actual_pin = ready
                require(value["schema"] == PROFILE + ".ready" and value["run_id"] == self.run_id and
                        type(value["pid"]) is int and value["pid"] == actual_pid and
                        value["source_freeze_sha256"] == self.freeze_sha and
                        value["source_publication"] == self.publication,
                        "ready_from_the_actual_owned_child")
                self.box.write("OWNER_READY.json", {"schema": PROFILE + ".owner-ready",
                    "run_id": self.run_id, "actual_owned_pid": actual_pid, "ready": actual_pin,
                    "source_freeze_sha256": self.freeze_sha, "source_publication": self.publication})
                self.ready = ready
        if self.ready is not None and self.attached is None:
            attached = self.box.read("ATTACH.json")
            if attached is not None:
                value, attached_pin = attached
                require(set(value) == {"schema", "run_id", "ready_sha256"} and
                        value["schema"] == PROFILE + ".attach" and value["run_id"] == self.run_id and
                        value["ready_sha256"] == self.ready[1]["sha256"], "attach_same_ready_once")
                self.attached_memory = attach_memory(actual_pid, self.ready[0], self.memory_io)
                self.box.write("OWNER_ATTACHED.json", {"schema": PROFILE + ".owner-attached",
                    "run_id": self.run_id, "ready": self.ready[1], "attach": attached_pin,
                    "actual_owned_pid": actual_pid, "original_owner_observed_leader_nonterminal": True,
                    "memory": self.attached_memory})
                self.attached = attached
        return None

    def finish(self, science, worker, science_dir, parent_checks_passed):
        require(not self.terminal_written, "one_audio_owner_terminal")
        self.terminal_written = True
        if self.ready is not None:
            require(self.box.read("READY.json") == self.ready, "ready_bytes_unchanged_to_owner_terminal")
        if self.attached is not None:
            require(self.box.read("ATTACH.json") == self.attached, "attach_bytes_unchanged_to_owner_terminal")
        request = self.box.read("REQUEST.json")
        cancel = self.box.read("CANCEL.json")
        if cancel is not None:
            value, _ = cancel
            require(value["schema"] == PROFILE + ".cancel" and value["run_id"] == self.run_id,
                    "final_cancel_for_same_run")
            self.cancel = cancel
        row = science if type(science) is dict else {}
        wait = row.get("actual_wait_exit")
        descendants = row.get("descendants", {})
        terminal = (row.get("started") is True and type(wait) is int and
                    type(row.get("terminal_unreaped")) is dict and
                    descendants.get("complete") is True and descendants.get("final_waitid") == "ECHILD")
        worker = worker if type(worker) is dict else {}
        state = worker.get("audio_control_state", {})
        artifact = None
        path = Path(science_dir) / "audio_request_v1/AUDIO_REQUEST.json"
        if path.exists():
            artifact = identity(path, 2 << 20)
        passed = (terminal and parent_checks_passed is True and self.cancel is None and
                  row.get("passed") is True and row.get("timed_out") is False and
                  not row.get("errors") and descendants.get("observed") == [] and
                  worker.get("passed") is True and state.get("dispatch_attempted") is True and
                  self.attached is not None and request is not None and state.get("request") == request[1] and
                  worker.get("audio", {}).get("identity") == artifact and artifact is not None)
        memory, memory_error = None, None
        if terminal:
            try:
                memory = completed_memory(None if self.ready is None else self.ready[0], self.attached_memory, row)
            except BaseException as error:
                memory_error = {"type": type(error).__name__, "message": str(error)}
                passed = False
        value = {"schema": PROFILE + ".owner-terminal", "run_id": self.run_id,
                 "source_freeze_sha256": self.freeze_sha, "source_publication": self.publication,
                 "ready": None if self.ready is None else self.ready[1],
                 "request": None if request is None else request[1],
                 "attach": None if self.attached is None else self.attached[1],
                 "cancel": None if self.cancel is None else self.cancel[1],
                 "process_terminal_observed": terminal, "succeeded": passed,
                 "original_owned_run": row, "parent_checks_passed": parent_checks_passed is True,
                 "worker_result_passed": worker.get("passed") is True,
                 "worker_result_identity": identity(Path(science_dir) / "RESULT.json")
                    if (Path(science_dir) / "RESULT.json").is_file() else None,
                 "audio_report": artifact,
                 "consumed_token_slots": 32 if passed else None,
                 "memory": memory, "memory_error": memory_error, "memory_observation_io": self.memory_io,
                 "actual_outer_os_exit_claimed": False,
                 "scope": "same owned child actual wait and ECHILD; outer launcher/H remains separate"}
        self.terminal_value = value
        return self.box.write("OWNER_TERMINAL.json", value)

    def close(self):
        self.box.close()
