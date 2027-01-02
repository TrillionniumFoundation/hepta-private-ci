"""Closed genuine source types, original Work, and explicit scope boundaries."""
from h36_weight_terminal_v1.common import need, digest
from h36_weight_terminal_v1.contract import (
    PreparedFamily, require_family as require_old_family)
from h36_weight_table_v1.contract import (
    SharedTableSession, require_session as require_old_session, profile)
from h36_p256_table_graph_v1.contract import Grid
from .types import (BankFamily, BankTableSession, Selection, EnvelopeEvidence,
    AttainedPathEvidence, TABLE_INTENT, _TOKEN)


def require_family(value, work):
    if type(value) is PreparedFamily:
        require_old_family(value, work)
        return
    need(type(value) is BankFamily and value._token is _TOKEN,
         "NEW_BANK_FAMILY_REQUIRED")
    need(value.work is work and value.journal.work is work
         and value.work_binding == (work.limit, work.deadline_ns, work.started_ns),
         "SAME_ORIGINAL_WORK_AND_CLOCK")
    need(value.source_mode in ("DIRECT_ORIGINAL_ACQUISITION",
                               "ORIGINAL_READONLY_CLOSED_BANK",
                               "OPTIMIZED_DIRECT_ACQUISITION",
                               "OPTIMIZED_READONLY_CLOSED_BANK"),
         "ACTUAL_BANK_PRODUCER_MODE")
    need(len(value.members) == len(value.words) == 2
         and value.binding.paid == (True, True), "TWO_ACQUIRED_BANK_COMPONENTS")


def require_session(value, work, expected=None):
    if type(value) is SharedTableSession:
        require_old_session(value, work, expected)
        return
    need(type(value) is BankTableSession and value._token is _TOKEN,
         "NEW_BANK_TABLE_SESSION_REQUIRED")
    need(type(value.family) is BankFamily, "NO_OLD_FAMILY_TOKEN_COERCION")
    require_family(value.family, work)
    need(value.work is work and value.work_binding == value.family.work_binding,
         "SAME_SESSION_WORK")
    need(type(value.grid) is Grid and value.grid.n == 32
         and value.profile == profile(), "ORIGINAL_SHARED_TABLE_PROFILE")
    rows = [r for r in value.family.journal.rows if r["name"] == TABLE_INTENT]
    need(len(rows) == 1 and rows[0]["sha256"] == value.intent_digest,
         "RETAINED_UNIQUE_BANK_TABLE_INTENT")
    if expected is not None:
        digest(expected)
        need(value.digest == expected, "EXPECTED_BANK_TABLE_SESSION")


def require_selection(value, session, work):
    require_session(session, work)
    need(type(value) is Selection and value._token is _TOKEN
         and value.session is session and len(value.choices) == len(value.masks) == 4,
         "SAME_PRIVATE_ATTAINED_SELECTION")


def require_envelope(value, session, work):
    need(type(value) is EnvelopeEvidence and value._token is _TOKEN
         and value.session is session, "SAME_PRIVATE_ATTAINED_ENVELOPE")
    require_selection(value.selection, session, work)


def require_attained(value, work):
    need(type(value) is AttainedPathEvidence and value._token is _TOKEN,
         "LOCAL_ATTAINED_PATH_EVIDENCE")
    require_envelope(value.envelope, value.session, work)


def source_kind(session):
    return ("ORIGINAL_RECORDED_FAMILY" if type(session) is SharedTableSession
            else "ACTUAL_CLOSED_BANK_CONDITIONAL_ARITHMETIC")


def remember(m, error):
    """Never replace an active error if diagnostic allocation itself fails."""
    try:
        m.failed(error)
    except BaseException:
        try:
            m.p["secondary_diagnostic_lost"] = True
        except BaseException:
            pass
