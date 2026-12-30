"""Post-freeze synthetic counterexamples. These describe limitations, not extra successes."""
from hashlib import sha256
import json
from pathlib import Path
import argument_state as model
import hia_q38 as h

CASES=(
 ('forgot_artist',('Find songs.',5),('I forgot',5,'Which artist?'),False),
 ('unverified_city',('What is the weather tomorrow?',2),('Canada',0,'Which city?'),False),
 ('affirmative_paraphrase',('Play the song Glass Moon.',3),('Absolutely.',6,'Should I play the song Glass Moon?'),True),
 ('lowercase_city',('What is the weather tomorrow?',2),('san diego',0,'Which city?'),True))


def probe(engine):
    output={}
    for name,opening,reply,desired in CASES:
        s=model.DraftState(engine)
        s.step(*opening)
        emitted=s.step(*reply) is not None
        output[name]=dict(desired=desired,emitted=emitted,final_status=s.status)
    return output


if __name__=='__main__':
    data=probe(h.CarryNative())
    if data!=probe(h.CarryAssembly()):
        raise ValueError('different backends')
    print(json.dumps(dict(sha256=sha256(Path(model.__file__).read_bytes()).hexdigest(),
        synthetic=True,post_freeze=True,cases=data),sort_keys=True,indent=2))
