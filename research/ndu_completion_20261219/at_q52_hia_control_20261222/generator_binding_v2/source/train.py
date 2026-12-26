"""One fixed, train-only, twelve-fit continuation after actual qualification."""
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time
import traceback

import numpy as np
import torch

from common import (ARMS, PLAN, SEEDS, dump, identity, initial, manifest, npz, options,
                    read_training, require, runtime, tensor_data, verify)


def parameter_identity(model):
    return {name: hashlib.sha256(parameter.detach().cpu().numpy().tobytes()).hexdigest()
            for name, parameter in model.named_parameters()}


def qualification_gate(args):
    receipt = json.loads(args.qualification_receipt.read_bytes())
    require(identity(args.qualification_receipt)["sha256"] == args.qualification_receipt_sha256,
            "Qualification execution receipt changed")
    require(receipt["schema"] == "hepta.joint-low-cost-training.qualification-exit.v1"
            and receipt["actual_exit_code"] == 0 and receipt["terminal_state"] == "succeeded"
            and all(receipt[k] is True for k in ("output_complete", "output_durable", "exit_confirmed"))
            and receipt["source_freeze_sha256"] == args.freeze_sha256, "Actual qualification exit did not close")
    path = args.qualification / "MANIFEST.json"
    require(identity(path)["sha256"] == receipt["qualification_manifest_sha256"], "Qualification manifest differs")
    files = json.loads(path.read_bytes())
    require(set(files) == {str(p.relative_to(args.qualification)) for p in args.qualification.rglob("*")
                           if p.is_file() and p != path}, "Incomplete qualification originals")
    for name, expected in files.items():
        member = args.qualification / name
        require(member.resolve().is_relative_to(args.qualification.resolve()) and identity(member) == expected,
                "Changed qualification member")
    result = json.loads((args.qualification / "RESULT.json").read_bytes())
    require(result["schema"] == "hepta.joint-low-cost-training.qualification.v1"
            and result["passed"] is True and result["exit_code"] == 0 and result["optimizer_updates"] == 0
            and result["plan"] == PLAN and result["completed_seeds"] == list(SEEDS)
            and result["identity_before"] == result["identity_after"] == verify(args), "Wrong scientific qualification")
    return receipt


def check_outcome(outcome):
    require(all(bool(torch.isfinite(v).all()) for v in outcome.values()), "Nonfinite training outcome")
    require(bool((outcome["quality"] >= -2e-13).all()) and bool((outcome["quality"] <= 1 + 2e-13).all())
            and bool((outcome["macs"] <= 18000).all()), "Invalid terminal utility or resource support")
    if "mass" in outcome:
        require(bool((outcome["mass"] >= 0).all())
                and bool((outcome["mass"].sum(-1) - 1).abs().le(PLAN["mass_sum_atol"]).all()),
                "Training terminal law is not normalized")

