"""Explicit JSON CLI. Unknown outcomes are resolved by lookup, never retried here."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger import Bank


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", required=True)
    p.add_argument("action", choices=("create", "register", "lookup", "commit",
                                     "abort", "view", "export"))
    p.add_argument("--input", help="JSON input; '-' reads stdin")
    a = p.parse_args()
    value = {} if a.input is None else json.loads(
        sys.stdin.read() if a.input == "-" else Path(a.input).read_text())
    bank = Bank(a.db)
    if a.action == "create":
        bank = Bank.create(a.db, value["binding"], value["dimension"],
                           value["total_budget"], value["total_eta"])
        result = bank.view(value["binding"])
    elif a.action == "register":
        result = bank.register(value)
    elif a.action == "lookup":
        result = bank.lookup(value["operation_id"], value["plan_sha256"])
    elif a.action in ("commit", "abort"):
        result = bank.finish(value["operation_id"], value["plan_sha256"], a.action,
                             value.get("evidence"), value.get("payloads"))
    elif a.action == "view":
        result = bank.view(value["binding"], value.get("revision"),
                           value.get("bank_sha256"))
    else:
        result = bank.export()
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
