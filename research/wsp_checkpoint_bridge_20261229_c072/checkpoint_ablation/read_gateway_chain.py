"""Read bounded existing gateway/execution service status and recent error codes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time


def run(args):
    units = ("heptatrader-execution.service", "heptatrader-gateway.service")
    fields = ("Id", "LoadState", "ActiveState", "SubState", "Result", "MainPID", "ExecMainCode", "ExecMainStatus", "NRestarts")
    report = {"schema": "hepta.existing-gateway-chain-readonly.v1", "at_unix_ms": int(time.time()*1000),
              "broker_calls": 0, "service_mutations": 0, "filesystem_mutations_except_isolated_receipt": 0}
    command = ["/usr/bin/systemctl", "--user", "show", *units, "--no-pager", "--property="+",".join(fields)]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
    report["service_show_exit_code"] = result.returncode
    report["service_show_stderr_sha256"] = hashlib.sha256(result.stderr).hexdigest()
    report["services"] = []
    for block in result.stdout.decode(errors="replace").strip().split("\n\n"):
        row = {}
        for line in block.splitlines():
            key, _, value = line.partition("=")
            if key in fields and re.fullmatch("[A-Za-z0-9_.-]*", value):
                row[key] = int(value) if value.isdigit() else value
        if row:
            report["services"].append(row)
    journal = []
    for unit in units:
        command = ["/usr/bin/journalctl", "--user", "-u", unit, "-n", "6", "--no-pager", "-o", "json", "--output-fields=MESSAGE,__REALTIME_TIMESTAMP,_SYSTEMD_USER_UNIT"]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        rows = []
        for line in result.stdout.splitlines():
            entry = json.loads(line)
            message = str(entry.get("MESSAGE", ""))
            codes = sorted(set(re.findall(r"\b(?:IB_|TOOL_|SOCKET_|BROKER_|EXECUTION_)[A-Z0-9_]{1,95}\b", message)))
            item = {"at_us": entry.get("__REALTIME_TIMESTAMP"), "error_codes": codes,
                    "message_sha256": hashlib.sha256(message.encode()).hexdigest(), "message_text_redacted": True}
            match = re.search(r"Main process exited, code=([a-z-]+), status=([0-9]{1,3})/", message)
            if match:
                item["exit_kind"], item["exit_status"] = match.group(1), int(match.group(2))
            match = re.search(r"restart counter is at ([0-9]{1,12})", message)
            if match:
                item["restart_counter"] = int(match.group(1))
            rows.append(item)
        journal.append({"unit": unit, "exit_code": result.returncode, "rows": rows})
    report["journal"] = journal
    cli = Path.home()/".local/bin/heptatrader"
    report["client_entry_is_symlink"] = cli.is_symlink()
    report["client_symlink_target_basename"] = Path(os.readlink(cli)).name if cli.is_symlink() else None
    report["client_symlink_target_path_sha256"] = hashlib.sha256(os.readlink(cli).encode()).hexdigest() if cli.is_symlink() else None
    unix = Path("/proc/net/unix").read_text().splitlines()
    sockets = []
    for line in unix[1:]:
        pieces = line.split()
        if len(pieces) > 7 and "heptatrader" in pieces[-1]:
            sockets.append({"socket_basename": Path(pieces[-1]).name, "path_sha256": hashlib.sha256(pieces[-1].encode()).hexdigest(),
                            "flags": pieces[3], "type": pieces[4], "state": pieces[5]})
    report["heptatrader_unix_socket_inventory"] = sockets
    with args.output.open("x") as handle:
        json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
