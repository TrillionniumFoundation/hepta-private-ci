"""Three fixed storage-only cases; no QVI, encoder or head is called."""
import hashlib
import json
import numpy as np
from observation_ledger import Ledger
from observation_store import (INTENT_RESERVE, RAW_CAP, RETURN_EVENT_RESERVE,
                               RETURN_RESERVE, Store)


class InjectedWriteFailure(Store):
    def write_return_bytes(self, path, raw):
        raise OSError("Fixed storage-only write-failure injection")


def check(parent):
    rows = []
    expected = np.array([.25, -.5, 1.], dtype=np.float64)
    # Synthetic accounting counters, without allocating 64 MiB.
    first = Store(parent.root/"storage_preflight")
    ledger = Ledger(first.child("fake")); calls = []
    first.bytes_written = RAW_CAP-RETURN_RESERVE-INTENT_RESERVE-RETURN_EVENT_RESERVE+1
    try:
        ledger.call("storage_fixture", "quota", lambda: calls.append(1) or expected.copy())
    except RuntimeError as error:
        row = {"case": "quota_before_operation", "calls": len(calls),
               "entered": ledger.entered, "completed": ledger.completed, "error": str(error)}
        parent.event("storage_case_returned", **row); rows.append(row)
        if calls or ledger.entered or ledger.completed:
            raise AssertionError("Quota preflight was charged as actual computation")
    else:
        raise AssertionError("Insufficient return reservation was accepted")
    finally:
        first.close()
    second = Store(parent.root/"storage_return")
    ledger = Ledger(second.child("fake"))
    returned = ledger.call("storage_fixture", "returned", lambda: expected.copy())
    receipt = second.last_return_retention.copy()
    raw = (second.root/receipt["path"]).read_bytes()
    with np.load(second.root/receipt["path"], allow_pickle=False) as saved:
        tree = json.loads(saved["typed_tree_json"].tobytes())
        retained = saved[tree["array"]].copy()
    second.bytes_written = RAW_CAP
    try:
        second.arrays("later_caller_diagnostic", {"later": returned})
    except RuntimeError as error:
        row = {"case": "returned_bytes_precede_later_quota_failure", "original": receipt,
               "entered": ledger.entered, "completed": ledger.completed, "error": str(error)}
        parent.event("storage_case_returned", **row); rows.append(row)
        if (not receipt["bytes_retained"] or hashlib.sha256(raw).hexdigest() != receipt["sha256"]
                or not np.array_equal(retained, expected) or not np.array_equal(returned, expected)):
            raise AssertionError("A completed return was lost before a caller diagnostic")
    else:
        raise AssertionError("The fixed late quota failure did not occur")
    finally:
        second.close()
    third = InjectedWriteFailure(parent.root/"storage_failed_write")
    ledger = Ledger(third.child("fake"))
    try:
        ledger.call("storage_fixture", "write_failure", lambda: expected.copy())
    except OSError as error:
        row = {"case": "computation_completed_retention_failed", "entered": ledger.entered,
               "completed": ledger.completed, "retention_failures": ledger.return_retention_failures,
               "error": str(error)}
        parent.event("storage_case_returned", **row); rows.append(row)
        failed = ledger.return_retention_failures[0]
        if (ledger.completed != {"storage_fixture": 1} or not failed["computation_completed"]
                or failed["retention"]["bytes_retained"]
                or (third.root/failed["retention"]["path"]).exists()):
            raise AssertionError("An unpreserved return was incorrectly marked retained")
    else:
        raise AssertionError("The fixed storage failure was not surfaced")
    finally:
        third.close()
    parent.finish("RETENTION_CONTRACTS.json", {"passed": True, "cases": rows, "physical_calls": 0})
    return rows
