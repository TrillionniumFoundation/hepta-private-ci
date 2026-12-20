"""Validate sealed Linux identities without importing the scientific reader."""

import re

from owner_evidence import read, require


def process_tuple(value):
    names = (
        "boot_id",
        "pid_namespace_device",
        "pid_namespace_inode",
        "starttime_ticks",
        "pid",
    )
    require(
        type(value) is dict
        and set(value) == {"schema", *names}
        and value["schema"] == "hepta.linux-process-identity.v1",
        "complete retained kernel identity schema",
    )
    require(
        type(value["boot_id"]) is str
        and re.fullmatch(
            r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
            value["boot_id"],
        )
        is not None
        and int(value["boot_id"].replace("-", ""), 16) != 0,
        "canonical recorded Linux boot ID",
    )
    for name in names[1:]:
        require(
            type(value[name]) is int
            and 0 <= value[name] < (2**31 if name == "pid" else 2**64),
            "bounded integer kernel identity field",
        )
    require(
        value["pid"] > 0 and value["pid_namespace_inode"] > 0,
        "nonzero PID and namespace inode",
    )
    return tuple(value[name] for name in names)


def check_processes(root, records, source_pin, admission, cold):
    identities = {}
    for stage, row in records.items():
        identity = row["process_identity"]
        identities[stage] = process_tuple(identity)
        before = read(root / (stage.upper() + "_PROCESS_IDENTITY.json"))
        require(
            before
            == {
                "stage": stage,
                "source_pin": source_pin,
                "process_identity": identity,
                "status": "SOURCE_VERIFIED_BEFORE_STAGE",
            },
            "full process identity retained before scientific stage execution",
        )
        require(
            row["stage"] == stage
            and row["source_pin"] == source_pin
            and row["process_id"] == identity["pid"]
            and row["final_process_identity"] == identity
            and row["process_identity_unchanged"] is True,
            "actual stage process remained stable through its postcheck",
        )
    require(len(set(identities.values())) == 4, "four actual stage process lifetimes")
    require(
        admission["schema"] == "hepta.native-parameter-owner-admission.v2"
        and cold["schema"] == "hepta.native-parameter-owner-cold.v2",
        "required process-bound admission/cold versions",
    )
    previous, current = (
        records["admit"]["process_identity"],
        records["cold"]["process_identity"],
    )
    require(
        admission["process_identity"] == previous
        and cold["admission_process_identity"] == previous
        and cold["cold_process_identity"] == current
        and process_tuple(previous) != process_tuple(current),
        "cold lifetime differs from externally sealed admission lifetime",
    )
    for case, prior in admission["cases"].items():
        result = cold["cases"][case]
        require(
            prior["process_identity"] == previous
            and prior["process_id"] == previous["pid"]
            and result["admission_process_identity"] == previous
            and result["cold_process_identity"] == current
            and result["admission_process_id"] == previous["pid"]
            and result["cold_process_id"] == current["pid"],
            "case process evidence matches stage and external admission",
        )
        for stage, identity in (("admission", previous), ("cold", current)):
            require(
                read(root / case / stage / "COST.json")["process_identity"] == identity,
                "completed case finalizer retains actual process identity",
            )
    return {
        "identities": {
            stage: row["process_identity"] for stage, row in records.items()
        },
        "cold_and_admission_same_numeric_pid": previous["pid"] == current["pid"],
        "cold_and_admission_differing_kernel_fields": [
            name for name in previous if previous[name] != current[name]
        ],
        "scope": "sealed trusted-procfs observations; no retroactive reading of old processes",
    }
