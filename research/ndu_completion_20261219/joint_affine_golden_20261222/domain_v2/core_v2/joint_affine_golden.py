"""Fixed fit11 affine NumPy golden; no fitting, export, packet I/O or surrogate."""
import hashlib
import json
import math

from .joint_deploy import NumpyPolicy
from .joint_inference_package import fixture_rows

MODEL_BYTES = 413193
MODEL_SHA256 = "18945a192089b98a85570fe0e1337458d73ebc1754684bc3e9b1ea09fd7c245d"
DEPLOY_SHA256 = "c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26"
FIXTURE_SHA256 = "3b479f1ae1210f722e18c1bf04aaaf72096a4138bdd601286a66ab9edc756483"
FIXTURE_PARENT_SHA256 = "d3314a8fd13a1363afc39413ea81d4f01c71ea4a7b2268cdef499777c957958c"
TASK_SHA256 = "51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5"
SCHEMA = "joint-affine-golden-v2"
PROFILE = "fit11_table_domain_dt075_positive_dt100_negative_v2"
NEGATIVE_ERROR = "missing_public_transition_context:2:1.0:0"
FIELDS = ("q", "belief", "mass", "bank", "logit")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique_object(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError("nonfinite_json_constant:" + value)


def parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def check_prediction(value):
    need(type(value) is dict and set(value) == set(FIELDS), "five_prediction_fields")
    for name, size in (("q", 6), ("mass", 33), ("bank", 9)):
        need(type(value[name]) is list and len(value[name]) == size
             and all(finite(x) for x in value[name]), "finite_prediction_shape:" + name)
    need(finite(value["belief"]) and finite(value["logit"]), "finite_scalar_predictions")


def require_table_domain(public, contexts):
    missing = [(i, float(dt), int(drive)) for i, (dt, drive)
               in enumerate(zip(public["duration"], public["drive"]))
               if (float(dt), int(drive)) not in contexts]
    if missing:
        i, dt, drive = missing[0]
        raise ValueError(f"missing_public_transition_context:{i}:{dt}:{drive}")


def produce(model_raw, progress, checkpoint):
    """The existing outer owns source/runtime admission, byte I/O and finalization."""
    need(type(model_raw) is bytes and len(model_raw) == MODEL_BYTES
         and hashlib.sha256(model_raw).hexdigest() == MODEL_SHA256, "fixed_fit11_model_bytes")
    need(progress == {}, "one_affine_golden_invocation")
    progress.update(fixture_calls=0, policy_initializations=0, prediction_attempts=[],
                    domain_attempts=[], domain_membership_checks=0, table_key_rows=0,
                    positive_domain_returns=0, negative_domain_rejections=0,
                    negative_predict_calls=0,
                    prediction_returns=0, serialized_numeric_fields=0,
                    training_updates=0, reverse_calls=0, policy_exports=0,
                    ctmc_matrix_exponentials=0, packet_opens=0, cohort_reads=0)
    artifact = parse(model_raw)
    need(artifact["schema"] == "joint-policy-v1" and artifact["family"] == "affine_markov"
         and type(artifact["fit"]) is int and artifact["fit"] == 11
         and artifact["n_grid"] == 31 and artifact["public_dimensions"] == 43
         and artifact["head_dimensions"] == [85, 48, 4]
         and artifact["parameter_count"] == 6436
         and artifact["core"]["kind"] == "full_distribution_ctmc",
         "affine_fit11_85_48_4_contract")
    checkpoint()
    progress["fixture_calls"] += 1
    rows = fixture_rows(third_duration=.75)
    need(len(rows) == 14 and all(set(row) == {"public", "state"} for row in rows),
         "fourteen_dt075_public_fixture_rows")
    public = rows[0]["public"]
    need(public["id"] == "package-public-fixture"
         and public["duration"] == [.25, .5, .75, 1.5, .5, .25]
         and all(row["public"] == public for row in rows)
         and [row["state"]["tick"] for row in rows] == list(range(7)) * 2,
         "two_rebuilt_complete_public_histories")
    progress["table_key_rows"] = len(artifact["core"]["tables"])
    contexts = {(float(t["dt"]), int(t["drive"])) for t in artifact["core"]["tables"]}
    need(len(artifact["core"]["tables"]) == len(contexts) == 12
         and contexts == {(dt, d) for dt in (.25, .5, .75, 1.5) for d in (-1, 0, 1)},
         "unchanged_fit11_twelve_table_domain")
    positive_event = dict(profile="dt075", status="started", error=None)
    progress["domain_attempts"].append(positive_event)
    progress["domain_membership_checks"] += 6
    require_table_domain(public, contexts)
    positive_event["status"] = "returned"
    progress["positive_domain_returns"] += 1
    progress["fixture_calls"] += 1
    legacy = fixture_rows()
    negative_public = legacy[0]["public"]
    expected_negative = dict(public, duration=[.25, .5, 1., 1.5, .5, .25])
    need(len(legacy) == 14 and all(row["public"] == expected_negative for row in legacy),
         "original_dt100_fixture_preserved")
    negative_event = dict(profile="dt100", status="started", error=None)
    progress["domain_attempts"].append(negative_event)
    progress["domain_membership_checks"] += 6
    try:
        require_table_domain(negative_public, contexts)
    except ValueError as error:
        negative_event["error"] = dict(type=type(error).__name__, message=str(error))
        need(str(error) == NEGATIVE_ERROR, "specified_dt100_domain_rejection")
        negative_event["status"] = "expected_rejection"
        progress["negative_domain_rejections"] += 1
    else:
        raise ValueError("dt100_domain_unexpectedly_accepted")
    checkpoint()
    progress["policy_initializations"] += 1
    model = NumpyPolicy(artifact)
    predictions = []
    for index, row in enumerate(rows):
        checkpoint()
        event = dict(state_index=index, status="started", error=None)
        progress["prediction_attempts"].append(event)
        try:
            value = model.predict(row["public"], row["state"])
            check_prediction(value)
            event["status"] = "returned"
            progress["prediction_returns"] += 1
            progress["serialized_numeric_fields"] += 50
            predictions.append(dict(family="affine_markov", state_index=index, prediction=value))
        except BaseException as error:
            event["status"] = "failed"
            event["error"] = dict(type=type(error).__name__, message=str(error)[:2000])
            raise
    checkpoint()
    need(progress["prediction_returns"] == 14 and progress["fixture_calls"] == 2
         and progress["positive_domain_returns"] == progress["negative_domain_rejections"] == 1
         and progress["domain_membership_checks"] == 12 and progress["negative_predict_calls"] == 0
         and progress["serialized_numeric_fields"] == 700, "complete_affine_prediction_work")
    return dict(schema=SCHEMA, source_model_bytes=MODEL_BYTES, source_model_sha256=MODEL_SHA256,
                source_deploy_sha256=DEPLOY_SHA256, source_fixture_sha256=FIXTURE_SHA256,
                source_fixture_parent_sha256=FIXTURE_PARENT_SHA256, fixture_profile=PROFILE,
                negative_domain=dict(public=negative_public, status="expected_rejection",
                    stage="table_key_admission_before_predict", error=NEGATIVE_ERROR,
                    prediction_calls=0),
                source_task_sha256=TASK_SHA256, family="affine_markov", fit=11,
                public=public, states=[row["state"] for row in rows], predictions=predictions)
