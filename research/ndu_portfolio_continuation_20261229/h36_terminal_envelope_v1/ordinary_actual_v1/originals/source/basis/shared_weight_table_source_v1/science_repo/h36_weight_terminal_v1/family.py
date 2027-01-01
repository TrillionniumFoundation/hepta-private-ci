"""Prepare exact saved-word Gram data without creating a model or a controller."""
from types import MappingProxyType

from h36_is_quality_replay_v1.quality_contract import read_evidence, f32_scaled
from .binding import read_binding
from .common import Meter, Journal, canonical, sha, need, bounded_int
from .contract import PreparedFamily, _issue
from .topology import build_topology, fee_clock_record


def _gram(documents, kind, m):
    count = 784 if kind == "image" else 4096
    valid = documents[0]["records"][kind]["valid_count"]
    def inputs():
        target = bytes.fromhex(documents[0]["records"][kind]["target_f32_le"])
        outputs = tuple(bytes.fromhex(d["records"][kind]["output_f32_le"])
                        for d in documents)
        return target, outputs
    target, outputs = m.step("gram_finish", 131072, inputs)
    k = len(outputs)
    matrix = [[0]*k for _ in range(k)]
    m.p["gram_current"] = dict(kind=kind, element=0, matrix=matrix)
    for index in range(count):
        def one():
            start = 4*index
            t = f32_scaled(target[start:start+4], kind, True)
            differences = [f32_scaled(x[start:start+4], kind, False)-t for x in outputs]
            if index < valid:
                for i in range(k):
                    for j in range(i, k):
                        matrix[i][j] += differences[i]*differences[j]
                        bounded_int(matrix[i][j], 313, "GRAM_ACCUMULATOR")
            m.p["gram_current"]["element"] = index+1
            return tuple(differences)
        m.step("gram_element", 128, one)
    def finish():
        denominator = (1 << 298)*valid*(4 if kind == "speech" else 1)
        for i in range(k):
            for j in range(i, k):
                need(abs(matrix[i][j]) <= denominator, "GRAM_ENTRY_BOUND")
                matrix[j][i] = matrix[i][j]
        return tuple(tuple(row) for row in matrix), denominator
    return m.step("gram_finish", 64, finish)


def prepare_recorded_family(binding_raw, member_records, *,
                            expected_binding_sha256, work, trace):
    m = Meter(work, trace, (binding_raw, member_records, expected_binding_sha256))
    log = Journal(work)
    trace["journal"] = log
    try:
        binding, document = m.step("binding", 32768, lambda:
            read_binding(binding_raw, expected_binding_sha256, member_records))
        log.put("binding.json", binding_raw, 16384, m)
        def fee_binding():
            need(document["fee_clock_digest"] == sha(canonical(fee_clock_record())),
                 "FIXED_FEE_CLOCK_BINDING")
        m.step("profile", 8192, fee_binding)
        checked, documents = [], []
        trace["member_traces"], trace["checked_members"] = [], checked
        for i, raw in enumerate(member_records):
            need(type(raw) is bytes and 0 < len(raw) <= 131072, "MEMBER_BYTES")
            local = {}
            trace["member_traces"].append(local)
            def read(raw=raw, i=i, local=local):
                need(sha(raw) == binding.member_digests[i], "MEMBER_SHA")
                evidence = read_evidence(raw, work=work, trace=local)
                value = evidence.document()
                checked.append(evidence)
                documents.append(value)
                return evidence
            m.step("bank_record", 4*len(raw)+32768, read)
            log.put("bank."+str(i)+".json", raw, 131072, m)
        def same_targets():
            first = documents[0]
            rows = []
            for kind in ("image", "speech"):
                row = first["records"][kind]
                keys = ("target_tree_digest", "target_f32_le", "valid_count")
                expected = {k: row[k] for k in keys}
                need(all(all(d["records"][kind][k] == expected[k] for k in keys)
                         for d in documents), "EXACT_SHARED_TARGET")
                rows.append([kind, expected])
            for key in ("resource_digest", "request_support_digest"):
                need(all(d["scope"][key] == first["scope"][key] for d in documents),
                     "COMPATIBLE_RECORDED_TASK_SCOPE")
            need(sha(canonical(rows)) == document["target_tuple_digest"],
                 "TARGET_TUPLE_BINDING")
        m.step("bank_match", 65536, same_targets)
        grams, denominators = [], []
        trace["gram_prefix"] = grams
        for kind in ("image", "speech"):
            gram, denominator = _gram(documents, kind, m)
            grams.append(gram)
            denominators.append(denominator)
        nodes, ids, topology = build_topology(m)
        trace["nodes"] = nodes
        prepared = dict(schema="hepta.h36-weight-prepared.v1",
            binding_sha256=binding.digest, members=binding.member_digests,
            gram_numerators=grams, gram_denominators=denominators,
            topology=topology, fee_clock=fee_clock_record(),
            work_binding=(work.limit, work.deadline_ns, work.started_ns),
            source_authenticity=None, actual_owner_admission=None,
            physical_bank_cost=None, execution_permission="DENY_ALL")
        raw, key = log.record("prepared.json", prepared, 1 << 20, m)
        def finish():
            out = _issue(PreparedFamily, binding=binding, members=member_records,
                grams=tuple(grams), denominators=tuple(denominators),
                nodes=nodes, ids=MappingProxyType(ids), digest=key,
                work=work, work_binding=(work.limit, work.deadline_ns, work.started_ns),
                journal=log)
            trace["provisional"] = out
            trace["work_after_return"] = work.snapshot()
            return out
        out = m.step("family_return", 4096, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        m.failed(error)
        raise
