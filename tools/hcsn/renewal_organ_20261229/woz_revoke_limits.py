"""A synthetic counterexample to a stronger, history-wide secrecy claim."""
from hashlib import sha256
from pathlib import Path
import json
import hia_q38 as h
import woz_revoke as api


def example(engine):
    rows=[]
    for weekday in ('Monday','Tuesday'):
        m=api.Revocable(engine)
        m.turn('Book a hotel on '+weekday+'.')
        m.turn('Book a restaurant on Monday.')
        m.turn('A train on the same day.')
        out=m.expire('hotel')
        api.core.need('hotel-bookday' not in out and out['restaurant-bookday']=='monday','direct boundary')
        rows.append('train-day' in out)
    api.core.need(rows==[True,False],'lost the comparison witness')
    return dict(synthetic_only=True,hotel_value_cleared_in_both=True,restaurant_unchanged_in_both=True,
                train_value_present_after_agreement=rows[0],
                train_value_present_after_disagreement=rows[1],past_agreement_can_be_inferred=True)


if __name__=='__main__':
    case=example(h.CarryNative())
    api.core.need(case==example(h.CarryAssembly()),'backend parity')
    case['script_sha256']=sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(case,sort_keys=True,indent=2))
