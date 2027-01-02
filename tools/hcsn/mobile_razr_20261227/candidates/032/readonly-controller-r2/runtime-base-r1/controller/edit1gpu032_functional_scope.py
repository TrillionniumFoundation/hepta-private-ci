"""Explicit HOST scope for new 027 edit1 GPU JD/Ctrip sessions.

This module grants no input or cleanup authority. Original controller leases,
Start records, installation checks, data collectors and business consumers remain
authoritative. HTP316 Notes states are not admitted into this separate route.
"""
import contextlib
import math
import re

PROTOCOL = 'hepta.ordinary-owned-ui.edit1gpu-032-functional.cohort1.v1'
ROUTE = 'hepta.edit1gpu.jd-ctrip-032-functional-cohort1-evidence-route.v1'
START_PROTOCOL = 'hepta.ordinary-start-attempt-edit1gpu-032-functional.cohort1.v1'
PROFILE = "hepta-hcsn-razr-edit1-gles"
PACKAGES = ("com.jingdong.app.mall", "ctrip.android.view")
APP_PACKAGE = "org.trillionnium.hepta.local"
MAIN_VD_MODE = "ordinary_main_vd_v1"
PRODUCT = {'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg', 'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}
PRODUCT_SOURCE_SHA = 'ec2b4c260bbacab5047edbeb75c73b9d1c3a64fa31a7f6f649831106d64ff07f'
RUNTIME = {"schema": "hepta.local-runtime.hcsn.v1", "model_profile": PROFILE,
           "compute": "gpu", "checkpoint_sha256": "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced",
           "edit_epoch": 1, "feature_abi": "hepta.razr.hcsn.features32.v1",
           "input_features": 32, "state_values": 64, "output_heads": 28, "worker_threads": 1}
START_CONFIG = {"model_profile": PROFILE, "model_sha256": RUNTIME["checkpoint_sha256"],
                "compute": "gpu", "context_tokens": 0, "threads": 1,
                "visual_observation_only": False, "minimum_available_bytes": 67108864}
READINESS = "内置 HCSN 权重已核验 · 任务启动时核验 GPU · 无障碍已启用"


def need(ok, code):
    if not ok:
        raise ValueError("EDIT1GPU027_" + code)


def exact(value, expected, code):
    need(type(value) is dict and set(value) == set(expected)
         and all(type(value[k]) is type(v) and value[k] == v for k, v in expected.items()), code)


def admitted(profile, compute, package, user, mode):
    return (profile == PROFILE and compute == "gpu" and package in PACKAGES
            and type(user) is int and user == 10 and mode == "general")


def require_state(state):
    need(type(state) is dict and admitted(state.get("expected_profile"), state.get("expected_compute"),
         state.get("target_package"), state.get("target_user"), state.get("selection_mode")), "EXACT_GPU_TARGET_SCOPE")
    need(all(type(state.get(k)) is type(v) and state[k] == v for k, v in PRODUCT.items()), "EXACT_SIGNED_PRODUCT")
    need(state.get("controller_protocol") == PROTOCOL and state.get("controller_evidence_route") == ROUTE
         and state.get("controller_product_binding_sha256") == PRODUCT_SOURCE_SHA
         and state.get("controller_entry_mode") == MAIN_VD_MODE, "NEW_OWNED_MAIN_VD_SESSION_REQUIRED")
    need(state.get("note_target_set") is None, "NO_AUTOMATIC_NOTE_TARGET_ROUTE")


def runtime_configuration(value):
    exact(value, RUNTIME, "EXACT_GPU_RUNTIME")
    return dict(value)


def require_start_metadata(config, runtime):
    runtime_configuration(runtime)
    exact(config, START_CONFIG, "EXACT_START_METADATA")
    return {"source_abi_bound": True, "producer_metadata_bound": True,
            "embedded_weight_bytes_verified": False, "gpu_inference_verified": False,
            "npu_inference_verified": False, "asset_verification_required_independently": True}


def readiness(node, state):
    try:
        require_state(state)
    except (ValueError, KeyError, TypeError):
        return False
    if not (type(node) is dict and node.get("text") == READINESS
            and node.get("package") == APP_PACKAGE and node.get("class") == "android.widget.TextView"
            and node.get("visible") is True):
        return False
    match = re.fullmatch(r"(-?\d+) (-?\d+) (-?\d+) (-?\d+)", str(node.get("bounds")))
    if match is None:
        return False
    left, top, right, bottom = map(int, match.groups())
    return 0 <= left < right <= 720 and 0 <= top < bottom <= 1280


class ScopedStartConsumer:
    """Delegate exact original Start/refusal/release proofs under the new scope.

    No Notes-specific UI_PREPARATION refusal is reclassified for another App.
    Unrecognized producer failures remain unproved and cannot authorize release.
    """
    def __init__(self, original, product):
        exact(product, PRODUCT, "START_PRODUCT_BINDING")
        need(original.PRODUCT_VERSION == PRODUCT["version_code"]
             and original.PRODUCT_NAME == PRODUCT["version_name"]
             and original.PROTOCOL == START_PROTOCOL and original.MAIN_VD_MODE == MAIN_VD_MODE,
             "EXACT_START_CONSUMER")
        self.original = original
        self.PRODUCT_VERSION = original.PRODUCT_VERSION
        self.PRODUCT_NAME = original.PRODUCT_NAME
        self.PROTOCOL = original.PROTOCOL
        self.PRE_ADMISSION_FAILURE_PROTOCOL = original.PRE_ADMISSION_FAILURE_PROTOCOL

    def capture_before_start(self, phone, state, out, settings, api):
        require_state(state)
        need(settings.get("general_automatic") is False, "MANUAL_EXACT_APP_SELECTION_REQUIRED")
        return self.original.capture_before_start(phone, state, out, settings, api)

    def admitted_record_join(self, locator, task, request, owner, terminal):
        return self.original.admitted_record_join(locator, task, request, owner, terminal)

    def admitted_task(self, observation, state):
        require_state(state)
        return self.original.admitted_task(observation, state)

    def release_admission(self, observation, state, now):
        require_state(state)
        return self.original.release_admission(observation, state, now)

    @contextlib.contextmanager
    def observation_window(self, phone, out, label, monotonic):
        require_state(phone.state)
        need(not hasattr(phone, "_preparation_observation_started"), "NO_NESTED_OBSERVATION")
        began = monotonic()
        need(type(began) in (float, int) and math.isfinite(began) and began >= 0, "FINITE_OBSERVATION_CLOCK")
        phone._preparation_observation_started = began
        try:
            yield
        finally:
            del phone._preparation_observation_started

    def observe(self, phone, state, out, label, observation, api):
        require_state(state)
        return self.original.observe(phone, state, out, label, observation, api)


def bind_start_consumer(original, product):
    return ScopedStartConsumer(original, product)
