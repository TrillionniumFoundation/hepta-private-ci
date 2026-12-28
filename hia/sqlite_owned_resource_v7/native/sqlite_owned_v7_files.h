#ifndef HEPTA_SQLITE_OWNED_V7_FILES_H
#define HEPTA_SQLITE_OWNED_V7_FILES_H
#include <stddef.h>
#include <stdint.h>
typedef struct hso7_files hso7_files;
typedef struct sqlite3 sqlite3;
/* Actual objects, not an immutable-content proof. Roles: parent/main/WAL/SHM.
 * sqlite_present means the actual SQLite handles, using its own exact types. */
typedef struct {
    uint64_t device[4], inode[4];
    unsigned present, sqlite_present, created, poisoned;
} hso7_file_observation;
/* Detached per-call identity evidence. -1 means a check was not entered, not
 * a successful check. SQLite ACK/error fields remain in their original frame. */
typedef struct {
    int bound, scope_started, before_status, after_status;
    int persist_rc, persist_value;
    hso7_file_observation before, after;
} hso7_file_result;
/* GNU/Linux only. Caller already owns the production fence and has quiesced
 * every other SQLite-library connection to this database in this process.
 * Borrowed stable descriptors: private 0700 parent and single-link 0600 RW
 * files; -1 is an independently absent WAL/SHM. Success retains fresh copies.
 * Caller must keep the borrowed open-file-description flags stable throughout
 * the binding lifetime (including every alias). Initial and observed O_APPEND
 * is rejected: Linux pwrite appends despite its requested offset in that mode.
 * A safe production factory creates its own unaliased OFDs before transfer.
 * Existing WAL-format main only; no authority, cut or schema is established. */
int hso7_files_bind(const unsigned char *, size_t, int, int, int, int, hso7_files **);
int hso7_files_open_owned(const unsigned char *, size_t, hso7_files **);
int hso7_files_destroy(hso7_files *);
/* Internal protocol. attach transfers one binding into one on-thread session.
 * release_attached requires its actual physical close and result ACK. */
int hso7_files_attach(hso7_files *, const char *);
int hso7_files_release_attached(hso7_files *);
int hso7_files_enter(hso7_files *, int cleanup);
void hso7_files_leave(hso7_files *);
int hso7_files_check(hso7_files *, sqlite3 *, hso7_file_observation *);
#endif
