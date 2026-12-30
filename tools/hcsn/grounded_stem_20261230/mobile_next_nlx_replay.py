"""Optional CPU replay of the already disclosed first 36 commands, without dispatching Android events."""
import json
from pathlib import Path
import sys
import tempfile
from mobile_next_runtime import offline,check
from mobile_next_model import canonical,digest
from mobile_next_nl_eval import parse_reference
from mobile_next_nl_test import mock
from mobile_next_nl_trial import SEED,stock
from mobile_next_nlx_field import Linguistic
from mobile_next_nlx_trial import LANGUAGE_SHA
from mobile_next_nlx_test import retrospective,examples


def replay(root,raw):
    offline()
    evidence=dict(lexical=retrospective(raw),gate=examples())
    transcript=[]
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as scratch:
        model=Linguistic(root,Path(scratch))
        check(model.info['linguistic']==LANGUAGE_SHA,'child')
        for i,s in enumerate(parse_reference(raw)):
            view=mock()
            for row,node in zip(stock(i,SEED),view):
                node.update(label=row[0],stock=row[1],reserve=row[2])
            value,trace=model.linguistic(s['q'],view)
            answer=(trace['op'],value[0],trace['n']) if value else ('refuse',None,None)
            transcript.append([answer==(s['intent'],s['station'],s['n']),trace])
    evidence.update(transcript_sha256=digest(canonical(transcript)),model=LANGUAGE_SHA,
                    physical_correct=sum(x for x,y in transcript),physical_count=len(transcript))
    return evidence


if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1]),Path(sys.argv[2]).read_bytes()),sort_keys=True))
