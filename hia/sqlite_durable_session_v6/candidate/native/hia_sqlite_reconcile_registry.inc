/* Exact SQL bytes; no caller-provided request SQL. */
typedef struct {
    uint32_t id; size_t bind_count, column_count;
    enum hsb_bind_kind bind_kinds[13];
    const char *column_names[12];
} hsb_reconcile_spec;
static const unsigned char hsb_sql_load_lease_chain[] =
    "SELECT lease_sequence, owner_agent_id, generation, fencing_token,\n                state, authority_epoch, owner_epoch,\n                lease_expires_at_unix_seconds, previous_sha256, lease_sha256\n         FROM cognitive_local_leases\n         WHERE lease_id = ?\n         ORDER BY lease_sequence\n         LIMIT ?";
static const unsigned char hsb_sql_find_admission[] =
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n                generation, fencing_token, event_kind, payload_json,\n                payload_sha256, previous_sha256, event_sha256\n         FROM cognitive_local_events\n         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'admitted'\n         LIMIT 1";
static const unsigned char hsb_sql_find_outbox[] =
    "SELECT outbox_sequence, outbox_id, event_id, occurrence_key,\n                owner_agent_id, generation, fencing_token, topic, payload_json,\n                payload_sha256, previous_sha256, outbox_sha256\n         FROM cognitive_local_outbox\n         WHERE lease_id = ? AND occurrence_key = ?\n         LIMIT 1";
static const unsigned char hsb_sql_current_outcome[] =
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n                generation, fencing_token, event_kind, payload_json,\n                payload_sha256, previous_sha256, event_sha256\n         FROM cognitive_local_events\n         WHERE lease_id = ? AND occurrence_key = ?\n         ORDER BY event_sequence";
static const unsigned char hsb_sql_latest_occurrence_event[] =
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n                generation, fencing_token, event_kind, payload_json,\n                payload_sha256, previous_sha256, event_sha256\n         FROM cognitive_local_events\n         WHERE lease_id = ? AND occurrence_key = ?\n         ORDER BY event_sequence DESC LIMIT 1";
static const unsigned char hsb_sql_lease_fence_is_terminal[] =
    "SELECT state FROM cognitive_local_leases\n         WHERE lease_id = ? AND generation = ? AND fencing_token = ?\n         ORDER BY lease_sequence DESC LIMIT 1";
static const unsigned char hsb_sql_find_transition[] =
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n                generation, fencing_token, event_kind, payload_json,\n                payload_sha256, previous_sha256, event_sha256\n         FROM cognitive_local_events\n         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = ?\n         LIMIT 1";
static const unsigned char hsb_sql_next_event_sequence[] =
    "SELECT MAX(event_sequence) FROM cognitive_local_events WHERE lease_id = ?";
static const unsigned char hsb_sql_event_head[] =
    "SELECT event_sha256 FROM cognitive_local_events\n         WHERE lease_id = ? ORDER BY event_sequence DESC LIMIT 1";
static const unsigned char hsb_sql_insert_event[] =
    "INSERT INTO cognitive_local_events (\n            lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,\n            generation, fencing_token, event_kind, payload_json, payload_sha256,\n            previous_sha256, event_sha256, recorded_at_unix_seconds\n         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)";
static const hsb_registered_statement hsb_reconcile_registered[10] = {
    {HSB_RECONCILE_LOAD_LEASE_CHAIN, hsb_sql_load_lease_chain, sizeof(hsb_sql_load_lease_chain) - 1},
    {HSB_RECONCILE_FIND_ADMISSION, hsb_sql_find_admission, sizeof(hsb_sql_find_admission) - 1},
    {HSB_RECONCILE_FIND_OUTBOX, hsb_sql_find_outbox, sizeof(hsb_sql_find_outbox) - 1},
    {HSB_RECONCILE_CURRENT_OUTCOME, hsb_sql_current_outcome, sizeof(hsb_sql_current_outcome) - 1},
    {HSB_RECONCILE_LATEST_OCCURRENCE_EVENT, hsb_sql_latest_occurrence_event, sizeof(hsb_sql_latest_occurrence_event) - 1},
    {HSB_RECONCILE_LEASE_FENCE_IS_TERMINAL, hsb_sql_lease_fence_is_terminal, sizeof(hsb_sql_lease_fence_is_terminal) - 1},
    {HSB_RECONCILE_FIND_TRANSITION, hsb_sql_find_transition, sizeof(hsb_sql_find_transition) - 1},
    {HSB_RECONCILE_NEXT_EVENT_SEQUENCE, hsb_sql_next_event_sequence, sizeof(hsb_sql_next_event_sequence) - 1},
    {HSB_RECONCILE_EVENT_HEAD, hsb_sql_event_head, sizeof(hsb_sql_event_head) - 1},
    {HSB_RECONCILE_INSERT_EVENT, hsb_sql_insert_event, sizeof(hsb_sql_insert_event) - 1},
};
static const hsb_reconcile_spec hsb_reconcile_specs[10] = {
    {HSB_RECONCILE_LOAD_LEASE_CHAIN, 2, 10, {HSB_BIND_TEXT, HSB_BIND_I64}, {"lease_sequence", "owner_agent_id", "generation", "fencing_token", "state", "authority_epoch", "owner_epoch", "lease_expires_at_unix_seconds", "previous_sha256", "lease_sha256"}},
    {HSB_RECONCILE_FIND_ADMISSION, 2, 11, {HSB_BIND_TEXT, HSB_BIND_TEXT}, {"event_sequence", "event_id", "occurrence_key", "owner_agent_id", "generation", "fencing_token", "event_kind", "payload_json", "payload_sha256", "previous_sha256", "event_sha256"}},
    {HSB_RECONCILE_FIND_OUTBOX, 2, 12, {HSB_BIND_TEXT, HSB_BIND_TEXT}, {"outbox_sequence", "outbox_id", "event_id", "occurrence_key", "owner_agent_id", "generation", "fencing_token", "topic", "payload_json", "payload_sha256", "previous_sha256", "outbox_sha256"}},
    {HSB_RECONCILE_CURRENT_OUTCOME, 2, 11, {HSB_BIND_TEXT, HSB_BIND_TEXT}, {"event_sequence", "event_id", "occurrence_key", "owner_agent_id", "generation", "fencing_token", "event_kind", "payload_json", "payload_sha256", "previous_sha256", "event_sha256"}},
    {HSB_RECONCILE_LATEST_OCCURRENCE_EVENT, 2, 11, {HSB_BIND_TEXT, HSB_BIND_TEXT}, {"event_sequence", "event_id", "occurrence_key", "owner_agent_id", "generation", "fencing_token", "event_kind", "payload_json", "payload_sha256", "previous_sha256", "event_sha256"}},
    {HSB_RECONCILE_LEASE_FENCE_IS_TERMINAL, 3, 1, {HSB_BIND_TEXT, HSB_BIND_I64, HSB_BIND_TEXT}, {"state"}},
    {HSB_RECONCILE_FIND_TRANSITION, 3, 11, {HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT}, {"event_sequence", "event_id", "occurrence_key", "owner_agent_id", "generation", "fencing_token", "event_kind", "payload_json", "payload_sha256", "previous_sha256", "event_sha256"}},
    {HSB_RECONCILE_NEXT_EVENT_SEQUENCE, 1, 1, {HSB_BIND_TEXT}, {"MAX(event_sequence)"}},
    {HSB_RECONCILE_EVENT_HEAD, 1, 1, {HSB_BIND_TEXT}, {"event_sha256"}},
    {HSB_RECONCILE_INSERT_EVENT, 13, 0, {HSB_BIND_TEXT, HSB_BIND_I64, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_I64, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_TEXT, HSB_BIND_I64}, {NULL}},
};
