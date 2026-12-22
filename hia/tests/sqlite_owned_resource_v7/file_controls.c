#define _GNU_SOURCE
#include "sqlite_owned_v7_files.h"
#include "sqlite3.h"
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAILED %s:%d: %s\n", __FILE__, __LINE__, #x); abort(); } } while (0)
static const char *path, *root, *executable;
static int race_on_wal;
static const char marker[] = "foreign replacement must survive";
static int fail_next_close;
static unsigned observed_closes;
int __real_close(int);
int __wrap_close(int descriptor) {
    ++observed_closes;
    int rc = __real_close(descriptor);
    if (fail_next_close) {
        fail_next_close = 0;
        CHECK(rc == 0);
        errno = EIO;
        return -1;
    }
    return rc;
}
static _Thread_local int capture_registry, observe_created_sidecar;
static _Thread_local int publication_fd = -1;
static _Atomic(pthread_mutex_t *) observed_registry;
static pthread_mutex_t publication_mutex = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t publication_condition = PTHREAD_COND_INITIALIZER;
static int publication_blocked, publication_release;
int __real_pthread_mutex_lock(pthread_mutex_t *);
int __wrap_pthread_mutex_lock(pthread_mutex_t *mutex) {
    if (capture_registry) {
        capture_registry = 0;
        atomic_store_explicit(&observed_registry, mutex, memory_order_release);
    }
    return __real_pthread_mutex_lock(mutex);
}
int __real_fstat64(int, struct stat64 *);
int __wrap_fstat64(int descriptor, struct stat64 *info) {
    if (descriptor == publication_fd) {
        publication_fd = -1;
        CHECK(pthread_mutex_lock(&publication_mutex) == 0);
        publication_blocked = 1;
        CHECK(pthread_cond_broadcast(&publication_condition) == 0);
        while (!publication_release)
            CHECK(pthread_cond_wait(&publication_condition, &publication_mutex) == 0);
        CHECK(pthread_mutex_unlock(&publication_mutex) == 0);
    }
    return __real_fstat64(descriptor, info);
}
int __real_openat(int, const char *, int, ...);
int __real_openat64(int, const char *, int, ...);
static int controlled_openat(int directory, const char *name, int flags, mode_t mode, int wide) {
    int (*original)(int, const char *, int, ...) = wide ? __real_openat64 : __real_openat;
    if (race_on_wal && !strcmp(name, "state.sqlite-wal") && (flags & O_EXCL)) {
        race_on_wal = 0;
        int other = original(directory, name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
        CHECK(other >= 0 && write(other, marker, sizeof(marker)) == (ssize_t)sizeof(marker));
        CHECK(fsync(other) == 0 && close(other) == 0);
    }
    int descriptor = original(directory, name, flags, mode);
    if (observe_created_sidecar && descriptor >= 0 &&
        !strcmp(name, "state.sqlite-wal") && (flags & O_EXCL))
        publication_fd = descriptor;
    return descriptor;
}
int __wrap_openat(int directory, const char *name, int flags, ...) {
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list args; va_start(args, flags); mode = (mode_t)va_arg(args, int); va_end(args); }
    return controlled_openat(directory, name, flags, mode, 0);
}
int __wrap_openat64(int directory, const char *name, int flags, ...) {
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list args; va_start(args, flags); mode = (mode_t)va_arg(args, int); va_end(args); }
    return controlled_openat(directory, name, flags, mode, 1);
}
static void sql(sqlite3 *db, const char *text) {
    int rc = sqlite3_exec(db, text, NULL, NULL, NULL);
    if (rc != SQLITE_OK) fprintf(stderr, "SQL rc=%d message=%s sql=%s\n", rc, sqlite3_errmsg(db), text);
    CHECK(rc == SQLITE_OK);
}
static char *suffix(const char *value) {
    size_t size = strlen(path) + strlen(value) + 1;
    char *text = malloc(size); CHECK(text != NULL);
    CHECK(snprintf(text, size, "%s%s", path, value) == (int)size-1);
    return text;
}
static void fixture(void) {
    sqlite3 *db = NULL;
    CHECK(sqlite3_open(path, &db) == SQLITE_OK);
    sql(db, "PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; CREATE TABLE t(value INTEGER NOT NULL);");
    CHECK(sqlite3_close(db) == SQLITE_OK && chmod(path, 0600) == 0);
}
static hso7_files *bind(int *parent, int *database) {
    *parent = open(root, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    *database = open(path, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    CHECK(*parent >= 0 && *database >= 0);
    hso7_files *files = NULL;
    CHECK(hso7_files_bind((const unsigned char *)path, strlen(path), *parent, *database, -1, -1, &files) == SQLITE_OK);
    CHECK(files != NULL);
    return files;
}
static sqlite3 *open_bound(hso7_files *files) {
    CHECK(hso7_files_enter(files, 0) == SQLITE_OK);
    sqlite3 *db = NULL;
    CHECK(sqlite3_open_v2(path, &db, SQLITE_OPEN_READWRITE | SQLITE_OPEN_NOMUTEX | SQLITE_OPEN_PRIVATECACHE, "unix") == SQLITE_OK);
    int persist = 1;
    CHECK(sqlite3_file_control(db, "main", SQLITE_FCNTL_PERSIST_WAL, &persist) == SQLITE_OK && persist == 1);
    hso7_file_observation view;
    CHECK(hso7_files_check(files, db, &view) == SQLITE_OK && view.sqlite_present == 2);
    return db;
}
static void unchanged_marker(const char *name) {
    int fd = open(name, O_RDONLY | O_NOFOLLOW); CHECK(fd >= 0);
    char buffer[sizeof(marker)+1]; CHECK(read(fd, buffer, sizeof(buffer)) == (ssize_t)sizeof(marker));
    CHECK(!memcmp(buffer, marker, sizeof(marker)) && close(fd) == 0);
}
static void replace_sidecar(const char *sidecar) {
    char *name = suffix(sidecar), *saved = malloc(strlen(name)+7); CHECK(saved != NULL);
    sprintf(saved, "%s.saved", name); CHECK(rename(name, saved) == 0);
    int fd = open(name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    CHECK(fd >= 0 && write(fd, marker, sizeof(marker)) == (ssize_t)sizeof(marker));
    CHECK(fsync(fd) == 0 && close(fd) == 0);
    free(saved); free(name);
}
static void success(void) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    CHECK(close(parent) == 0 && close(database) == 0);
    sqlite3 *db = open_bound(files);
    sql(db, "PRAGMA synchronous=FULL; BEGIN IMMEDIATE; INSERT INTO t VALUES(42);");
    hso7_file_observation view;
    CHECK(hso7_files_check(files, db, &view) == SQLITE_OK);
    CHECK(view.present == 15 && view.sqlite_present == 14 && view.created == 12 && !view.poisoned);
    for (unsigned i = 1; i < 4; ++i) {
        char *name = suffix(i == 1 ? "" : i == 2 ? "-wal" : "-shm");
        struct stat actual; CHECK(lstat(name, &actual) == 0);
        CHECK(view.device[i] == (uint64_t)actual.st_dev && view.inode[i] == (uint64_t)actual.st_ino);
        free(name);
    }
    sql(db, "COMMIT;");
    CHECK(hso7_files_check(files, db, &view) == SQLITE_OK);
    CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files); CHECK(hso7_files_destroy(files) == SQLITE_OK);
    CHECK(sqlite3_open(path, &db) == SQLITE_OK);
    sqlite3_stmt *read = NULL;
    CHECK(sqlite3_prepare_v2(db, "SELECT value FROM t", -1, &read, NULL) == SQLITE_OK);
    CHECK(sqlite3_step(read) == SQLITE_ROW && sqlite3_column_int(read, 0) == 42);
    CHECK(sqlite3_step(read) == SQLITE_DONE && sqlite3_finalize(read) == SQLITE_OK);
    CHECK(sqlite3_close(db) == SQLITE_OK);
}
static void changed_sidecar(const char *sidecar) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    CHECK(close(parent) == 0 && close(database) == 0);
    sqlite3 *db = open_bound(files);
    sql(db, "BEGIN IMMEDIATE; INSERT INTO t VALUES(7);");
    replace_sidecar(sidecar);
    hso7_file_observation view;
    CHECK(hso7_files_check(files, db, &view) == SQLITE_IOERR_FSTAT && view.poisoned);
    hso7_files_leave(files);
    CHECK(hso7_files_enter(files, 0) == SQLITE_IOERR_FSTAT);
    CHECK(hso7_files_enter(files, 1) == SQLITE_OK);
    sql(db, "ROLLBACK;");
    CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files);
    CHECK(hso7_files_destroy(files) == SQLITE_OK);
    char *name = suffix(sidecar); unchanged_marker(name); free(name);
}
static void changed_main(void) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    CHECK(close(parent) == 0 && close(database) == 0);
    replace_sidecar("");
    CHECK(hso7_files_enter(files, 0) == SQLITE_IOERR_FSTAT);
    CHECK(hso7_files_destroy(files) == SQLITE_OK);
    unchanged_marker(path);
}
static void absent_wal_race(void) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    CHECK(close(parent) == 0 && close(database) == 0);
    sqlite3 *db = open_bound(files);
    race_on_wal = 1;
    int rc = sqlite3_exec(db, "BEGIN IMMEDIATE; INSERT INTO t VALUES(9);", NULL, NULL, NULL);
    CHECK(rc != SQLITE_OK && !race_on_wal);
    hso7_file_observation view;
    CHECK(hso7_files_check(files, db, &view) == SQLITE_IOERR_FSTAT && view.poisoned);
    CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files); CHECK(hso7_files_destroy(files) == SQLITE_OK);
    char *name = suffix("-wal"); unchanged_marker(name); free(name);
}
static void duplicate_does_not_drop_locks(void) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    sqlite3 *db = open_bound(files);
    sql(db, "BEGIN IMMEDIATE;");
    hso7_files *duplicate = NULL;
    CHECK(hso7_files_bind((const unsigned char *)path, strlen(path), parent, database, -1, -1, &duplicate) != SQLITE_OK && duplicate == NULL);
    pid_t child = fork(); CHECK(child >= 0);
    if (child == 0) { execl(executable, executable, "lock_probe", root, path, (char *)NULL); _exit(127); }
    int status; CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    sql(db, "ROLLBACK;"); CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files); CHECK(hso7_files_destroy(files) == SQLITE_OK);
    CHECK(close(parent) == 0 && close(database) == 0);
}
static void append_rejected(int late) {
    fixture();
    int parent = open(root, O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    int database = open(path, O_RDWR | O_NOFOLLOW | O_CLOEXEC | (late ? 0 : O_APPEND));
    CHECK(parent >= 0 && database >= 0);
    struct stat info; CHECK(fstat(database, &info) == 0 && info.st_size > 0);
    size_t bytes = (size_t)info.st_size;
    unsigned char *before = malloc(bytes), *after = malloc(bytes);
    CHECK(before != NULL && after != NULL);
    CHECK(pread(database, before, bytes, 0) == (ssize_t)bytes);
    hso7_files *files = NULL;
    int rc = hso7_files_bind((const unsigned char *)path, strlen(path), parent, database, -1, -1, &files);
    if (late) {
        CHECK(rc == SQLITE_OK && files != NULL);
        int flags = fcntl(database, F_GETFL); CHECK(flags >= 0);
        CHECK(fcntl(database, F_SETFL, flags | O_APPEND) == 0);
        CHECK(hso7_files_enter(files, 0) == SQLITE_IOERR_FSTAT);
        CHECK(hso7_files_destroy(files) == SQLITE_OK);
    } else CHECK(rc == SQLITE_CANTOPEN && files == NULL);
    CHECK(pread(database, after, bytes, 0) == (ssize_t)bytes);
    CHECK(!memcmp(before, after, bytes));
    CHECK(fstat(database, &info) == 0 && (size_t)info.st_size == bytes);
    CHECK(close(database) == 0 && close(parent) == 0);
    free(before); free(after);
}
static void wrong_sidecar_does_not_drop_locks(void) {
    fixture();
    const char *original = path;
    char *other = suffix(".other");
    path = other; fixture(); path = original;
    int other_database = open(other, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    CHECK(other_database >= 0);
    int parent, database;
    hso7_files *files = bind(&parent, &database);
    sqlite3 *db = open_bound(files);
    sql(db, "BEGIN IMMEDIATE;");
    hso7_files *invalid = NULL;
    CHECK(hso7_files_bind((const unsigned char *)other, strlen(other), parent,
                         other_database, database, -1, &invalid) == SQLITE_CANTOPEN);
    CHECK(invalid == NULL);
    pid_t child = fork(); CHECK(child >= 0);
    if (child == 0) { execl(executable, executable, "lock_probe", root, path, (char *)NULL); _exit(127); }
    int status; CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
    sql(db, "ROLLBACK;"); CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files); CHECK(hso7_files_destroy(files) == SQLITE_OK);
    CHECK(close(other_database) == 0 && close(parent) == 0 && close(database) == 0);
    free(other);
}
static void *create_sidecar_on_owner_thread(void *unused) {
    (void)unused;
    int parent, database;
    capture_registry = 1;
    hso7_files *files = bind(&parent, &database);
    CHECK(!capture_registry);
    CHECK(close(parent) == 0 && close(database) == 0);
    observe_created_sidecar = 1;
    sqlite3 *db = open_bound(files);
    sql(db, "BEGIN IMMEDIATE;");
    observe_created_sidecar = 0;
    sql(db, "ROLLBACK;");
    CHECK(sqlite3_close(db) == SQLITE_OK);
    hso7_files_leave(files);
    CHECK(hso7_files_destroy(files) == SQLITE_OK);
    return NULL;
}
static void sidecar_registry_publication(void) {
    fixture();
    pthread_t owner;
    CHECK(pthread_create(&owner, NULL, create_sidecar_on_owner_thread, NULL) == 0);
    CHECK(pthread_mutex_lock(&publication_mutex) == 0);
    struct timespec deadline; CHECK(clock_gettime(CLOCK_REALTIME, &deadline) == 0);
    deadline.tv_sec += 5;
    while (!publication_blocked)
        CHECK(pthread_cond_timedwait(&publication_condition, &publication_mutex, &deadline) == 0);
    pthread_mutex_t *registry = atomic_load_explicit(&observed_registry, memory_order_acquire);
    CHECK(registry != NULL);
    /* The actual sidecar open has returned, but its fstat has not. At this
     * exact point a second DB binder must not read partially published state. */
    int registry_try = pthread_mutex_trylock(registry);
    if (registry_try == 0) CHECK(pthread_mutex_unlock(registry) == 0);
    CHECK(registry_try == EBUSY);
    publication_release = 1;
    CHECK(pthread_cond_broadcast(&publication_condition) == 0);
    CHECK(pthread_mutex_unlock(&publication_mutex) == 0);
    CHECK(pthread_join(owner, NULL) == 0);
}
static void failed_close_keeps_reservation(void) {
    fixture(); int parent, database;
    hso7_files *files = bind(&parent, &database);
    unsigned before = observed_closes;
    fail_next_close = 1;
    CHECK(hso7_files_destroy(files) == SQLITE_IOERR_CLOSE);
    CHECK(!fail_next_close && observed_closes == before + 2);
    before = observed_closes;
    CHECK(hso7_files_destroy(files) == SQLITE_IOERR_CLOSE);
    CHECK(observed_closes == before);
    hso7_files *duplicate = NULL;
    CHECK(hso7_files_bind((const unsigned char *)path, strlen(path), parent, database,
                         -1, -1, &duplicate) == SQLITE_CANTOPEN && duplicate == NULL);
    CHECK(observed_closes == before);
    CHECK(close(parent) == 0 && close(database) == 0);
}
int main(int argc, char **argv) {
    CHECK(argc == 4); executable = argv[0]; root = argv[2]; path = argv[3];
    if (!strcmp(argv[1], "lock_probe")) {
        int fd = open(path, O_RDWR | O_NOFOLLOW | O_CLOEXEC); CHECK(fd >= 0);
        struct flock lock = {.l_type=F_WRLCK, .l_whence=SEEK_SET, .l_start=0x40000002, .l_len=510};
        CHECK(fcntl(fd, F_SETLK, &lock) == -1 && (errno == EACCES || errno == EAGAIN));
        CHECK(close(fd) == 0); return 0;
    }
    CHECK(access(path, F_OK) == -1 && errno == ENOENT);
    if (!strcmp(argv[1], "success")) success();
    else if (!strcmp(argv[1], "wal_replacement")) changed_sidecar("-wal");
    else if (!strcmp(argv[1], "shm_replacement")) changed_sidecar("-shm");
    else if (!strcmp(argv[1], "main_replacement")) changed_main();
    else if (!strcmp(argv[1], "absent_wal_race")) absent_wal_race();
    else if (!strcmp(argv[1], "duplicate_keeps_locks")) duplicate_does_not_drop_locks();
    else if (!strcmp(argv[1], "append_admission")) append_rejected(0);
    else if (!strcmp(argv[1], "append_after_binding")) append_rejected(1);
    else if (!strcmp(argv[1], "wrong_sidecar_keeps_locks")) wrong_sidecar_does_not_drop_locks();
    else if (!strcmp(argv[1], "sidecar_registry_publication")) sidecar_registry_publication();
    else if (!strcmp(argv[1], "failed_close_keeps_reservation")) failed_close_keeps_reservation();
    else CHECK(0);
    printf("{\"case\":\"%s\",\"passed\":true,\"production_owner\":false}\n", argv[1]);
    return 0;
}
