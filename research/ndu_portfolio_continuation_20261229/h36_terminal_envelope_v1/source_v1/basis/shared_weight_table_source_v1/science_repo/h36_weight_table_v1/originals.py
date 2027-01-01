"""Every changing field plus fixed references, full query words and all P/S rows."""
from h36_weight_terminal_v1.common import need
from h36_p256_table_graph_v1 import records as query_records
from .compact import numeric_words, NUMERIC_CAP


def pair(value):
    return [value.lo, value.hi]


def action_row(action):
    return [action.label, action.child, action.fee_ticks, pair(action.fee),
            pair(action.raw_lower), pair(action.raw_upper), pair(action.value),
            action.child_version, action.wait_slots]


def point_originals(session, nodes, values, prefix, point_digest, m, numeric_meter):
    family, log = session.family, session.family.journal
    trace, local = m.p, numeric_meter.p
    raw = numeric_words(nodes, values, family.nodes, m)
    key = log.put(prefix+"numeric.bin", raw, NUMERIC_CAP, m)
    trace["numeric_words_raw"], trace["numeric_words_digest"] = raw, key
    words_row = (prefix+"numeric.bin", len(raw), key)
    local["originals"], local["original_bytes"], local["pending_original"] = [], 0, None
    query_records.query_originals(numeric_meter)
    query_rows = []
    trace["query_original_prefix"] = query_rows
    for name, raw in local["originals"]:
        cap = 3 << 20 if name == "query_bounds.bin" else 65536
        need(name in ("query_bounds.bin", "query_index.json"), "TWO_QUERY_ORIGINALS")
        key = log.put(prefix+name, raw, cap, m)
        query_rows.append((prefix+name, len(raw), key))
    need(len(query_rows) == 2, "COMPLETE_QUERY_WORDS_AND_INDEX")
    table = local["tables"]
    def tables_document():
        return dict(schema="hepta.h36-weight-table-affine-powers.v1",
            point_digest=point_digest, session_digest=session.digest, denominator_bits=256,
            a_minus=pair(table.a_minus), a_plus=pair(table.a_plus),
            q_minus=pair(table.q_minus), q_plus=pair(table.q_plus),
            minus=[[i, *pair(power), *pair(total)]
                   for i, (power, total) in enumerate(table.minus)],
            plus=[[i, *pair(power), *pair(total)]
                  for i, (power, total) in enumerate(table.plus)])
    tables_raw, tables_key = log.build_record(prefix+"tables.json", tables_document, 65536, m)
    trace["tables_raw"] = tables_raw
    def manifest():
        return dict(schema="hepta.h36-weight-table-numeric-layout.v1",
            point_digest=point_digest, family_digest=family.digest,
            binding_digest=family.binding.digest, session_digest=session.digest,
            table_digest=session.grid.digest, denominator_bits=256,
            numeric_words=words_row, query_originals=query_rows,
            affine_tables=(prefix+"tables.json", len(tables_raw), tables_key),
            shared_fee_words=("shared_table.fees.bin", len(session.fee_raw), session.fee_digest),
            topology_original=("prepared.json", family.digest),
            ordered_nodes=len(nodes), ordered_actions=sum(len(v.actions) for v in values),
            byte_order="big-endian", signed_endpoint_bytes=33,
            node_header=["value.lo", "value.hi", "terminal.lo", "terminal.hi",
                         "selected:u8;255=None", "policy_version:32bytes",
                         "policy_raw_length:u16", "complete_policy_raw:bytes"],
            action_body=["raw_lower.lo", "raw_lower.hi", "raw_upper.lo",
                         "raw_upper.hi", "value.lo", "value.hi"],
            implicit_node_index="position; validated against original node/value index",
            action_axis="original services then TAIL iff node.layer<36",
            shared_action_fields="label/child/fee_ticks/fee use exact verified topology and fee words",
            child_version="exact verified reference to this point child's stored policy_version; None for TAIL",
            wait_slots="verified 0 for service, 36-node.layer for TAIL",
            current_tail_original="separate current_tail_action in point result; actual remaining slots",
            policy_raw_cap=512, complete_queries_preserved=True,
            execution_permission="DENY_ALL", source_authenticity=None)
    raw, key = log.build_record(prefix+"numeric.json", manifest, 16384, m)
    trace["numeric_manifest_raw"], trace["numeric_manifest_digest"] = raw, key
    return raw, key
