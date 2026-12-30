"""Independent small linguistic challenge; abstention is an outcome."""
from pathlib import Path
from hashlib import sha256
import json
import second_reader
import controlled_reader
import controlled_slots
import controlled_checked


def main():
    root=Path(__file__).resolve().parent
    case=root/"weights/independent_reader_cases.json"
    digest=lambda p:sha256(p.read_bytes()).hexdigest()
    if digest(case)!="a10e6244c1683af49b431ad2753bceb2daea02783600ec2374a12be92c195a1b":
        raise ValueError("challenge changed")
    if digest(root/"controlled_reader.py")!="a42c7bc1bd8db3e8698977000476d8a1fca9ef34aedfe524ae9fd290f2f05eb4":
        raise ValueError("frozen reader changed")
    cases=json.loads(case.read_text())["cases"]
    result=dict(cases=digest(case),admit_service=False,interpretation="any single proposal queried, 1-indexed rows")
    if digest(root/"controlled_slots.py")!="0a5b8c01b76d8e999194176690d46e8ef5f2cabb415e02743c163bbecb6a4567":
        raise ValueError("exploratory reader changed")
    if digest(root/"controlled_checked.py")!="4064e6ced6e65f705072a9358c97b63864a4e5f6fa5fd1589bcdc3016f3da044":
        raise ValueError("follow-up reader changed")
    for mod in (second_reader,controlled_reader,controlled_slots,controlled_checked):
        out=dict(reader=digest(Path(mod.__file__)),correct=[],invalid_label=[],abstain_valid=[],
                 accepted_veto=[],abstain_veto=[])
        for i,(target,phrase) in enumerate(cases,1):
            supported=[j for j in range(7) if mod.support(phrase,j)]
            if target is None:
                key="accepted_veto" if supported else "abstain_veto"
            elif supported==[target]:
                key="correct"
            else:
                key="invalid_label" if supported else "abstain_valid"
            out[key].append(i)
        result[mod.__name__]=out
    return result


if __name__=="__main__":
    print(json.dumps(main(),indent=2,sort_keys=True))
