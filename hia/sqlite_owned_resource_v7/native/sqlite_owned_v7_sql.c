/* Generated from the two exact SQLx source identities; no query rewrite. */
#include "sqlite_owned_v7_internal.h"
const struct hso7_statement hso7_statements[10] = {
  { 2,
    "SELECT lease_sequence, owner_agent_id, generation, fencing_token,\n"
    "                state, authority_epoch, owner_epoch,\n"
    "                lease_expires_at_unix_seconds, previous_sha256, lease_sha256\n"
    "         FROM cognitive_local_leases\n"
    "         WHERE lease_id = ?\n"
    "         ORDER BY lease_sequence\n"
    "         LIMIT ?"
  },
  { 2,
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n"
    "                generation, fencing_token, event_kind, payload_json,\n"
    "                payload_sha256, previous_sha256, event_sha256\n"
    "         FROM cognitive_local_events\n"
    "         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = 'admitted'\n"
    "         LIMIT 1"
  },
  { 2,
    "SELECT outbox_sequence, outbox_id, event_id, occurrence_key,\n"
    "                owner_agent_id, generation, fencing_token, topic, payload_json,\n"
    "                payload_sha256, previous_sha256, outbox_sha256\n"
    "         FROM cognitive_local_outbox\n"
    "         WHERE lease_id = ? AND occurrence_key = ?\n"
    "         LIMIT 1"
  },
  { 2,
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n"
    "                generation, fencing_token, event_kind, payload_json,\n"
    "                payload_sha256, previous_sha256, event_sha256\n"
    "         FROM cognitive_local_events\n"
    "         WHERE lease_id = ? AND occurrence_key = ?\n"
    "         ORDER BY event_sequence"
  },
  { 2,
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n"
    "                generation, fencing_token, event_kind, payload_json,\n"
    "                payload_sha256, previous_sha256, event_sha256\n"
    "         FROM cognitive_local_events\n"
    "         WHERE lease_id = ? AND occurrence_key = ?\n"
    "         ORDER BY event_sequence DESC LIMIT 1"
  },
  { 3,
    "SELECT state FROM cognitive_local_leases\n"
    "         WHERE lease_id = ? AND generation = ? AND fencing_token = ?\n"
    "         ORDER BY lease_sequence DESC LIMIT 1"
  },
  { 3,
    "SELECT event_sequence, event_id, occurrence_key, owner_agent_id,\n"
    "                generation, fencing_token, event_kind, payload_json,\n"
    "                payload_sha256, previous_sha256, event_sha256\n"
    "         FROM cognitive_local_events\n"
    "         WHERE lease_id = ? AND occurrence_key = ? AND event_kind = ?\n"
    "         LIMIT 1"
  },
  { 1,
    "SELECT MAX(event_sequence) FROM cognitive_local_events WHERE lease_id = ?"
  },
  { 1,
    "SELECT event_sha256 FROM cognitive_local_events\n"
    "         WHERE lease_id = ? ORDER BY event_sequence DESC LIMIT 1"
  },
  { 13,
    "INSERT INTO cognitive_local_events (\n"
    "            lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,\n"
    "            generation, fencing_token, event_kind, payload_json, payload_sha256,\n"
    "            previous_sha256, event_sha256, recorded_at_unix_seconds\n"
    "         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
  },
};
