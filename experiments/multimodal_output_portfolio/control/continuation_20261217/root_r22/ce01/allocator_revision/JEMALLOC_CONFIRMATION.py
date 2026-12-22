"""Strict bounded linear-scan parser for the fixed jemalloc e13ca startup confirmation grammar.
Source-only helper. This module does not execute a compiler or establish native CE success.
"""
JEMALLOC_EXPECTED_CONF = "abort_conf:true,confirm_conf:true,narenas:1,retain:false"
_JEMALLOC_REQUIRED = (("abort_conf", "true"), ("confirm_conf", "true"),
                      ("narenas", "1"), ("retain", "false"))
_JEMALLOC_LABELS = (
    "string specified via --with-malloc-conf",
    "string pointed to by the global variable malloc_conf",
    '"name" of the file referenced by the symbolic link named /etc/malloc.conf',
    "value of the environment variable MALLOC_CONF",
    "string pointed to by the global variable malloc_conf_2_conf_harder",
)
_JEMALLOC_HEADER = b"<jemalloc>: malloc_conf #"
_JEMALLOC_OPTION = b"<jemalloc>: -- Set conf value: "
_JEMALLOC_KEY_FIRST = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_"
_JEMALLOC_KEY_REST = _JEMALLOC_KEY_FIRST + b"0123456789"


def parse_jemalloc_confirmation(raw):
    """Accept only complete sequential five-source startup blocks with the fixed settings.

    Other compiler diagnostics are allowed outside blocks. Every allocator-prefixed
    line must match this grammar; unknown allocator warnings and partial/interleaved
    blocks fail. Full original stderr remains the caller's evidence, never this summary.
    """
    if type(raw) is not bytes or len(raw) > 1024 * 1024 or b"\0" in raw:
        raise ValueError("jemalloc_confirmation_invalid_whole_log")
    required = dict(_JEMALLOC_REQUIRED)
    effective = {}
    environment_sets = []
    source, next_source, blocks, sources, settings = 0, 1, 0, 0, 0
    for line in raw.splitlines(keepends=True):
        if b"<jemalloc>:" not in line:
            if source != 0:
                raise ValueError("jemalloc_confirmation_interrupted_startup")
            continue
        if not line.startswith(b"<jemalloc>:") or not line.endswith(b"\n"):
            raise ValueError("jemalloc_confirmation_malformed_or_truncated_line")
        body = line[:-1]
        if body.startswith(_JEMALLOC_HEADER):
            tail = body[len(_JEMALLOC_HEADER):]
            if not tail or tail[0] not in b"12345":
                raise ValueError("jemalloc_confirmation_source_order_or_label")
            ordinal = tail[0] - ord("0")
            prefix = (_JEMALLOC_HEADER + str(ordinal).encode("ascii") + b" (" +
                      _JEMALLOC_LABELS[ordinal - 1].encode("ascii") + b'): "')
            if (ordinal != next_source or not body.startswith(prefix) or len(body) <= len(prefix) or
                    not body.endswith(b'"')):
                raise ValueError("jemalloc_confirmation_source_order_or_label")
            value_raw = body[len(prefix):-1]
            if any(byte < 32 or byte > 126 for byte in value_raw):
                raise ValueError("jemalloc_confirmation_nonprintable_source")
            value = value_raw.decode("ascii")
            if ordinal == 1:
                effective = {}
                environment_sets = []
            if ordinal == 4 and value != JEMALLOC_EXPECTED_CONF:
                raise ValueError("jemalloc_confirmation_environment_source_mismatch")
            sources += 1
            if ordinal == 5:
                if value != "":
                    raise ValueError("jemalloc_confirmation_later_source_nonempty")
                if environment_sets != list(_JEMALLOC_REQUIRED) or effective != required:
                    raise ValueError("jemalloc_confirmation_effective_options_mismatch")
                blocks += 1
                source, next_source = 0, 1
            else:
                source, next_source = ordinal, ordinal + 1
            continue
        if not body.startswith(_JEMALLOC_OPTION) or source == 0:
            raise ValueError("jemalloc_confirmation_unknown_or_outside_option")
        key_raw, separator, value_raw = body[len(_JEMALLOC_OPTION):].partition(b":")
        if (not separator or not key_raw or key_raw[0] not in _JEMALLOC_KEY_FIRST or
                any(byte not in _JEMALLOC_KEY_REST for byte in key_raw) or
                any(byte < 32 or byte > 126 for byte in value_raw)):
            raise ValueError("jemalloc_confirmation_option_grammar")
        key, value = key_raw.decode("ascii"), value_raw.decode("ascii")
        if source == 4:
            index = len(environment_sets)
            if index >= len(_JEMALLOC_REQUIRED) or (key, value) != _JEMALLOC_REQUIRED[index]:
                raise ValueError("jemalloc_confirmation_environment_option_sequence")
            environment_sets.append((key, value))
        if key in required:
            effective[key] = value
        settings += 1
    if source != 0 or blocks == 0:
        raise ValueError("jemalloc_confirmation_missing_or_incomplete_startup")
    return {
        "schema": "CE01.jemalloc-confirmation.v1",
        "complete_startup_blocks": blocks,
        "source_records": sources,
        "option_records": settings,
        "required_effective_options": required,
        "every_environment_source_exact": True,
        "every_later_source_explicitly_empty": True,
        "raw_stderr_bytes": len(raw),
        "compiler_success_or_memory_fit_inferred": False,
    }
