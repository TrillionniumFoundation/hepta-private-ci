"""Load only the pinned original definitions needed by the E6 bridge."""
import ast
import copy
import hashlib
import json
import math

def selected(raw, name, functions, constants, namespace):
    tree = ast.parse(raw, filename=name)
    chosen, found = [], set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in functions:
            chosen.append(node)
            found.add(node.name)
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in constants:
                ast.literal_eval(node.value)
                chosen.append(node)
                found.add(target.id)
    if found != set(functions) | set(constants):
        raise ValueError("Original definition set differs: " + name)
    module = ast.fix_missing_locations(ast.Module(body=chosen, type_ignores=[]))
    exec(compile(module, name, "exec"), namespace)
    return namespace

def load_original(np, torch, raw):
    public_old = selected(raw["legacy_task.py"], "legacy_task.py",
                          ("public_features",), (), {"np": np})["public_features"]
    public_new = selected(raw["joint_task.py"], "joint_task.py",
                          ("public_features",), (),
                          {"np": np, "legacy_public_features": public_old})["public_features"]
    deploy = selected(raw["joint_deploy.py"], "joint_deploy.py",
                      ("prior_mass", "NumpyPolicy"), ("SCHEMA", "THRESHOLDS"),
                      {"np": np, "public_features": public_new})
    kernel = selected(raw["joint_kernel.py"], "joint_kernel.py",
        ("normal_cdf", "normal_interval", "basis", "validate_physical",
         "reset_weights", "generator_from_physical", "physical_from_raw",
         "DifferentiableRenewalCell"),
        ("VERSION", "RAW_NAMES", "HORIZONS", "THRESHOLDS"),
        {"math": math, "torch": torch, "nn": torch.nn})
    model = selected(raw["joint_model.py"], "joint_model.py",
        ("nominal_raw", "prior_mass", "identity", "FullGenerator", "Policy"),
        ("FAMILIES", "SCHEMA", "HEAD_SEED", "CORE_SEED", "THRESHOLDS"),
        {"copy": copy, "hashlib": hashlib, "json": json, "np": np,
         "torch": torch, "nn": torch.nn, "public_features": public_new,
         "NumpyPolicy": deploy["NumpyPolicy"],
         "DifferentiableRenewalCell": kernel["DifferentiableRenewalCell"]})
    return deploy["NumpyPolicy"], model["Policy"], kernel
