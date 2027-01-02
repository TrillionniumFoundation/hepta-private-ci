"""Contact-region control on the same admitted finite tree; no physical-law claim."""
from fractions import Fraction as F
from finite_terminal_control import Arithmetic, MAX_GRID_POINTS, admit
from contact_region_helpers import (arithmetic_scope, moment_bellman,
                                    contact_domain, evaluate_cell, split_boxes)


class CellWorkLimit(ValueError):
    pass


def improve_incumbent(journal, cell):
    prior = journal["incumbent"]
    if prior is None or cell["policy_lower"] > prior["lower"]:
        selected = {"cell_id": cell["id"], "lower": cell["policy_lower"],
                    "G": cell["M"], "J_band": cell["objective_return"][0],
                    "choices": cell["bellman"]["choices"], "atoms": cell["law_return"][0]}
        journal["incumbent_history"].append(selected)
        journal["incumbent"] = selected


def refresh_bounds(arithmetic, journal):
    cover = tuple(journal["active_cover"])
    if not cover or journal["incumbent"] is None:
        return
    cells = journal["cells"]
    if any(cells[index]["status"] != "COMPLETE" for index in cover):
        raise ValueError("only completed cells can cover the contact domain")
    row = {"cover": cover, "upper": max(cells[index]["upper"] for index in cover),
           "lower": journal["incumbent"]["lower"], "status": "PAIR_RETAINED"}
    journal["bound_history"].append(row)
    journal["active_bound"] = row
    if row["lower"] > row["upper"]:
        raise ValueError("inconsistent covering bounds")
    row["gap"] = arithmetic.sub(row["upper"], row["lower"])
    prior = journal["last_valid_bounds"]
    if prior is not None and (row["upper"] > prior["upper"] or row["lower"] < prior["lower"]):
        raise ValueError("cover upper or incumbent lower lost monotonicity")
    row["status"] = "COMPLETE"
    journal["last_valid_bounds"] = row
    journal["active_bound"] = None


def run_cell(problem, box, parent_id, max_calls, arithmetic, journal):
    index = len(journal["cells"])
    row = {"id": index, "parent_id": parent_id, "box": box,
           "status": "PLANNED", "arithmetic": {}}
    journal["cells"].append(row)
    journal["cell_attempts"] += 1
    journal["active_cell"] = index
    pending = journal["pending_split"]
    if pending is not None:
        pending["children"].append(index)
    if journal["cell_calls_started"] >= max_calls:
        row["status"] = "NOT_STARTED_WORK_LIMIT"
        raise CellWorkLimit("contact cell-call budget exhausted with covering parent retained")
    journal["cell_calls_started"] += 1
    inherited = None if parent_id is None else journal["cells"][parent_id]["upper"]
    with arithmetic_scope(arithmetic, journal, row["arithmetic"], "cell:" + str(index)):
        result = evaluate_cell(problem, box, arithmetic, row, inherited)
        if result is not row:
            raise ValueError("cell result identity")
    row["status"] = "COMPLETE"
    journal["cell_calls_returned"] += 1
    improve_incumbent(journal, row)
    journal["active_cell"] = None
    return index


def solve_contact_regions(problem, *, contact_lambda_upper, tolerance,
                          max_cell_calls, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-owned contact journal required")
    journal.update({"schema": "hepta.finite-terminal-contact.v2", "status": "ENTERED",
                    "input": problem, "parameters": {"contact_lambda_upper": contact_lambda_upper,
                    "tolerance": tolerance, "max_cell_calls": max_cell_calls},
                    "moments": {}, "domain": {}, "cells": [], "active_cover": (),
                    "splits": [], "pending_split": None, "active_cell": None,
                    "incumbent": None, "incumbent_history": [], "bound_history": [],
                    "active_bound": None, "last_valid_bounds": None,
                    "moment_calls_started": 0, "moment_calls_returned": 0,
                    "cell_attempts": 0, "cell_calls_started": 0, "cell_calls_returned": 0,
                    "first_error": None, "secondary_errors": [], "active_scope": None,
                    "old_solve_calls": 0, "model_calls": 0, "provider_calls": 0})
    arithmetic = Arithmetic(journal)
    try:
        if type(max_cell_calls) is not int or not 1 <= max_cell_calls <= MAX_GRID_POINTS:
            raise ValueError("bounded exact contact call count required")
        arithmetic.checked(tolerance)
        if tolerance < 0:
            raise ValueError("nonnegative exact tolerance required")
        journal["original_admission"] = {}
        with arithmetic_scope(arithmetic, journal, journal["original_admission"], "original-admission"):
            journal["original_support_width"] = admit(problem, arithmetic)
        for name in ("mean_min", "mean_max", "second_max"):
            record = {"arithmetic": {}}
            journal["moments"][name] = record
            journal["moment_calls_started"] += 1
            with arithmetic_scope(arithmetic, journal, record["arithmetic"], "moment:" + name):
                moment_bellman(problem, name, arithmetic, record)
            journal["moment_calls_returned"] += 1
        journal["domain"]["arithmetic"] = {}
        with arithmetic_scope(arithmetic, journal, journal["domain"]["arithmetic"], "contact-domain"):
            root_box = contact_domain(problem, journal["moments"], contact_lambda_upper,
                                      arithmetic, journal["domain"])
        root_id = run_cell(problem, root_box, None, max_cell_calls, arithmetic, journal)
        journal["active_cover"] = (root_id,)
        journal["coverage_status"] = "COMPLETE_CONTACT_DOMAIN"
        refresh_bounds(arithmetic, journal)
        while journal["last_valid_bounds"]["gap"] > tolerance:
            cover_before = tuple(journal["active_cover"])
            parent_id = max(cover_before, key=lambda index: (journal["cells"][index]["upper"], -index))
            parent = journal["cells"][parent_id]
            split = {"parent_id": parent_id, "cover_before": cover_before,
                     "children": [], "status": "ENTERED", "arithmetic": {}}
            journal["splits"].append(split)
            journal["pending_split"] = split
            with arithmetic_scope(arithmetic, journal, split["arithmetic"],
                                  "split:" + str(len(journal["splits"]) - 1)):
                boxes = split_boxes(parent, problem, arithmetic, split)
            first = run_cell(problem, boxes[0], parent_id, max_cell_calls, arithmetic, journal)
            refresh_bounds(arithmetic, journal)
            second = run_cell(problem, boxes[1], parent_id, max_cell_calls, arithmetic, journal)
            refresh_bounds(arithmetic, journal)
            if tuple(journal["active_cover"]) != cover_before:
                raise ValueError("parent coverage changed before both children returned")
            if any(journal["cells"][index]["status"] != "COMPLETE" for index in (first, second)):
                raise ValueError("both complete children are required for retirement")
            new_cover = tuple(index for index in cover_before if index != parent_id) + (first, second)
            split["cover_after"] = new_cover
            journal["active_cover"] = new_cover
            split["status"] = "COMMITTED"
            journal["pending_split"] = None
            refresh_bounds(arithmetic, journal)
        bounds = journal["last_valid_bounds"]
        result = {"status": "COMPLETE_FOR_DECLARED_FINITE_TREE", "tolerance_reached": True,
                  "global_lower": bounds["lower"], "global_upper": bounds["upper"],
                  "selected_global_gap_upper": bounds["gap"], "selected_policy": journal["incumbent"],
                  "contact_box": journal["domain"]["box"], "active_cover": tuple(journal["active_cover"]),
                  "moment_calls_returned": journal["moment_calls_returned"],
                  "cell_calls_returned": journal["cell_calls_returned"],
                  "arithmetic_operations": arithmetic.operations,
                  "maximum_fraction_bits": arithmetic.maximum_bits,
                  "physical_law_admitted": False, "statistical_error_admitted": False,
                  "old_solve_calls": 0, "model_calls": 0}
        journal["returned_result"] = result
        journal["status"] = "COMPLETE"
        return result
    except BaseException as error:
        row = {"type": type(error).__name__, "message": str(error)}
        if journal["first_error"] is None:
            journal["first_error"] = row
        elif journal["first_error"] != row:
            journal["secondary_errors"].append(row)
        journal["status"] = "FAILED"
        journal["tolerance_reached"] = False
        journal["partial_bound_available"] = journal["last_valid_bounds"] is not None
        raise
    finally:
        journal["arithmetic_operations"] = arithmetic.operations
        journal["maximum_fraction_bits"] = arithmetic.maximum_bits
