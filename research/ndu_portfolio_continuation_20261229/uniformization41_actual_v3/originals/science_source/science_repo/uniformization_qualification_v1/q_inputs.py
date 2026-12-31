"""Persist all immutable fixture recipes before importing the candidate."""

import importlib
from dataclasses import asdict
from .q_contract import POSITIVE_IDS, REJECTION_CODES, REFERENCE_WORK
from .q_admission import reference_absent
from .q_io import require, wire


def input_document(positives, rejections, recipes):
    return {"schema": "hepta.uniformization-qualification.input-seal.v1",
             "positive": [wire(asdict(x), 65, typed_sequences=True) for x in positives],
             "rejections": [{"fixture": wire(asdict(x), 65, typed_sequences=True),
                              "recipe": wire(y, 65, typed_sequences=True)}
                             for x, y in zip(rejections, recipes)],
             "ordering": "all 32 input recipes persisted before candidate import/call",
             "candidate_calls_before_seal": 0, "reference_calls_before_seal": 0,
             "reference_implementation_imported": False}


def prepare_inputs(writer):
    require(reference_absent(), "REFERENCE_IMPORT_BEFORE_INPUTS")
    fixtures = importlib.import_module("uniformization_block_reference_v1.fixtures")
    positives = fixtures.positive_fixtures()
    rejections = fixtures.rejection_fixtures()
    require(tuple(x.case_id for x in positives) == POSITIVE_IDS, "POSITIVE_ORDER")
    require(tuple((x.case_id, x.expected_code) for x in rejections) == REJECTION_CODES, "REJECTION_ORDER")
    require(tuple(x.reference_operations for x in positives) == REFERENCE_WORK, "REFERENCE_WORK_TABLE")
    require(all(x.reference_calls == 0 for x in rejections), "REJECTION_REFERENCE_ZERO")
    recipes = tuple(fixtures.rejection_recipe(x, positives[6]) for x in rejections)
    value = input_document(positives, rejections, recipes)
    pin = writer.write("INPUT_CASES.json", value)
    require(reference_absent(), "REFERENCE_IMPORT_DURING_INPUTS")
    return positives, rejections, recipes, pin, value
