"""Only exact words returned by the original live acquisition or owner reader."""
import json

from h36_is_quality_replay_v1.quality_contract import f32_scaled
from h36_weight_terminal_v1.common import canonical, sha, need, bounded_int
from .types import BankWords

BANK_CAP, EDIT_CAP, RECEIPT_CAP = 262144, 131072, 524288


def decode_originals(sealed, m, producer_trace=None, optimized=False):
    if optimized:
        return _producer_documents(sealed, producer_trace, m)
    def read():
        from real_is_output_bank_v1.contract import SealedBank
        need(type(sealed) is SealedBank, "ORIGINAL_SEALED_RETURN_TYPE")
        for raw, cap in ((sealed.bank_raw, BANK_CAP), (sealed.edit_raw, EDIT_CAP),
                         (sealed.receipt_raw, RECEIPT_CAP)):
            need(type(raw) is bytes and 0 < len(raw) <= cap, "ORIGINAL_BANK_BODY_CAP")
        bank = json.loads(sealed.bank_raw.decode("ascii"))
        receipt = json.loads(sealed.receipt_raw.decode("ascii"))
        need(type(bank) is dict and type(receipt) is dict
             and canonical(bank) == sealed.bank_raw
             and canonical(receipt) == sealed.receipt_raw,
             "ORIGINAL_CANONICAL_BANK_AND_RECEIPT")
        need(bank["schema"] == "hepta.real-is-output-bank.v1"
             and bank["purpose"] == "OFFLINE_SAME_TARGET_OUTPUT_BANK"
             and receipt["schema"] == "hepta.real-is-bank-postclose-receipt.v1"
             and receipt["status"] == "OBSERVED_CLOSED"
             and receipt["bank_sha256"] == sha(sealed.bank_raw)
             and receipt["edit_sha256"] == sha(sealed.edit_raw)
             and receipt["run_id"] == bank["run_id"]
             and receipt["objective"] == bank["objective_digest"],
             "MATCHED_ACTUAL_PRODUCER_RETURN")
        need(bank["future_h36_admission"] is None
             and bank["physical_joint_law"] is None
             and bank["full_monetary_fee"] is None
             and bank["same_context_multimodal"] is False,
             "UNRESOLVED_PHYSICAL_SCOPE_PRESERVED")
        return bank, receipt
    return m.step("bank_record", 3*BANK_CAP+2*RECEIPT_CAP+EDIT_CAP+8192, read)


def exact_words(bank, m):
    words, members = [], []
    m.p["bank_word_prefix"], m.p["component_identity_prefix"] = words, members
    need(type(bank["components"]) is list and len(bank["components"]) == 2,
         "TWO_ACTUAL_BANK_COMPONENTS")
    for index, component in enumerate(bank["components"]):
        def identity():
            need(type(component) is dict and component["component"] == index
                 and type(component["component"]) is int
                 and set(component["outputs"]) == {"image", "speech"},
                 "ORDERED_COMPONENT_SOURCE")
            raw = canonical(component)
            need(len(raw) <= 65536, "COMPONENT_REFERENCE_CAP")
            key = sha(raw)
            members.append(key)
            return key
        m.step("bank_record", 131072, identity)
    for kind, count in (("image", 784), ("speech", 4096)):
        def one():
            target = bank["targets"][kind]
            valid = target["valid_count"]
            need(type(valid) is int and 1 <= valid <= count
                 and (kind != "image" or valid == 784), "ACTUAL_TARGET_VALID_COUNT")
            raw = bytes.fromhex(target["words_hex"])
            need(len(raw) == 4*count and target["bytes"] == len(raw)
                 and target["sha256"] == sha(raw), "COMPLETE_TARGET_WORDS")
            outputs = []
            for index in range(2):
                row = bank["components"][index]["outputs"][kind]
                data = bytes.fromhex(row["words_hex"])
                need(row["member"] == kind+str(index)
                     and row["operation_id"] == "is-bank.readout:"+row["member"]
                     and len(data) == 4*count and row["bytes"] == len(data)
                     and row["sha256"] == sha(data), "COMPLETE_REAL_OUTPUT_WORDS")
                outputs.append(data)
            value = BankWords(kind, raw, tuple(outputs), valid)
            words.append(value)
            return value
        m.step("bank_match", 16*count+4096, one)
    return tuple(words), tuple(members)


def gram(words, m):
    count = 784 if words.kind == "image" else 4096
    matrix = [[0, 0], [0, 0]]
    m.p["bank_gram_current"] = dict(kind=words.kind, element=0, matrix=matrix)
    for index in range(count):
        def one():
            start = 4*index
            target = f32_scaled(words.target[start:start+4], words.kind, True)
            differences = tuple(f32_scaled(x[start:start+4], words.kind, False)-target
                                for x in words.outputs)
            if index < words.valid_count:
                for i in range(2):
                    for j in range(i, 2):
                        matrix[i][j] += differences[i]*differences[j]
                        bounded_int(matrix[i][j], 313, "ORIGINAL_SIGNED_GRAM_BITS")
            m.p["bank_gram_current"]["element"] = index+1
            return differences
        m.step("gram_element", 128, one)
    def finish():
        denominator = (1 << 298)*words.valid_count*(4 if words.kind == "speech" else 1)
        for i in range(2):
            for j in range(i, 2):
                need(abs(matrix[i][j]) <= denominator, "ORIGINAL_GRAM_ENTRY_BOUND")
                matrix[j][i] = matrix[i][j]
        return tuple(tuple(row) for row in matrix), denominator
    return m.step("gram_finish", 64, finish)


def _producer_documents(sealed, trace, m):
    """No caller witness: only a fresh return from our own optimized call site."""
    def bind():
        from real_is_output_bank_optimized_v2.contract import SealedBank, VERSION
        need(type(sealed) is SealedBank
             and trace.get("validated_bank_raw_identity") is sealed.bank_raw
             and trace.get("validated_edit_raw_identity") is sealed.edit_raw
             and trace.get("validated_receipt_raw_identity") is sealed.receipt_raw,
             "DIRECT_OPTIMIZED_VALIDATED_DOCUMENT_IDENTITIES")
        bank, receipt = trace["validated_bank_document"], trace["validated_receipt_document"]
        need(type(bank) is dict and type(receipt) is dict
             and bank["schema"] == VERSION
             and receipt["schema"] == "hepta.real-is-bank-postclose-receipt.optimized.v2"
             and receipt["status"] == "OBSERVED_CLOSED"
             and receipt["run_id"] == bank["run_id"]
             and receipt["objective"] == bank["objective_digest"],
             "OPTIMIZED_DOCUMENT_SCOPE")
        original = [r for r in trace["originals"] if r["name"] == "postclose-receipt"]
        need(len(original) == 1 and original[0]["raw"] is sealed.receipt_raw
             and original[0]["sha256"] is not None,
             "RETAINED_COMPLETE_OPTIMIZED_RECEIPT")
        need(bank["future_h36_admission"] is None and bank["physical_joint_law"] is None
             and bank["full_monetary_fee"] is None and bank["same_context_multimodal"] is False,
             "UNRESOLVED_PHYSICAL_SCOPE_PRESERVED")
        m.p["optimized_document_handoff"] = dict(
            parsed_by_original_check_bank=True, second_parse_calls=0,
            receipt_sha256=original[0]["sha256"], authentication="actual internal call only")
        return bank, receipt
    return m.step("bank_record", 8192, bind)
