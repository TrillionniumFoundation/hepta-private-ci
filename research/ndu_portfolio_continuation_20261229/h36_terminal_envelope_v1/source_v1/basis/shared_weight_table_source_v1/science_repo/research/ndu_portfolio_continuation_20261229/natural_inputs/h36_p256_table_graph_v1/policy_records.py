"""Whole policy bytes, with a known-length reservation before construction."""
from h36_p256_fixed_family_v1.selection import need, digest, sha
from h36_p256_full_graph_v1.contract import MAX_NODES
from h36_p256_full_graph_v1.policy import MAX_POLICY_BYTES, MAX_POLICY_ROW

ROW_PREFIX = b'{"record":'
ROW_MIDDLE = b',"sha256":"'
ROW_SUFFIX = b'"}'


def whole_policy(values, scope_digest, m):
    parts = {}
    def measure():
        need(type(values) is tuple and 0 < len(values) <= MAX_NODES, "POLICY_NODE_CAP")
        digest(scope_digest)
        prefix = (b'{"execution_permission":"DENY_ALL",'
                  b'"graph_success_model_only":true,"nodes":[')
        suffix = (b'],"schema":"hepta.h36-is-table-graph-lower-policy.v1",'
            + b'"scope_digest":"' + scope_digest.encode("ascii")
            + b'","tail_rule":"WAIT at each actual slot until slot 36"}')
        size = len(prefix)+len(suffix)+len(values)-1
        for value in values:
            need(type(value.policy_raw) is bytes and len(value.policy_raw) <= MAX_POLICY_ROW,
                 "ORIGINAL_POLICY_ROW_BOUND")
            digest(value.policy_version)
            size += (len(ROW_PREFIX)+len(value.policy_raw)+len(ROW_MIDDLE)
                     +64+len(ROW_SUFFIX))
        need(size <= MAX_POLICY_BYTES, "WHOLE_POLICY_KNOWN_SIZE")
        parts.update(prefix=prefix, suffix=suffix, size=size)
        m.p["whole_policy_size"] = size
        return size
    size = m.step("policy_size", 128*len(values), measure)
    def record():
        rows = [ROW_PREFIX+value.policy_raw+ROW_MIDDLE
                +value.policy_version.encode("ascii")+ROW_SUFFIX for value in values]
        raw = parts["prefix"]+b",".join(rows)+parts["suffix"]
        need(len(raw) == size, "EXACT_WHOLE_POLICY_SIZE")
        m.p["whole_policy_raw"], m.p["whole_policy_digest"] = raw, sha(raw)
        return raw
    return m.step("policy_bytes", 2*size, record)
