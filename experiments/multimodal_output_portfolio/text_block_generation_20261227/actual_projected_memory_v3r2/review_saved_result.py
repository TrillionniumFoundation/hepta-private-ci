"""Review the complete saved T result; no generation or score replay."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,struct
P=Path(__file__).resolve().parent
def word(x): return struct.pack('<d',x).hex()
def frac(x): return F(int(x['numerator']),int(x['denominator']))
def main():
    raw=(P/'actual_originals/RESULT.json').read_bytes()
    assert len(raw)==2667768 and hashlib.sha256(raw).hexdigest()=='616e634dd93cbe88a8cc756d26765d6b6baf74d8224ab5874cb7d5e0dbb2e422'
    d=json.loads(raw);assert d['published_commit']=='2896084b9a81c5549093a7fabc3e7ef2b407877f'
    assert d['passed'] and d['automatic_adoption'] is False
    assert d['source_manifest_sha256']=='e9fd22fe2af606191f0cb5327479a088d47d8b3ce6125bdc0704e6782dc77059'
    payloads=0;roots={}
    assert len(d['hard_scores'])==24
    for row in d['hard_scores']:
        key=row['key'];value=row['value'];assert len(value['payloads'])==4
        for entry in value['payloads']:
            b=bytes.fromhex(entry['bytes_hex'])
            assert len(b)==entry['bytes'] and hashlib.sha256(b).hexdigest()==entry['sha256'];payloads+=1
        assert all(0<=frac(q)<=1 for q in value['qualities']) and 0<=frac(value['joint'])<=1
        if not key[2]: roots[(key[0],key[1])]=value
    assert payloads==96
    objectives={}
    for name,row in d['actual_objectives'].items():
        values={k:row[k] for k in ('recursive_ndu','external_ce')}
        assert all(type(v) is float and math.isfinite(v) for v in values.values())
        objectives[name]={**values,**{k+'_word':word(v) for k,v in values.items()}}
    pairs=[]
    for ordinal in (0,1):
        shared=roots['shared_T',ordinal];direct=roots['strong_direct_T',ordinal]
        equality=all(a['bytes_hex']==b['bytes_hex'] for a,b in zip(shared['payloads'],direct['payloads']))
        assert equality and shared['joint']==direct['joint'] and shared['qualities']==direct['qualities']
        pairs.append({'ordinal':ordinal,'all_four_payloads_identical':equality,
            'actual_text':bytes.fromhex(shared['payloads'][0]['bytes_hex']).decode('utf-8'),
            'text_quality':shared['qualities'][0],'joint_quality':shared['joint']})
    shared=objectives['shared_T_static'];direct=objectives['strong_direct_T']
    tie=all(shared[k+'_word']==direct[k+'_word'] for k in ('recursive_ndu','external_ce'))
    assert tie
    exact_gap=F.from_float(shared['recursive_ndu'])-F.from_float(objectives['shared_T_dynamic']['recursive_ndu'])
    proposals={}
    for name,row in d['proposals'].items():
        assert row['supported'] and not row['fallback_to_zero'] and frac(row['minimum_exact_margin'])>0
        proposals[name]={k:row[k] for k in ('constraints','minimum_exact_margin','same_parameter_capacity','fallback_to_zero','supported')}
    result={'passed':True,'complete_RESULT_sha256':hashlib.sha256(raw).hexdigest(),'full_payload_hashes_checked':96,
        'objectives':objectives,'shared_and_Direct_roots':pairs,'static_Direct_ties_shared_T_words':tie,
        'static_minus_dynamic_saved_real_gap':{'numerator':str(exact_gap.numerator),'denominator':str(exact_gap.denominator)},
        'selected_global_mode':d['finite_menu']['selected_global_mode'],'fixed_tie_order':d['finite_menu']['fixed_order'],
        'proposals':proposals,'static_selection_is_not_strict_advantage_over_Direct':True,
        'data_scope':'two already exposed development inputs','new_model_native_codec_score_target_source_calls':0,
        'independent_typed_graph_and_full_archive_consumer_still_required':True,
        'IEEE_global_optimality_or_unseen_quality_claimed':False}
    (P/'RESULT_SAVED_WORDS_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'passed':True,'payloads':payloads,'Direct_ties_shared':tie,'static_minus_dynamic_saved_gap':float(exact_gap)}))
if __name__=='__main__':main()
