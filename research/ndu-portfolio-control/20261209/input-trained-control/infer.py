"""Select a frozen Hepta program and decoder gain from its public encoder context."""
import argparse
import json
from pathlib import Path

import numpy as np

from train import ARMS, GAIN, PROGRAM, choose, feature


class FrozenPortfolio:
    def __init__(self, parameters, catalogue):
        self.parameters = json.loads(Path(parameters).read_bytes())
        rows = json.loads(Path(catalogue).read_bytes())
        self.by_input = {row["public_sha256"]:row for row in rows}
        if len(self.by_input) != len(rows) or len(self.parameters["folds"]) != 5:
            raise ValueError("Expected five frozen models and unique public hashes")

    def decide(self, context, mask, *, public_hash=None, model=None, arm="encoder"):
        values = np.asarray(context, dtype=np.float64)
        if values.shape != (32,) or not np.isfinite(values).all():
            raise ValueError("The original public Hepta context must contain 32 finite values")
        if isinstance(mask, bool) or not isinstance(mask, (int,np.integer)) or not 1 <= mask <= 15:
            raise ValueError("mask must be an integer from 1 through 15")
        if arm not in ARMS:
            raise ValueError("Unknown frozen comparison arm")
        if public_hash is not None:
            record = self.by_input.get(public_hash)
            if record is None:
                raise ValueError("Unknown public hash. Select a frozen model explicitly for a new input.")
            if mask != record["mask"] or (model is not None and model != record["fold"]):
                raise ValueError("Mask or fold disagrees with the registered public identity")
            model = record["fold"]
        if isinstance(model,bool) or not isinstance(model,(int,np.integer)) or not 0 <= model < 5:
            raise ValueError("A registered public hash or a frozen model numbered 0 through 4 is required")
        fold = self.parameters["folds"][model]
        if fold["outer"] != model:
            raise ValueError("Frozen model index mismatch")
        x = feature(values, mask, "encoder" if arm=="encoder" else "mask")[None,:]
        credit = np.asarray(self.parameters["credit_upper"])
        answer = int(choose(fold["rules"][arm],x,credit)[0])
        return {"model":int(model), "option":answer, "program":PROGRAM[answer//3],
                "text_decoder_gain":GAIN[answer%3], "service_credit_upper":int(credit[answer])}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    here = Path(__file__).resolve().parent/"portable"
    p.add_argument("--parameters",type=Path,default=here/"FOLDS-AND-PARAMETERS.json")
    p.add_argument("--catalogue",type=Path,default=here/"FROZEN-560-PREDICTIONS.json")
    p.add_argument("--self-check",type=Path,metavar="OPPORTUNITIES_JSON",
                   help="replay all four frozen decisions for each registered public context")
    p.add_argument("--input",type=Path,help="JSON with context, mask and either public_hash or model")
    p.add_argument("--arm",choices=ARMS,default="encoder")
    args=p.parse_args()
    portfolio=FrozenPortfolio(args.parameters,args.catalogue)
    if (args.self_check is None)==(args.input is None):
        p.error("supply exactly one of --input or --self-check")
    if args.self_check is not None:
        rows=json.loads(args.self_check.read_bytes())
        seen=set()
        for r in rows:
            identity=r["public_sha256"]
            if identity in seen:
                raise ValueError("Duplicate public identity")
            seen.add(identity)
            for arm in ARMS:
                option=portfolio.decide(r["encoder_initial"],r["mask"],public_hash=identity,arm=arm)
                if option["option"]!=portfolio.by_input[identity]["choices"][arm]:
                    raise ArithmeticError("Published action mismatch")
        if seen!=set(portfolio.by_input):
            raise ValueError("Incomplete original catalogue")
        print(json.dumps({"checked_public_inputs":len(seen),"checked_program_and_head_choices":len(seen)*len(ARMS)}))
    else:
        fields=json.loads(args.input.read_bytes())
        print(json.dumps(portfolio.decide(**fields,arm=args.arm)))


if __name__=="__main__":
    main()
