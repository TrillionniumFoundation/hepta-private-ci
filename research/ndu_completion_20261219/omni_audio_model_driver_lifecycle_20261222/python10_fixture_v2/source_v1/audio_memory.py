"""Observed accounting for one selected model process; never a future or tree bound."""
import hashlib
import os
import stat
from full_common import require

PROFILE = "hepta.omni.single-owner-observed-memory.v1"


def positive(value, field):
    require(type(value) is int and 0 < value < 1 << 64, field)
    return value


def ready_memory(torch):
    from text_loop import resources
    require(torch.cuda.device_count() == 1, "one_actual_visible_gpu")
    process = resources(torch)  # Original 8 GiB host/13 GiB reserved observation checks.
    free, total = torch.cuda.mem_get_info(0)
    free, total = int(free), positive(int(total), "actual_gpu_capacity")
    require(0 <= free <= total, "actual_gpu_free_capacity")
    peak = max(positive(process[k], "actual_process_rss") for k in
               ("VmRSS_bytes", "VmHWM_bytes", "ru_maxrss_process_bytes"))
    charged = positive(peak + total, "memory_charge_sum")
    return {"profile": PROFILE, "kind": "ready_observation", "process": process,
            "visible_device_count": 1, "device_index": 0, "device_total_bytes": total,
            "device_free_bytes_at_observation": free, "ready_process_peak_bytes": peak,
            "charged_memory_bytes": charged, "exact_selected_model_bytes": None,
            "future_bound_claimed": False, "pre_enforced_limit_claimed": False,
            "exclusive_device_claimed": False, "shared_device_capacity_charged_in_full": True,
            "scope": "selected model process, including its shared-address-space threads; not concurrent process-tree sum"}


def attach_memory(actual_owned_pid, ready, io):
    # The original Owner calls this only with its held, observed nonterminal child.
    require(type(actual_owned_pid) is int and actual_owned_pid > 0, "actual_owned_child_pid")
    base = ready["memory"]
    require(base["profile"] == PROFILE and base["kind"] == "ready_observation" and
            ready["pid"] == actual_owned_pid, "same_ready_model_process")
    io.update(open_attempted=True, read_calls_attempted=0, read_bytes_returned=0, close_attempted=False)
    fd = os.open("/proc/" + str(actual_owned_pid) + "/status", os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    raw, reads = bytearray(), 0
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == os.geteuid(), "same_uid_proc_status")
        for _ in range(4):
            reads += 1
            io["read_calls_attempted"] += 1
            block = os.read(fd, 65537 - len(raw))
            io["read_bytes_returned"] += len(block)
            raw.extend(block)
            require(len(raw) <= 65536, "bounded_owned_proc_status")
            if not block:
                break
        else:
            raise ValueError("owned_proc_status_eof")
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_uid, before.st_mode) ==
                (after.st_dev, after.st_ino, after.st_uid, after.st_mode), "same_owned_proc_descriptor")
    finally:
        io["close_attempted"] = True
        os.close(fd)
        io["close_returned"] = True
    values = {}
    for line in raw.decode("ascii", "strict").splitlines():
        parts = line.split()
        if parts and parts[0] in ("Pid:", "VmRSS:", "VmHWM:"):
            require(parts[0] not in values, "unique_proc_status_field")
            if parts[0] == "Pid:":
                require(len(parts) == 2 and parts[1].isdigit(), "actual_proc_pid")
                values["Pid:"] = int(parts[1])
            else:
                require(len(parts) == 3 and parts[2] == "kB" and parts[1].isdigit(), "actual_proc_rss_unit")
                values[parts[0]] = positive(int(parts[1]) * 1024, "actual_proc_rss_bytes")
    require(values.get("Pid:") == actual_owned_pid and "VmRSS:" in values and "VmHWM:" in values,
            "complete_owned_proc_observation")
    host = max(base["ready_process_peak_bytes"], values["VmRSS:"], values["VmHWM:"])
    return {**base, "kind": "attach_observation", "actual_owned_pid": actual_owned_pid,
            "owner_observed_vmrss_bytes": values["VmRSS:"], "owner_observed_vmhwm_bytes": values["VmHWM:"],
            "load_observed_host_charge_bytes": host,
            "charged_memory_bytes": positive(host + base["device_total_bytes"], "attach_charge_sum"),
            "proc_status_identity": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
            "proc_status_read_calls": reads, "observation_is_not_an_atomic_future_guarantee": True}


def completed_memory(ready, attached, original_owned_run):
    if ready is None or attached is None:
        return None
    row, base = original_owned_run, ready["memory"]
    require(row.get("started") is True and type(row.get("actual_wait_exit")) is int and
            type(row.get("terminal_unreaped")) is dict and
            row.get("descendants", {}).get("complete") is True and
            row["descendants"].get("final_waitid") == "ECHILD", "memory_requires_original_wait_and_echild")
    require(base["profile"] == attached["profile"] == PROFILE and
            base["device_total_bytes"] == attached["device_total_bytes"], "same_actual_device_scope")
    peak = positive(row["reaped_children_cumulative_peak_rss_bytes"], "actual_reaped_child_peak")
    host = max(peak, attached["load_observed_host_charge_bytes"], base["ready_process_peak_bytes"])
    return {**attached, "kind": "reaped_owner_observation",
            "parent_reaped_children_peak_rss_bytes": peak, "completed_host_charge_bytes": host,
            "charged_memory_bytes": positive(host + base["device_total_bytes"], "completed_charge_sum"),
            "includes_prior_reaped_children": True, "cumulative_peak_not_incremental_or_exact_model_usage": True,
            "concurrent_process_tree_peak_claimed": False, "model_child_reaped": True,
            "descendants_rule": "further descendants enter kernel accounting only when intervening parents wait; no aggregate tree claim",
            "future_bound_claimed": False, "pre_enforced_limit_claimed": False}
