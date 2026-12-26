"""Verify public artifact integrity and aggregate audit conditions; no model replay."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SHA=lambda b:hashlib.sha256(b).hexdigest()
def main():
    names=(ROOT/'PUBLISH_FILES.txt').read_text().splitlines()
    assert len(names)==len(set(names))==10
    expected={'README.md','protocol.json','freeze.py','recompute.py','coverage.json','result.json',
              'verify.py','PUBLISH_FILES.txt','manifest.json','verification.json'}
    assert set(names)==expected
    m=json.loads((ROOT/'manifest.json').read_bytes())
    assert set(m['files'])==expected-{'manifest.json','verification.json'}
    for name,entry in m['files'].items():
        raw=(ROOT/name).read_bytes()
        assert SHA(raw)==entry['sha256'] and len(raw)==entry['bytes'],name
    p=json.loads((ROOT/'protocol.json').read_bytes())
    c=json.loads((ROOT/'coverage.json').read_bytes())
    r=json.loads((ROOT/'result.json').read_bytes())
    assert r['protocol_sha256']==SHA((ROOT/'protocol.json').read_bytes())
    assert r['selection_sha256']==c['selection_sha']
    assert r['coverage']==c['coverage']
    assert r['rows']==r['token_digest_matches']==r['in_memory_rollbacks']==32
    assert {k:r['coverage'][k]['rows']for k in 'BCF'}=={'B':8,'C':8,'F':16}
    assert {k:r['coverage'][k]['dates']for k in 'BCF'}=={'B':3,'C':8,'F':16}
    for k in 'BCF':
        t=r['coverage'][k]
        assert sum(t['labels'].values())==sum(t['producers'].values())==t['rows']
    assert set().union(*(set(t['labels'])for t in r['coverage'].values()))==set(map(str,range(-1,7)))
    for name in ['base','adapter','candidate']:
        assert r[name+'_sha256']==p['model'][name+'_sha256']==c[name+'_sha']
    assert r['candidate_changed_f32_words']==c['candidate_changed_f32_words']==676
    assert r['candidate_changed_price_rows']==32 and r['candidate_price_max_abs_change']>0
    assert 0<r['sequence_length_min']<=r['sequence_length_max']<=1024
    assert all(x==0 for x in r['cache_layer_max_abs'].values())
    assert all(x==32 for x in r['cache_layer_exact_rows'].values())
    assert all(x==0 for x in r['edited_upstream_max_abs'].values())
    for t in r['native_scorer'].values():
        assert 0<=t['mean_abs']<=t['max_abs']<=1e-4
        assert t['argmax_disagreements']==0
    assert r['native_frontend_implemented'] is False
    assert r['source_files_unchanged'] is True and r['frozen_tensors_unchanged'] is True
    assert r['full_rollback_forward_max_abs']==0
    assert r['compute']['device']=='cpu' and r['compute']['threads']==2
    assert r['compute']['peak_rss_bytes']<4*1024**3
    assert r['compute']['minimum_host_available_bytes']>=2*1024**3
    checks=dict(public_file_integrity=True,provenance_crosscheck=True,coverage_crosscheck=True,
                exact_cache_reproduction=True,upstream_edit_invariance=True,
                native_scorer_tolerance=True,exact_rollback=True,scope_limited=True)
    verification=dict(schema='hepta.wsp.raw-chain-public-verification.v1',checks=checks,
        manifest_sha256=SHA((ROOT/'manifest.json').read_bytes()),
        scope='Public aggregate and file-integrity verification only; does not rerun model or inspect private rows.',
        model_replayed_by_this_verifier=False)
    (ROOT/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(verification,separators=(',',':')))
if __name__=='__main__':main()

