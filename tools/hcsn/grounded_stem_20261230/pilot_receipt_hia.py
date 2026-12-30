"""Optional HIA v9 parity check for the numeric subrecord only. Never authorizes."""
import json
from pathlib import Path
from tools.hcsn.grounded_stem_20261230 import pulse_word


def confirm(d, word):
    """Return the numeric part if HIA matches the received projection, else None.

    This only checks the 21 digits. The host must first validate the entire
    canonical record, both endpoints and the independent expected draft.
    """
    def count(v):
        if v is None:
            return "000"
        if type(v) is not int or not 1 <= v <= 99:
            raise ValueError("quantity")
        return f"1{v:02d}"
    want = [d["tx"][1:],d["date"].replace("-",""),
            "00000" if d["time"] is None else "1"+d["time"].replace(":",""),
            count(d["people"]),count(d["rooms"]),count(d["nights"])]
    heard = pulse_word.read(word,21,True)
    if heard is None or pulse_word.fields(heard)!=want or pulse_word.emit(heard,True)!=word:
        return None
    return heard


def check(examples):
    valid=bad=0
    for row in examples["vectors"]:
        d,word=row["draft"],row["word"]
        if confirm(d,word)!=row["digits"]:
            raise ValueError("HIA mismatch")
        valid+=1
        for k in (0,5,29,86,107,109):
            z=word[:k]+("1" if word[k]=="4" else "4")+word[k+1:]
            if confirm(d,z) is not None:
                raise ValueError("unexpected match")
            bad+=1
    return dict(numericMatches=valid,singleSubstitutionsRejected=bad,release=False)


if __name__=="__main__":
    p=Path(__file__).with_name("pilot_receipt_dev.json")
    print(json.dumps(check(json.loads(p.read_bytes())),sort_keys=True))
