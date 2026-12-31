"""Read pinned artifacts and stored scalar relations; no source dots or QR."""
from pathlib import Path
from fractions import Fraction as F
import hashlib, json
ROOT=Path('/tmp/pft-real-source-dual-v1')
EXPECTED_IDS={"configured_parent":{"features":"209a6902944392e3d3bad99381e9629f9a8482aff5a18c39cda13382fa858335","global_weights":"d2f834c8fa3d93a4b22268bc7eacd919b2fb5253b1fda485bbc2e41ab1cf630c","physical_prior":"34cb4497bbba6d31a42b436cdeb815c9d1fbafdbac67c03b47be414e3a33ebfe","protection":"9fe1f9c534cd1ad27c4979346e73d7021f2863c7da8e3cff628dd154018f0dc3","target":"5ad2c349b77ecffa87a68072478a122808f9f8cfa97993e25a9255362478f654"},"latest_retained":{"features":"6b2b87222bd5ad6ad332280d8ea0c7a87c3781c135baa8a9e1ea7063664eb0e3","global_weights":"d2f834c8fa3d93a4b22268bc7eacd919b2fb5253b1fda485bbc2e41ab1cf630c","physical_prior":"34cb4497bbba6d31a42b436cdeb815c9d1fbafdbac67c03b47be414e3a33ebfe","protection":"13c4d53e909a4b9ca91686b21399d0ddbae039f783d1a1b802f413b56fec849e","target":"c10fa37a4d58a58d53ce81504a4a54033c34c2cc7a0b34318177417db0ede4bc"}}
def read(name, expected=None):
    raw=(ROOT/name).read_bytes()
    identity={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    if expected is not None: assert identity==expected, name
    return raw,identity
def rational(x): return F(int(x['numerator']),int(x['denominator']))
def main():
    raw,pi=read('PROTOCOL.json',{'bytes':3064,'sha256':'c3bccc5504d524e973c469b51e89cf0a5fb5b8c3a7a206f2cd79065f4c413052'})
    protocol=json.loads(raw); identities={'PROTOCOL.json':pi}
    for name,pin in protocol['sources'].items():
        _,identities[name]=read(name,pin)
    _,identities['THEORY_ZH.md']=read('THEORY_ZH.md',{'bytes':2652,'sha256':'2baab625a57f5d4d3852cf026ccf3bd07ba0dc29488ec9df098dda36d4388566'})
    raw,ri=read('actual_attempt1/RESULT.json',{'bytes':16659,'sha256':'f666ee431c18900f43ad1f554f455fec783b2f3c9ff7205a87b5f3552abc92e2'})
    result=json.loads(raw);identities['actual_attempt1/RESULT.json']=ri
    raw,ti=read('actual_attempt1/PROCESS_STATUS.private.json',{'bytes':562,'sha256':'742d2e7c7c1138242e97b0d800eca6d1d05caec0a3ebe35744696951688f0af4'})
    terminal=json.loads(raw);identities['actual_attempt1/PROCESS_STATUS.private.json']=ti
    assert terminal['status']=='PROCESS_REAPED' and terminal['exit_code']==0 and not terminal['timed_out']
    assert terminal['source_bookends_match'] and terminal['protocol_bookends_match'] and terminal['result_identity']==ri
    assert result['status']=='COMPLETED_TWO_EXACT_PHYSICAL_ZERO_BOUNDS'
    assert result['source_bookends_match'] and result['input_bookends_match']
    assert result['protocol_sha256']==terminal['protocol_sha256']==pi['sha256']
    comparisons={}
    for parent,value in result['parents'].items():
        assert value['source_array_ids']==EXPECTED_IDS[parent]==protocol['original_source_array_ids'][parent]
        raw,identities[parent+'.RESULT.private.json']=read('actual_attempt1/'+parent+'.RESULT.private.json')
        assert json.loads(raw)==value
        _,identities[parent+'.multiplier.private.npz']=read('actual_attempt1/'+parent+'.multiplier.private.npz',value['multiplier_artifact'])
        a=value['exact_result'];j=rational(a['objective']);g=rational(a['gap_upper_bound']);lower=rational(a['unconditional_lower_bound'])
        assert j>0 and g>=0 and j-lower==g==rational(a['objective_minus_lower'])
        assert 2*g==rational(a['stationarity_residual_norm_squared'])==rational(a['distance_squared_upper_bound'])
        assert len(a['constraint_values'])==112 and all(rational(x)==0 for x in a['constraint_values'])
        assert a['exact_feasible'] and rational(a['physical_norm_squared'])==0
        assert rational(a['protection_support'])==rational(a['multiplier_constraint_pairing'])==0
        assert rational(value['maximum_relative_objective_improvement'])==g/j<F(3,20_000_000)
        comparisons[parent]={'stored_scalar_relations_equal':True,'five_original_array_ids_equal':True,
                             'relative_improvement_strictly_below_3_over_20000000':True}
    output={'schema':'pft.real-zero-bound-independent-artifact-peer.v1','files_read':identities,
            'stored_scalar_relations':comparisons,'scientific_source_dot_recomputations':0,
            'QR_or_solve_calls':0,'model_calls':0,'scope':'source static review and saved artifact/scalar consistency only',
            'result_entry_cost':result['cost'],'os_child_CPU_seconds':terminal['os_child_user_cpu_seconds']+terminal['os_child_system_cpu_seconds'],
            'supervisor_wall_seconds':terminal['supervisor_wall_seconds']}
    return output
if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,separators=(',',':')))
