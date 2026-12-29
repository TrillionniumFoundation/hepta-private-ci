"""Frozen R350 owner limits; importing creates no scientific objects."""
import hashlib
import json

SEEDS = (34101, 34102)
ARMS = ("joint", "omitted_denominator")
RADIUS_POWERS = (0, 1, 2, 3)
CONTEXTS = ("public_0", "public_1", "public_2", "public_3")
SCIENCE_SECONDS = 480
FINAL_SECONDS = 580
MAX_ARTIFACT_BYTES = 32 * 1024 * 1024  # inherited name: aggregate raw writes
MAX_SINGLE_FILE_BYTES = 2 * 1024 * 1024
MAX_READ_BYTES = 64 * 1024 * 1024
MAX_FILES = 512
TRACE_LIMIT = 1 * 1024 * 1024
BLOCK_WORK_CAP = 2000000
TOTAL_WORK_CAP = 4000000
SCHEMA = "hepta.real-radius.r350.v1"
INPUT_BASENAME = "R350_SAVED_INPUTS.original.tar.gz"
INPUT_ARCHIVE = {"bytes": 3499785,
                 "sha256": "e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb"}
INPUT_INDEX = {"bytes": 24900,
               "sha256": "1bb59cadac2a0cb5e90c695400c638ca2d7be317644485132aa94450f6da85e9"}
INPUT_DATA_BYTES = 20943307
INPUT_EXPANDED_BYTES = 20968207
INPUT_MEMBER_COUNT = 163
INPUT_TAR_MEMBER_COUNT = 164
INPUT_TAR_STREAM_CAP = 22 * 1024 * 1024
INPUT_TOTAL_LOGICAL_READ_CAP = 96 * 1024 * 1024
OUTPUT_ARCHIVE_LIMIT = 4 * 1024 * 1024 - 1


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def decode(data):
    def reject(value):
        raise ValueError("nonfinite JSON token: " + value)
    return json.loads(data, object_pairs_hook=unique, parse_constant=reject)


def pair(value):
    if type(value) is not dict or value.get("denominator_power_of_two") != 160:
        raise ValueError("P160 value interval required")
    low, high = int(value["lower_integer"]), int(value["upper_integer"])
    if low > high:
        raise ValueError("ordered value interval")
    return low, high


def wire(low, high, denominator_power_of_two=160):
    if low > high:
        raise ValueError("ordered comparison interval")
    return {"lower_integer": str(low), "upper_integer": str(high),
            "denominator_power_of_two": denominator_power_of_two}


def classify(low, high):
    if low > 0:
        return "strict_joint_higher"
    if high < 0:
        return "strict_omitted_higher"
    if low == high == 0:
        return "exact_tie"
    return "unresolved"
