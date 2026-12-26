"""Build an offline-tested local policy once. Failed candidates never enter the stream."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from circuit import online,stream,write,save,load,sha256
from train import domain,certify
from functools import lru_cache


@lru_cache(maxsize=1)
def _table():
    return domain()


def bind(blob):
    """Return the E6 suffix unchanged if the candidate fails any domain case."""
    if type(blob) is not bytes or len(blob)>4096:
        return online.original.stream,dict(accepted=False,reason='invalid parameter bytes')
    try:
        weights = load(blob)
    except (ValueError,OverflowError,TypeError,RecursionError):
        return online.original.stream,dict(accepted=False,reason='invalid parameter encoding')
    result = certify(weights,_table())
    receipt = dict(accepted=result['accepted'],sha256=sha256(blob).hexdigest(),
                   wrong=result['wrong'],min_margin=result['min_margin'])
    if not result['accepted']:
        return online.original.stream,receipt
    def execute(public):
        return stream(public,weights)
    return execute,receipt


def direct():
    return bind(save(write()))
