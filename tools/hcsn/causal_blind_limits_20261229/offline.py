"""Read the frozen normalized cohort and original decision reports. No network access."""
from pathlib import Path
from hashlib import sha256
import json
import sys

ROOT=Path(__file__).resolve().parent
DATA=ROOT.with_name("causal_blind_targets_20261229")/"INPUT.json"
RESULTS=ROOT.with_name("causal_blind_results_20261229")
PREVIOUS=ROOT.with_name("causal_blind_recheck_20261229")
INPUT_PIN="d493fdd239003a0dd8bc44e2650040be1358ffed2a8b59af3ce27ba845845659"
REPORT_PIN="6c0d4be947ed7264d5d5301f38fcb398046a5fc3519250ec41aa5a69019af472"
RECHECK_PIN="fc3b9f1ede79b305cfffa82950dd0aafbf3072cd9b9e0092246f1ffea5f5ecb3"


def need(value,label):
    if not value:
        raise ValueError(label)


need(sha256((PREVIOUS/"recheck.py").read_bytes()).hexdigest()==RECHECK_PIN,"checker identity")
sys.path.insert(0,str(PREVIOUS))
import recheck as rc
sys.path.pop(0)


def frozen():
    raw=rc.sealed(DATA.parent,DATA.name,INPUT_PIN)
    record=rc.frozen()
    proof=rc.verify(raw,INPUT_PIN,RESULTS,REPORT_PIN,record)
    normalized,index,meta=rc.preprocess(rc.document(raw),record[0])
    return normalized,record[1],proof
