"""Strict byte/selection and action conditions; no model or adoption authority."""
from fractions import Fraction as F
import hashlib
import json
import re
import struct
from rn64_reference import _word, decode_word, add_words

SIGN=1<<63
RADIUS_WORD=0x3ff0000000000000
PARENT_BIAS_PIN={'bytes':32,'sha256':'6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999'}
CHECKPOINT_PIN={'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'}
DECODED_CHECKPOINT_PIN={'bytes':640760,'sha256':'8ce611d55876c97f12f97679decc610c7d2e1c0756fe081f6d3f6bb45101eb49'}
EXPECTED_TICKS=(128,124,122,130,184,298,400)
TERMINAL=(0,4,5)

def need(value,message):
    if not value:
        raise ValueError(message)

def pin(raw):
    need(type(raw) is bytes,'EXACT_BYTES')
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def check_pin(value):
    need(type(value) is dict and set(value)=={'bytes','sha256'}
         and type(value['bytes']) is int and 0<=value['bytes']<=64<<20
         and type(value['sha256']) is str and re.fullmatch('[0-9a-f]{64}',value['sha256']) is not None,
         'EXACT_INPUT_IDENTITY')
    return value

def document(raw):
    need(type(raw) is bytes and len(raw)<=8<<20,'BOUNDED_CONTROL_BYTES')
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,'DUPLICATE_JSON_KEY')
            out[key]=value
        return out
    def bad(_):
        raise ValueError('NONFINITE_JSON_TOKEN')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')

def rational(value):
    need(type(value) is dict and set(value)=={'numerator','denominator'},'FRACTION_OBJECT')
    n,d=value['numerator'],value['denominator']
    need(type(n) is str and type(d) is str and 1<=len(n)<=100000 and 1<=len(d)<=100000,
         'BOUNDED_EXACT_FRACTION_TEXT')
    a,b=int(n),int(d)
    need(str(a)==n and str(b)==d and b>0,'CANONICAL_FRACTION_INTEGERS')
    out=F(a,b)
    need(out.numerator==a and out.denominator==b
         and max(abs(a).bit_length(),b.bit_length())<=262144,'REDUCED_BOUNDED_FRACTION')
    return out

def words(raw,extent):
    need(type(extent) is int and extent>=0 and type(raw) is bytes and len(raw)==extent*8,
         'EXACT_F64_WORD_EXTENT')
    return tuple(_word(w) for w in struct.unpack('<'+'Q'*extent,raw))

def word_buffer(values):
    return b''.join(_word(v).to_bytes(8,'little') for v in values)

def selected_buffer(raw,expected):
    need(check_pin(expected)['bytes']==32 and pin(raw)==expected,'BOUND_SELECTED_BUFFER')
    return words(raw,4)

def exact_argmax(score_words,legal):
    need(type(score_words) is tuple and len(score_words)==6 and type(legal) is tuple
         and 1<=len(legal)<=6 and all(type(a) is int and 0<=a<6 for a in legal)
         and legal==tuple(sorted(set(legal))),'EXACT_SIX_SCORE_LEGAL_AXIS')
    values=tuple(decode_word(w) for w in score_words)
    return min(legal,key=lambda a:(-values[a],a))

def reference_candidate(u_raw,candidate_words,counts):
    u=words(u_raw,4)
    need(type(candidate_words) is tuple and len(candidate_words)==4,'FOUR_BOUND_CANDIDATE_WORDS')
    result=[]
    for before,bias in zip(u,candidate_words):
        counts['candidate_score_reference_RN_attempts']+=1
        result.append(add_words(before,bias))
        counts['candidate_score_reference_RN_returns']+=1
    return word_buffer(result)

def event_action(row,parameter_word):
    need(type(row) is dict and type(parameter_word) is int and parameter_word>=0
         and not _word(parameter_word)&SIGN,'NONNEGATIVE_FINITE_PARAMETER_WORD')
    old,terminal,k=(row[n] for n in ('parent_action','terminal_action','threshold_word'))
    legal=tuple(row['legal'])
    need(1<=len(legal)<=6 and all(type(a) is int and 0<=a<6 for a in legal)
         and legal==tuple(sorted(set(legal))) and type(old) is int and old in legal
         and type(terminal) is int and terminal in TERMINAL
         and terminal in legal and type(k) is int and k>=0
         and row['whole_domain_rank_lock']['whole_domain_continuation_order_proved'] is True,
         'PROVED_EVENT_ROW')
    if old in TERMINAL:
        need(k==0 and terminal==old,'OLD_TERMINAL_REMAINS_TERMINAL')
        return terminal
    need(old in (1,2,3) and k>0,'OLD_CONTINUATION_THRESHOLD')
    return terminal if parameter_word>=k else old


def admit(parent_raw,candidate_raw,expected_candidate,threshold,event,frontier,counts):
    """Check one pinned selected buffer; remote trust is an outer approval gate."""
    counts['selection_admission_attempts']+=1
    candidate=selected_buffer(candidate_raw,expected_candidate)
    need(pin(parent_raw)==PARENT_BIAS_PIN,'EXACT_PARENT_BIAS_BYTES')
    parent=words(parent_raw,4)
    need(parent[3]==candidate[3],'UNCHANGED_FOURTH_BELIEF_WORD')
    need(type(threshold) is dict and threshold.get('passed') is True
         and threshold.get('source_and_read_inputs_after_equal') is True
         and not threshold.get('after_errors'),'COMPLETED_THRESHOLD_RESULT')
    ts=threshold['summary']
    need(ts['input_and_exact_arithmetic_passed'] is True and type(ts['worlds']) is int
         and ts['worlds']==128 and type(ts['physical_rows']) is int and ts['physical_rows']==1386
         and ts['positive_rows_by_tick']==list(EXPECTED_TICKS)
         and ts['all_old_support_continuation_ranks_proved'] is True
         and ts['unproved_rank_rows']==[],'WHOLE_CAPTURED_SUPPORT_RANK_PROOF_REQUIRED')
    exponent,maximum=ts['scale_exponent'],ts['maximum_parameter_word']
    need(type(exponent) is int and 0<=exponent<=1020 and type(maximum) is int
         and maximum==(exponent+1026)<<52,'FROZEN_COMPLETE_PARAMETER_DOMAIN')
    need(type(event) is dict and event.get('passed') is True
         and event.get('source_and_inputs_after_equal') is True and not event.get('after_errors'),
         'COMPLETE_EVENT_ENTRY_RESULT')
    es=event['summary']
    need(es['arithmetic_passed'] is True and type(es['worlds']) is int and es['worlds']==128
         and type(es['physical_rows']) is int and es['physical_rows']==1386
         and es['all_intervals_retained'] is True and es['scope']=='SPECIFIED_TWO_RN_FAMILY'
         and es['rank_unproved_rows']==[] and type(es['parameter_last_word']) is int
         and es['parameter_last_word']==maximum and type(es['curve_cells']) is int
         and 1<=es['curve_cells']<=1387 and es['decision'] is None
         and es['adoption_authorized'] is False,'COMPLETE_NONPROJECTED_EVENT_CURVE')
    need(type(frontier) is dict and frontier.get('status')=='COMPLETE_CURVE_RADIUS_OPTIMUM'
         and frontier.get('candidate_authorized') is False
         and type(frontier.get('radius_word')) is int and frontier['radius_word']==RADIUS_WORD
         and rational(frontier['radius_squared'])==1
         and type(frontier['original_bias3_words']) is list
         and all(type(w) is int for w in frontier['original_bias3_words'])
         and frontier['original_bias3_words']==list(parent[:3])
         and type(frontier['maximum_parameter_word']) is int and frontier['maximum_parameter_word']==maximum
         and type(frontier['full_curve_cells_validated']) is int
         and frontier['full_curve_cells_validated']==es['curve_cells']
         and frontier['tie_rule']=='maximal exact J, then smallest parameter word',
         'ORIGINAL_R_ONE_FULL_CURVE_FRONTIER')
    selected=frontier['selected']
    need(type(selected) is dict and set(selected)=={'cell_index','parameter_word','new_bias3_words',
         'distance_squared','cell'},'EXACT_FRONTIER_SELECTION_SCHEMA')
    t=selected['parameter_word']
    need(type(t) is int and 0<=t<=maximum and not _word(t)&SIGN
         and type(selected['cell_index']) is int and 0<=selected['cell_index']<es['curve_cells']
         and type(selected['cell']['word_start']) is int and selected['cell']['word_start']==t
         and type(selected['cell']['word_end_exclusive']) is int
         and t<selected['cell']['word_end_exclusive']<=maximum+1,'SELECTED_INTERVAL_LEFT_WORD')
    expected=[]
    for old in parent[:3]:
        counts['candidate_binding_RN_attempts']+=1
        expected.append(add_words(old,t^SIGN))
        counts['candidate_binding_RN_returns']+=1
    need(tuple(expected)==candidate[:3] and type(selected['new_bias3_words']) is list
         and all(type(w) is int for w in selected['new_bias3_words'])
         and selected['new_bias3_words']==expected,'INPUT_BYTES_EQUAL_RECORDED_RN_BIAS_WRITE')
    norm=sum(((decode_word(n)-decode_word(o))**2 for n,o in zip(candidate[:3],parent[:3])),F())
    need(norm==rational(selected['distance_squared']) and norm<=1,'EXACT_ACTUAL_WORD_RADIUS')
    counts['exact_candidate_norm_checks']+=1
    counts['selection_admissions_completed']+=1
    return {'parameter_word':t,'parameter_last_word':maximum,'radius_word':RADIUS_WORD,
            'distance_squared':norm,'parent_words':parent,'candidate_words':candidate,
            'selected_cell_index':selected['cell_index'],'event_curve_cells':es['curve_cells'],
            'candidate':pin(candidate_raw),'decision':None,'adoption_authorized':False}

