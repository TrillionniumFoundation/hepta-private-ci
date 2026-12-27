"""Check saved loss-knot coverage and multiplier domains, no DP repricing."""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,json,time,zipfile

def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def frac(x):return F(x['exact']) if isinstance(x,dict) else F(x)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--base',required=True);a=ap.parse_args();base=Path(a.base);cpu=time.process_time();t=time.monotonic()
    ar=base/'Hepta_Neuron_Four_Constraint_NDU_20261222_a467.private.zip';assert pin(ar.read_bytes())=={'bytes':815329,'sha256':'04aae6836213f92114f61bf64477b7db0946f6ace892beabf4fe81ce02b5a18c'}
    ip=base/'inventory_v1/run_v1/INVENTORY.private.json';assert pin(ip.read_bytes())=={'bytes':219748,'sha256':'6e287c5207f99f720ed4878aafd5c904d79f60c05294caa48971594fc09fdcd3'};inventory=json.loads(ip.read_bytes())
    results={}
    with zipfile.ZipFile(ar) as z:
        manifest=json.loads(z.read('MANIFEST.json'))
        def load(n):
            raw=z.read(n);assert pin(raw)==manifest[n];return json.loads(gzip.decompress(raw) if n.endswith('.gz') else raw)
        worlds={w:load('inputs/'+w+'/world.json.gz') for w in ('development_000','development_001')}
        for law in ('learned','independent'):
            knots=set()
            for name,w in worlds.items():
                for i,fee_text in inventory[name]['fee_nodes']:
                    fee=F(fee_text);p=F(w['raw_laws'][law]['posterior'][i]);assert 0<=p<=1
                    if w['masks'][i][0]:knots.add(fee)
                    for act in (4,5):
                        if not w['masks'][i][act]:continue
                        good=p if act==5 else 1-p
                        if good:knots.add(fee-1)
                        if good<1:knots.add(fee+1)
            r=load('results/'+law+'_k1_c1/RESULT.json')['result'];etas=[frac(row['eta']) for row in r['eta_bounds']];assert len(etas)==len(set(etas))==462 and etas==sorted(knots)
            phase_multipliers=0;objective_multipliers=0;negative=0
            for row in r['eta_bounds']:
                lm=list(map(frac,row['objective_lam']));assert len(lm)==4 and all(x>=0 for x in lm);objective_multipliers+=1
                for event in row['phase']:
                    if 'lam' in event:
                        lm=list(map(frac,event['lam']));assert len(lm)==4 and all(x>=0 for x in lm) and sum(lm)<=1;phase_multipliers+=1
                    if 'upper' in event and frac(event['upper'])<0:negative+=1
                if row['excluded']:assert any('upper' in e and frac(e['upper'])<0 for e in row['phase'])
            assert max(frac(row['upper']) for row in r['eta_bounds'] if not row['excluded'])==frac(r['upper'])
            results[law]={'all_loss_atoms':len(knots),'saved_eta_unique_sorted_complete':True,'objective_nonnegative_multiplier_vectors':objective_multipliers,'phase_nonnegative_sum_le1_vectors':phase_multipliers,'strict_negative_phase_rows':negative,'global_upper_aggregation_exact':True}
    report={'completed':True,'laws':results,'new_DP_LP_PMF_Actor_worlds':0,'inherited_DP_values_independently_repriced':False,'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-t,'source':pin(Path(__file__).read_bytes())}
    out=base/'attainment_v1/UPPER_SCOPE_REVIEW.public.json';assert not out.exists();out.write_text(json.dumps(report,sort_keys=True,indent=2)+'\n');print(json.dumps({'output':pin(out.read_bytes()),'CPU_seconds':report['CPU_seconds']}))
if __name__=='__main__':main()
