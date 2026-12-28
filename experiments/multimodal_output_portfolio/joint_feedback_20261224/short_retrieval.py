"""External gallery transfer for the frozen full-duration retrieval arms."""
import json
from pathlib import Path
import time
from action_fit import inputs,score,write,AutoConfig,configure,prefix,digest


def evaluate(model,original,full,events,short,selection,weights,receipt,out):
    configure()
    start=time.perf_counter()
    cfg=AutoConfig.from_pretrained(str(model),local_files_only=True,trust_remote_code=False).text_config
    state=prefix(original)
    x=inputs(full,events,True)
    frozen=json.loads(receipt.read_bytes())
    data=inputs(short,selection,False,True)
    report=score(cfg,state,data,x[2],x[2].mean(0),frozen['settings'],frozen['fit'],weights)
    write(out,dict(original=digest(receipt),selection=digest(selection),elapsed=time.perf_counter()-start,
                   evaluation=report))


if __name__=='__main__':
    import sys
    evaluate(*(Path(x) for x in sys.argv[1:]))
