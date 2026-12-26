# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""New isolated owner contract; old V11 policy and scientific gates are unchanged."""
from quality_contract_v11 import FIXED_COST as V11_FIXED_COST

OWNER_SCHEMA = "hepta.wsp.native-preflight-fresh-actor-pmf-owner.v13"
FIXED_COST = {
    **V11_FIXED_COST,
    "schema": "hepta.wsp.native-preflight-and-fresh-quality-cost.v13",
    "max_native_calls": 3,
    "max_total_cpu_ms": 109000,
    "max_preflight_calls": 1,
    "preflight_wall_cap_ms": 1000,
}
# Two parameter pages remain the old forward/full inverse; preflight is not a
# parameter page. All three native hard caps, one91s child and15s host are
# reserved in one cost transaction before the first native effect.
assert FIXED_COST["max_pages"] == 2
assert 3 * 1000 + FIXED_COST["quality_cpu_cap_ms"] + FIXED_COST["max_host_cpu_ms"] == 109000
assert (3 * 1000 + FIXED_COST["quality_wall_cap_ms"] + FIXED_COST["quality_kill_grace_ms"]
        + FIXED_COST["quality_tail_reserve_ms"]) <= FIXED_COST["max_total_wall_ms"] == 160000

ENTRY = "wsp_q147_exact_preflight_v12"
CORE_SHA256 = "dbbb720b1de1e9b54eda8b4e751b1bef401b205db677accaea3d649290aef3c2"
NATIVE_SHA256 = "7410bf2cfcadae4315b48be83642c91fc141d57192259219214506e292d82174"
NATIVE_BYTES = 42408
INSTALLATION = {
    "backend_sha256": "3169c6de033d124fd2fbdbe3f7d0db82ac223a8e886483001636dbe16c0b828e",
    "catalog_sha256": "28673df88e8a1af7403b68c200f6c39df3f63bc9b3b491e349db07326395be2f",
    "worker_sha256": "dbc6ba2d8e0723f5cc6e5a827bf875dde17688988125a778d56afbc7c761e08e",
}
SIGNATURE = {
    "abi": "hepta.hia.agent.borrowed-byte-snapshots.v1",
    "max_buffer_bytes": 70424,
    "params": ["readbuf", "mutbuf", "mutbuf"],
    "returns": ["u32"],
}
DEFAULT_SERVICE_COMPONENTS = (
    "producer", "scalar_call_execution", "hosted_scalar", "typed_workspace",
    "complete_pipeline_source", "_slot_result", "_candidate_budget", "_slot_ledger",
)
REQUIRED_ABSENT_SELECTORS = (
    "HEPTA_HIA_BYTE_WRAPPER_MANIFEST", "HEPTA_HIA_AGENT_SNAPSHOT_MANIFEST",
)
PRIMARY_MODULE_PINS = {
    "hia_native_byte_abi": "65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39",
    "hia_byte_wrapper_selection": "b126f85c0d8ffd05fd10754c502efdf341a2f4235754fdc6f1536bd98bdcd29f",
    "hia_agent_service": "14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621",
}

