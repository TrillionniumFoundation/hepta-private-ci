"""Eight source-only finite selector cases; no model or original archive decoding."""
import hashlib
import numpy as np
from usps_next512 import fixed_next_512, new_work, DOMAINS, DOMAIN_ROWS, FIELDS, ROWS, ID_BASE

NAMES = ("fixed_second_block", "old_prefix_mismatch", "raw_order_mismatch",
         "public_duplicate_old_prefix", "target_duplicate_inside_block",
         "known_raw_duplicate", "labels_do_not_select_rows", "wrong_endianness")


def fixture():
    values = np.arange(ROWS, dtype="<f8") / (ROWS + 1)
    target = np.repeat(values[:, None], 64, axis=1)
    mask = np.asarray([(r + c) % 2 == 0 for r in range(8) for c in range(8)], dtype="<f8")
    x = np.concatenate((target * mask, np.broadcast_to(mask, (ROWS, 64))), axis=1)
    data = dict(x=x, target=target, labels=np.arange(ROWS, dtype="<i8") % 10,
                ids=np.arange(ID_BASE, ID_BASE + ROWS, dtype="<i8"),
                raw_pixel_sha256=[hashlib.sha256(("synthetic/" + str(i)).encode("ascii")).hexdigest()
                                  for i in range(ROWS)])
    old = {name: data[name][:512].copy() for name in ("x", "target", "labels", "ids")}
    receipt = dict(schema="ndu.usps-train.first512-cohort.v1", source_rows=ROWS,
        selected_raw_rows=[0, 512], selected_count=512, replacement_rows=0,
        score_based_selection=False, real_holdout_qualified=False)
    for name, key in (("x", "x_sha256"), ("target", "target_sha256"),
                      ("labels", "label_sha256"), ("ids", "input_order_sha256")):
        receipt[key] = hashlib.sha256(old[name].tobytes(order="C")).hexdigest()
    deny = dict(schema="ndu.known-exposure-payload-index.v1", domains=list(DOMAINS),
        rows_by_domain=dict(zip(DOMAINS, DOMAIN_ROWS)), all_declared_sources_complete=True,
        source_before_and_after_equal=True)
    deny.update({name: [] for name in FIELDS})
    return data, deny, old, receipt


def run_cases(*, observe=None, checkpoint=lambda: None):
    assert observe is None or callable(observe)
    assert callable(checkpoint)
    results, baseline = [], None
    for name in NAMES:
        checkpoint()
        item = dict(name=name, expected_error=None, returned=False, error=None,
                    work=None, verified=False, fixture_started=True)
        results.append(item)
        if observe is not None:
            observe(item)
        data, deny, old, receipt = fixture()
        expected = None
        if name == "old_prefix_mismatch":
            old["target"][0, 0] = 0.5
            expected = "old_first512_complete_payload_match:target"
        elif name == "raw_order_mismatch":
            data["ids"][512] = ID_BASE
            expected = "fixed_original_raw_row_order"
        elif name == "public_duplicate_old_prefix":
            data["x"][512] = data["x"][0]
            expected = "next512_known_prefix_or_internal_duplicate"
        elif name == "target_duplicate_inside_block":
            data["target"][513] = data["target"][512]
            expected = "next512_known_prefix_or_internal_duplicate"
        elif name == "known_raw_duplicate":
            deny[FIELDS[0]] = [data["raw_pixel_sha256"][512]]
            expected = "next512_known_prefix_or_internal_duplicate"
        elif name == "labels_do_not_select_rows":
            data["labels"][512:1024] = (data["labels"][512:1024] + 1) % 10
        elif name == "wrong_endianness":
            data["x"] = data["x"].astype(">f8")
            expected = "exact_next512_array_layout:x"
        work, returned, error = new_work(), None, None
        item.update(expected_error=expected, work=work)
        try:
            returned = fixed_next_512(data, deny, old, receipt, work=work, checkpoint=checkpoint)
        except BaseException as caught:
            error = dict(type=type(caught).__name__, message=str(caught))
        item.update(returned=returned is not None, error=error)
        if expected is not None:
            assert error == dict(type="ValueError", message=expected)
            assert returned is None and not work["complete"] and work["first_error"] == error
            if "duplicate" in name:
                assert work["selected_rows_checked"] == 512 and work["conflicts"]
        else:
            assert error is None and work["complete"] and work["first_error"] is None
            cohort, observed = returned
            assert cohort["ids"].tolist() == list(range(4000512, 4001024))
            assert observed["selected_raw_rows"] == [512, 1024]
            assert observed["replacement_rows"] == 0 and observed["real_holdout_qualified"] is False
            assert work["hash_bytes"] == 3162112 and work["copied_bytes"] == 794624
            if baseline is None:
                baseline = observed
            else:
                for key in ("input_order_sha256", "x_sha256", "target_sha256"):
                    assert observed[key] == baseline[key]
                assert observed["label_sha256"] != baseline["label_sha256"]
        item["verified"] = True
    assert tuple(row["name"] for row in results) == NAMES
    return dict(schema="hepta.usps-next512.selection-cases.v1", cases=results,
                passed=True, model_calls=0, original_archive_reads=0,
                synthetic_fixture_only=True, provenance_authentication_tested=False)
