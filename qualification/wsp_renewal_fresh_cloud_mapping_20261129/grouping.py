"""Pure whole-world layout arithmetic; this module does not write archives."""
MIB = 1 << 20
WORLD_LIMIT = 32 * MIB
GROUP_LIMIT = 64 * MIB
GROUP_SLOTS = 29
GROUP_TOTAL_LIMIT = 448 * MIB
METADATA_LIMIT = 8 * MIB
COLLECT_LIMIT = 512 * MIB
LOG_AND_RECEIPT_RESERVE = 24 * MIB
END_RECORD = 22
ARTIFACTS = tuple(f"GROUP_{i:02d}.zip" for i in range(GROUP_SLOTS)) + (
    "CURRENT_WORLD.bin", "MANIFEST.json", "LEDGER.json")


def member_name(index):
    if type(index) is not int or not 0 <= index < 512:
        raise ValueError("fixed whole-world index")
    return f"world_{index:04d}.bin"


def member_bytes(index, size):
    if type(size) is not int or not 0 <= size <= WORLD_LIMIT:
        raise ValueError("complete world too large")
    name_size = len(member_name(index).encode("ascii"))
    # ZIP_STORED, ASCII, known CRC/sizes, no descriptor/extra/comment/ZIP64.
    return size + 30 + 46 + 2 * name_size


def layout(sizes):
    if len(sizes) > 512:
        raise ValueError("fixed stratum size")
    groups = [[]]
    lengths = [END_RECORD]
    for index, size in enumerate(sizes):
        addition = member_bytes(index, size)
        if lengths[-1] + addition > GROUP_LIMIT:
            groups.append([])
            lengths.append(END_RECORD)
        if len(groups) > GROUP_SLOTS:
            raise ValueError("declared artifact count")
        groups[-1].append(index)
        lengths[-1] += addition
        # All 29 declared files exist, including valid empty ZIPs.
        declared_group_bytes = sum(lengths) + (GROUP_SLOTS-len(groups))*END_RECORD
        if declared_group_bytes > GROUP_TOTAL_LIMIT:
            raise ValueError("fixed committed group budget; preserve prior prefix")
    return {"groups":groups, "sizes":lengths,
            "all_declared_group_bytes":sum(lengths)+(GROUP_SLOTS-len(groups))*END_RECORD}


def bounds():
    maximum_addition = member_bytes(511, WORLD_LIMIT)
    # Every closed greedy group is strictly above this lower bound.
    closed_lower = GROUP_LIMIT-maximum_addition
    conservative_groups = GROUP_TOTAL_LIMIT//closed_lower+2
    return {
        "declared_artifacts":len(ARTIFACTS),
        "all_group_bytes":GROUP_TOTAL_LIMIT,
        "current_world_bytes":WORLD_LIMIT,
        "metadata_bytes":METADATA_LIMIT,
        "declared_retention_bytes":GROUP_TOTAL_LIMIT+WORLD_LIMIT+METADATA_LIMIT,
        "log_and_receipt_reserve_bytes":LOG_AND_RECEIPT_RESERVE,
        "whole_job_retained_bytes":COLLECT_LIMIT,
        "replacement_duplicate_bytes":GROUP_LIMIT,
        "named_data_peak_bytes":GROUP_TOTAL_LIMIT+WORLD_LIMIT+METADATA_LIMIT+GROUP_LIMIT,
        "retention_plus_replacement_peak_bytes":COLLECT_LIMIT+GROUP_LIMIT,
        "scientific_workspace_minimum_bytes":640*MIB,
        "conservative_nonempty_group_bound":conservative_groups,
        "external_collect_limit_bytes":1<<30,
    }
