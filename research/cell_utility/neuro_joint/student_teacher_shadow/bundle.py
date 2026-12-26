"""Load the frozen aggregate rules only. No archived transcripts or per-user state at runtime."""
import json
from pathlib import Path

from stream_owner import require
from .session import Local,c

HERE = Path(__file__).parent


def policy():
    prior = json.loads((HERE/"../student_teacher_calibrated/lock.json").read_bytes())
    data = json.loads((HERE/"models.json").read_bytes())
    models = {int(k):v for k,v in data.items()}
    require(set(models)==set(range(1,8)) and c.e.l.summary(models)==prior["policy"],
            "unexpected teacher aggregate")
    return models,{c.MAIN:prior["fit"][c.MAIN]}


def attach(controller,catalog):
    return Local(controller,catalog,*policy())
