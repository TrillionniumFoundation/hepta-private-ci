#define main original_file_controls_main
#define __wrap_openat previous_wrap_openat
#define __wrap_openat64 previous_wrap_openat64
#include "file_controls.c"
#undef __wrap_openat
#undef __wrap_openat64
#undef main

static int borrow_foreign_inode;
static const char *foreign_main, *saved_main;

static int owned_openat(int directory, const char *name, int flags, mode_t mode, int wide) {
    if (borrow_foreign_inode && !strcmp(name, "state.sqlite") && !(flags & O_CREAT)) {
        borrow_foreign_inode = 0;
        /* Actual namespace race: temporarily link the other owner's main at
         * the requested name, open it, then remove only the fixture's link. */
        CHECK(rename(path, saved_main) == 0 && link(foreign_main, path) == 0);
        int fd = wide ? __real_openat64(directory, name, flags, mode)
                      : __real_openat(directory, name, flags, mode);
        CHECK(fd >= 0 && unlink(path) == 0);
        return fd;
    }
    return wide ? previous_wrap_openat64(directory, name, flags, mode)
                : previous_wrap_openat(directory, name, flags, mode);
}
int __wrap_openat(int directory, const char *name, int flags, ...) {
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list args; va_start(args, flags); mode = (mode_t)va_arg(args, int); va_end(args); }
    return owned_openat(directory, name, flags, mode, 0);
}
int __wrap_openat64(int directory, const char *name, int flags, ...) {
    mode_t mode = 0;
    if (flags & O_CREAT) { va_list args; va_start(args, flags); mode = (mode_t)va_arg(args, int); va_end(args); }
    return owned_openat(directory, name, flags, mode, 1);
}
static hso7_files *open_owned(const char *name) {
    hso7_files *files = NULL;
    CHECK(hso7_files_open_owned((const unsigned char *)name, strlen(name), &files) == SQLITE_OK);
    CHECK(files != NULL);
    return files;
}
static void probe_owner_lock(const char *name) {
    pid_t child = fork(); CHECK(child >= 0);
    if (child == 0) { execl(executable, executable, "lock_probe", root, name, (char *)NULL); _exit(127); }
    int status;
    CHECK(waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0);
}
static void owned_duplicate_keeps_locks(void) {
    fixture(); hso7_files *files = open_owned(path);
    sqlite3 *db = open_bound(files); sql(db, "BEGIN IMMEDIATE;"); hso7_files_leave(files);
    unsigned before = observed_closes;
    hso7_files *duplicate = NULL;
    CHECK(hso7_files_open_owned((const unsigned char *)path, strlen(path), &duplicate) == SQLITE_CANTOPEN && duplicate == NULL);
    CHECK(observed_closes == before);
    probe_owner_lock(path);
    CHECK(hso7_files_enter(files, 1) == SQLITE_OK);
    sql(db, "ROLLBACK;"); CHECK(sqlite3_close(db) == SQLITE_OK); hso7_files_leave(files);
    CHECK(hso7_files_destroy(files) == SQLITE_OK);
}

static void owned_race_retains_until_other_owner_retires(void) {
    fixture(); const char *requested = path;
    char *other = malloc(strlen(root) + 32), *saved = suffix(".saved"); CHECK(other != NULL);
    sprintf(other, "%s/other.sqlite", root); path = other; fixture();
    hso7_files *other_files = open_owned(path);
    sqlite3 *db = open_bound(other_files); sql(db, "BEGIN IMMEDIATE;"); hso7_files_leave(other_files);
    path = requested; foreign_main = other; saved_main = saved; borrow_foreign_inode = 1;
    unsigned before = observed_closes;
    hso7_files *incident = NULL;
    CHECK(hso7_files_open_owned((const unsigned char *)path, strlen(path), &incident) == SQLITE_IOERR_FSTAT && incident != NULL);
    CHECK(!borrow_foreign_inode);
    probe_owner_lock(other);
    CHECK(observed_closes == before);
    CHECK(hso7_files_destroy(incident) == SQLITE_BUSY && observed_closes == before);
    CHECK(hso7_files_enter(other_files, 1) == SQLITE_OK);
    sql(db, "ROLLBACK;"); CHECK(sqlite3_close(db) == SQLITE_OK); hso7_files_leave(other_files);
    CHECK(hso7_files_destroy(other_files) == SQLITE_OK);
    before = observed_closes;
    CHECK(hso7_files_destroy(incident) == SQLITE_OK && observed_closes == before + 2);
    CHECK(rename(saved, path) == 0);
    hso7_files *later = open_owned(path);
    CHECK(hso7_files_destroy(later) == SQLITE_OK);
    free(other); free(saved);
}

static void owned_invalid_header_has_explicit_cleanup(void) {
    int fd = open(path, O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC, 0600); CHECK(fd >= 0);
    CHECK(write(fd, marker, sizeof(marker)) == (ssize_t)sizeof(marker) && close(fd) == 0);
    hso7_files *incident = NULL;
    CHECK(hso7_files_open_owned((const unsigned char *)path, strlen(path), &incident) == SQLITE_IOERR_FSTAT && incident != NULL);
    CHECK(hso7_files_attach(incident, path) == SQLITE_MISUSE);
    CHECK(hso7_files_destroy(incident) == SQLITE_OK);
    unchanged_marker(path);
}

int main(int argc, char **argv) {
    CHECK(argc == 4); executable = argv[0]; root = argv[2]; path = argv[3];
    if (!strcmp(argv[1], "owned_duplicate_keeps_locks")) owned_duplicate_keeps_locks();
    else if (!strcmp(argv[1], "owned_race_retirement")) owned_race_retains_until_other_owner_retires();
    else if (!strcmp(argv[1], "owned_invalid_header_cleanup")) owned_invalid_header_has_explicit_cleanup();
    else return original_file_controls_main(argc, argv);
    printf("{\"case\":\"%s\",\"passed\":true,\"production_owner\":false}\n", argv[1]);
    return 0;
}
