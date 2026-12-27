"""Inspect the fixed 128-world U4/scalar bank and solve stopping thresholds.

Pure bytes-to-exact-results function. No file access, model/BLAS imports,
new graphs, PMFs, evaluation worlds, parameter mutations or selection.
"""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import io
import json
import re

from rn64_reference import _word, decode_word, add_words
from threshold import scale_exponent, state_threshold
from rank_lock import continuation_rank_lock

WORLDS = tuple(f"{i:04d}" for i in range(128))
EXPECTED_TICKS = (128,124,122,130,184,298,400)
SCALAR_KEYS = {"base_scores6_f64le_hex","belief_f64le_hex","feature_ref",
    "hidden49_f64le_hex","hidden_byte_sha256","hidden_exact_value_sha256","legal",
    "original_action","parent4_f64le_hex","physical_id","terminal_winner"}
U_KEYS = {"all_four_parent_words_verified","decision","fee_aliases","hidden49_source_words",
    "layout","legal","parent4","parent4_offset","parent_action","physical_id","row_number",
    "source_choices","source_npz","tick","u4","u4_offset","world"}


def need(value, text):
    if not value:
        raise ValueError(text)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def strict_json(raw):
    def pairs(items):
        result = {}
        for key,value in items:
            need(key not in result,"duplicate JSON key")
            result[key] = value
        return result
    def bad(_value):
        raise ValueError("nonfinite JSON token")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)


def lines(raw):
    need(type(raw) is bytes and len(raw) <= 2<<20,"bounded gzip input")
    with gzip.GzipFile(fileobj=io.BytesIO(raw),mode="rb") as stream:
        payload = stream.read((4<<20)+1)
    need(len(payload) <= 4<<20 and payload.endswith(b"\n"),"bounded complete JSONL")
    values = payload.splitlines()
    need(1 <= len(values) <= 5461,"nonempty bounded physical row axis")
    return [strict_json(value) for value in values]


def word_bytes(text, extent):
    need(type(text) is str and len(text) == extent*2 and
         re.fullmatch("[0-9a-f]*",text) is not None,"canonical word bytes")
    raw = bytes.fromhex(text)
    words(raw)
    return raw


def words(raw):
    need(type(raw) is bytes and len(raw)%8 == 0,"whole F64 words")
    return tuple(_word(int.from_bytes(raw[i:i+8],"little")) for i in range(0,len(raw),8))


def legal_actions(value):
    need(type(value) is list and 1 <= len(value) <= 6 and
         all(type(a) is int and 0 <= a < 6 for a in value) and
         value == sorted(set(value)) and 0 in value,"ordered legal actions with STOP")
    return tuple(value)


def exact_argmax(values,legal):
    return min(legal,key=lambda a:(-values[a],a))


def exact_nonnegative(text,maximum):
    need(type(text) is str and len(text) <= 10000,"bounded canonical rational")
    value = Fraction(text)
    need(str(value) == text and 0 <= value <= maximum and
         abs(value.numerator).bit_length() <= 16384 and value.denominator.bit_length() <= 16384,
         "nonnegative rational domain")
    return value


def run(inputs,counts):
    expected_names = {"U4.f64le","PARENT4.f64le","B2_PARENT.f64le"}
    expected_names |= {folder+"/"+world+".jsonl.gz" for folder in ("u4_rows","scalar") for world in WORLDS}
    need(type(inputs) is dict and set(inputs) == expected_names,"exact 259 member input scope")
    need(pin(inputs["U4.f64le"]) == {"bytes":44352,"sha256":"a76b8b861bebdbce9101b965dfa5e70a6194c34ff3d32d5d47ca87bcf177fbfd"},"original U4 words")
    need(pin(inputs["PARENT4.f64le"]) == {"bytes":44352,"sha256":"10a2a2db6eba818346dc9531e04c3c9f35141e0dd6354ffaaf279e30b6e9fced"},"original parent words")
    need(pin(inputs["B2_PARENT.f64le"]) == {"bytes":32,"sha256":"6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999"},"original bias words")
    bias4 = words(inputs["B2_PARENT.f64le"])
    rows,by_tick,actions = [],Counter(),Counter()
    for world in WORLDS:
        u_rows = lines(inputs["u4_rows/"+world+".jsonl.gz"])
        scalar_rows = lines(inputs["scalar/"+world+".jsonl.gz"])
        counts["gzip_row_files_decoded"] += 2
        need(len(u_rows)==len(scalar_rows),"joined world row counts")
        previous = -1
        for ur,sr in zip(u_rows,scalar_rows):
            need(type(ur) is dict and set(ur)==U_KEYS and type(sr) is dict and set(sr)==SCALAR_KEYS,"original row schemas")
            physical = ur["physical_id"]
            need(type(physical) is int and previous < physical < 5461 and
                 type(sr["physical_id"]) is int and sr["physical_id"]==physical,
                 "ordered identical physical axis")
            previous=physical
            need(ur["world"]==world and sr["feature_ref"]==f"{world}:physical:{physical}","world and feature identity")
            n=len(rows);offset=32*n
            need(type(ur["row_number"]) is int and ur["row_number"]==n and
                 type(ur["u4_offset"]) is int and ur["u4_offset"]==offset and
                 type(ur["parent4_offset"]) is int and ur["parent4_offset"]==offset,
                 "global original byte axis")
            u_raw=inputs["U4.f64le"][offset:offset+32]
            parent_raw=inputs["PARENT4.f64le"][offset:offset+32]
            need(pin(u_raw)==ur["u4"] and pin(parent_raw)==ur["parent4"] and
                 len(u_raw)==len(parent_raw)==32 and ur["all_four_parent_words_verified"] is True
                 and ur["decision"] is None,"original full four-word capture")
            need(word_bytes(sr["parent4_f64le_hex"],32)==parent_raw,"scalar/U4 parent join")
            hidden=word_bytes(sr["hidden49_f64le_hex"],392)
            need(pin(hidden)==ur["hidden49_source_words"] and
                 hashlib.sha256(hidden).hexdigest()==sr["hidden_byte_sha256"],"hidden byte join")
            scores=word_bytes(sr["base_scores6_f64le_hex"],48)
            need(scores[0:8]==bytes(8) and scores[8:32]==parent_raw[:24],"STOP+0 and complete Q score words")
            belief=decode_word(words(word_bytes(sr["belief_f64le_hex"],8))[0])
            need(0<=belief<=1,"saved scalar belief probability")
            legal=legal_actions(ur["legal"])
            need(ur["legal"]==sr["legal"],"original legal mask join")
            values=tuple(decode_word(w) for w in words(scores))
            original=exact_argmax(values,legal)
            terminal_legal=tuple(a for a in legal if a in (0,4,5))
            terminal=exact_argmax(values,terminal_legal)
            need(type(ur["parent_action"]) is int and type(sr["original_action"]) is int
                 and original==ur["parent_action"]==sr["original_action"] and
                 type(sr["terminal_winner"]) is int and terminal==sr["terminal_winner"],
                 "original and terminal low-index argmax identities")
            tick=ur["tick"]
            need(type(tick) is int and 0<=tick<=6,"tick range")
            aliases=ur["fee_aliases"]
            need(type(aliases) is list and len(aliases)==1,"captured 1386 positive physical/fee axis")
            alias=aliases[0]
            need(type(alias) is dict and set(alias)=={"augmented_id","exact_fee","original_occupancy"}
                 and type(alias["augmented_id"]) is int and 0<=alias["augmented_id"]<32768,"fee alias identity")
            exact_nonnegative(alias["exact_fee"],Fraction(2))
            need(exact_nonnegative(alias["original_occupancy"],Fraction(1))>0,"original positive occupancy")
            row={"world":world,"physical_id":physical,"tick":tick,"u4":words(u_raw),
                 "parent4":words(parent_raw),"legal":ur["legal"],"legal_q":tuple(a for a in legal if a in (1,2,3)),
                 "parent_action":original,"terminal_action":terminal,
                 "terminal_word":words(scores)[terminal],"fee_aliases":aliases,
                 "canonical_u4_record":pin(json.dumps(ur,sort_keys=True,separators=(",",":")).encode()),
                 "hidden_word_identity":pin(hidden)}
            rows.append(row);by_tick[tick]+=1;actions[original]+=1
        counts["world_joins_completed"] += 1
    need(len(rows)==1386 and tuple(by_tick[i] for i in range(7))==EXPECTED_TICKS,"complete captured row/tick axis")
    counts["physical_rows_joined"]=len(rows)
    for row in rows:
        for j in range(4):
            counts["parent_RN_add_attempts"] += 1
            observed=add_words(row["u4"][j],bias4[j])
            counts["parent_RN_add_returns"] += 1
            need(observed==row["parent4"][j],"exact RN versus full captured parent")
            counts["parent_words_verified"] += 1
    need(counts["parent_words_verified"]==5544,"all 1386 four-word parents checked")
    scale_words=tuple(w for row in rows for w in row["u4"][:3])+bias4[:3]
    need(len(scale_words)==4161,"exact common-scale input axis")
    counts["scale_constructions"] += 1
    exponent=scale_exponent(scale_words)
    maximum_word=(exponent+1026)<<52
    output={world:[] for world in WORLDS}
    thresholds,rank_unproved=[],[]
    for row in rows:
        legal=row["legal_q"]
        old=row["parent_action"]
        need(0<=decode_word(row["terminal_word"])<=1,"fixed terminal value range")
        if legal:
            counts["state_threshold_attempts"] += 1
            solved=state_threshold(row["u4"][:3],bias4[:3],row["terminal_word"],
                                   row["terminal_action"],legal,exponent)
            counts["state_threshold_returns"] += 1
            first=solved["threshold_word"]
            pieces=solved["pieces"]
            counts["single_thresholds_completed"] += len(pieces)
            counts["threshold_fraction_conversions"] += sum(r["rn_fraction_conversions"] for r in pieces)
            counts["threshold_verification_predicates"] += sum(r["verification_predicates"] for r in pieces)
            counts["threshold_verification_RN_additions"] += sum(r["verification_rn_additions"] for r in pieces)
        else:
            need(old in (0,4,5) and old==row["terminal_action"],"empty Q already terminal")
            first,pieces=0,()
            counts["empty_Q_terminal_rows"] += 1
        if old in (1,2,3):
            need(0<first<=maximum_word,"positive finite continuation threshold")
            counts["rank_lock_attempts"] += 1
            locked=continuation_rank_lock(row["u4"][:3],bias4[:3],old,legal,exponent)
            counts["rank_lock_returns"] += 1
            counts["rank_comparisons"] += len(locked["comparisons"])
            if not locked["whole_domain_continuation_order_proved"]:
                rank_unproved.append({"world":row["world"],"physical_id":row["physical_id"]})
            for comparison in locked["comparisons"]:
                counts["rank_basis_"+comparison["proof_basis"]] += 1
            thresholds.append(first)
        else:
            need(first==0 and old==row["terminal_action"],"old terminal stable under Q decrease")
            locked={"whole_domain_continuation_order_proved":True,
                    "proof_basis":"already_terminal_and_all_Q_nonincreasing"}
            counts["already_terminal_rows"] += 1
        record={k:row[k] for k in ("world","physical_id","tick","legal","legal_q","parent_action",
            "terminal_action","terminal_word","fee_aliases","canonical_u4_record","hidden_word_identity")}
        record.update(threshold_word=first,threshold_word_hex=f"{first:016x}",
                      components=pieces,whole_domain_rank_lock=locked)
        output[row["world"]].append(record)
        counts["physical_rows_solved"] += 1
    need(counts["physical_rows_solved"]==1386,"all captured rows solved")
    summary={"schema":"hepta.e6.fixed-U4-exact-stopping-threshold-scan.v1",
        "input_and_exact_arithmetic_passed":True,"worlds":128,"physical_rows":1386,
        "positive_rows_by_tick":list(EXPECTED_TICKS),"original_action_counts":dict(sorted(actions.items())),
        "scale_exponent":exponent,"scale_word_hex":f"{(exponent+1023)<<52:016x}",
        "maximum_parameter_word":maximum_word,"maximum_parameter_word_hex":f"{maximum_word:016x}",
        "positive_continuation_thresholds":len(thresholds),"unique_positive_thresholds":len(set(thresholds)),
        "all_old_support_continuation_ranks_proved":not rank_unproved,"unproved_rank_rows":rank_unproved,
        "specified_RN_program_scope":"captured original u; separate RN bias write and RN add",
        "new_NumPy_candidate_equivalence":False,"new_BLAS_or_hidden_calls":0,
        "direct_threshold_search_queries":0,"bisection_search_queries":0,
        "new_graphs_or_PMFs":0,"new_evaluation_worlds":0,"candidate_selected":False,
        "parameter_writes":0,"quality_evaluated":False,"adoption_authorized":False}
    return summary,output
