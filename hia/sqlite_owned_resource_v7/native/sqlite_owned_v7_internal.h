#ifndef HEPTA_SQLITE_OWNED_V7_INTERNAL_H
#define HEPTA_SQLITE_OWNED_V7_INTERNAL_H
#include "sqlite_owned_v7.h"
#include "sqlite3.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>

struct hso7_cancel { atomic_uint references; atomic_bool requested; };
struct hso7_session {
    pthread_t thread;
    char *filename;
    sqlite3 *database_handle;
    sqlite3_stmt *statement;
    hso7_expected expected;
    unsigned char policy_state[208];
    uint64_t policy[19];
    hso7_cancel *cancel;
    void *commit_context;
    hso7_commit_allowed_fn commit_allowed;
    hso7_commit_fence_fn commit_fence;
    hso7_files *files;
    int file_scoped;
    unsigned statement_id;
    int initialized, quarantine, cancel_applied, body_failed, statement_done;
};
struct hso7_owned_error {
    int capture_status, returned, extended;
    unsigned char *message;
    size_t message_bytes;
};
struct hso7_effect {
    hso7_snapshot result;
    struct hso7_owned_error errors[5];
    hso7_transition transitions[8];
    hso7_file_result files;
};
struct hso7_owned_cell {
    int storage_class;
    int64_t integer;
    uint64_t real_bits;
    unsigned char *bytes;
    size_t byte_count;
};
struct hso7_row { size_t columns; struct hso7_owned_cell *cells; };
struct hso7_statement { unsigned parameters; const char *sql; };
extern const struct hso7_statement hso7_statements[10];

/* Fixed retained ef784 producer's borrowed-buffers entry, renamed at link. */
extern uint64_t hso7_hia_settlement(const void *, uint64_t, void *, uint64_t,
                                    void *, uint64_t);
int hso7_on_thread(const hso7_session *);
int hso7_start(hso7_session *, const hso7_expected *, unsigned, hso7_effect **);
int hso7_complete(hso7_session *, hso7_effect *, int);
int hso7_policy(hso7_session *, unsigned, uint64_t, uint64_t, uint64_t, uint64_t);
int hso7_sync_cancel(hso7_session *);
int hso7_commit_admitted(hso7_session *);
int hso7_fence_commit_gate(hso7_session *);
void hso7_capture(hso7_effect *, unsigned, int, sqlite3 *);
void hso7_quarantine(hso7_session *);
int hso7_copy_row(hso7_session *, hso7_row **);
int hso7_body_admitted(const hso7_session *);
void hso7_files_effect_init(hso7_session *, hso7_effect *);
int hso7_files_effect_start(hso7_session *, hso7_effect *, unsigned);
int hso7_files_effect_complete(hso7_session *, hso7_effect *, int);
int hso7_files_opened(hso7_session *, hso7_effect *);
#endif
