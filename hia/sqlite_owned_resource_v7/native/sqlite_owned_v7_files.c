/* Include AFTER exact retained sqlite3.c. Never copy its private unix layouts.
 * Original Unix VFS locking, mmap, sync and close stay in use. Only its private
 * library's open/unlink dispatch is scoped to retained objects during a call. */
#if !defined(__linux__) || !SQLITE_OS_UNIX || defined(SQLITE_OMIT_WAL)
#error "retained-file provider requires GNU/Linux Unix WAL"
#endif
#include "sqlite_owned_v7_files.h"
#include <pthread.h>
struct hso7_files {
    pthread_t thread;
    char *name[4];
    int descriptor[4];
    struct stat identity[4];
    unsigned created, poisoned, attached, release_failed, identity_known, construction_failed;
    struct hso7_files *next;
};
static _Thread_local hso7_files *hso7_file_scope;
static pthread_mutex_t hso7_file_registry_mutex = PTHREAD_MUTEX_INITIALIZER;
static hso7_files *hso7_file_registry;
static int (*hso7_original_open)(const char *, int, int);
static int (*hso7_original_unlink)(const char *);
static int hso7_file_hook_status = SQLITE_ERROR;
static int hso7_file_same(const struct stat *a, const struct stat *b) {
    return a->st_dev == b->st_dev && a->st_ino == b->st_ino &&
           a->st_mode == b->st_mode && a->st_uid == b->st_uid &&
           a->st_nlink == b->st_nlink;
}
static int hso7_file_private(const struct stat *s, unsigned role) {
    if (s->st_uid != geteuid()) return 0;
    if (role == 0) return S_ISDIR(s->st_mode) && (s->st_mode & 07777) == 0700;
    return S_ISREG(s->st_mode) && (s->st_mode & 07777) == 0600 && s->st_nlink == 1;
}
static const char *hso7_file_child(const hso7_files *f, unsigned role) {
    return f->name[role] + strlen(f->name[0]) + 1;
}
static int hso7_file_access(int descriptor, unsigned role) {
    int flags = fcntl(descriptor, F_GETFL);
    return flags >= 0 && !(flags & O_APPEND) &&
           (role == 0 || (flags & O_ACCMODE) == O_RDWR);
}
static int hso7_file_namespace(hso7_files *f) {
    struct stat current;
    if (lstat(f->name[0], &current) != 0 || !hso7_file_private(&current, 0) ||
        !hso7_file_same(&current, &f->identity[0])) goto failure;
    for (unsigned role = 0; role < 4; ++role) {
        if (f->descriptor[role] >= 0 &&
            (!(f->identity_known & (1u << role)) ||
             !hso7_file_access(f->descriptor[role], role) ||
             fstat(f->descriptor[role], &current) != 0 ||
             !hso7_file_private(&current, role) ||
             !hso7_file_same(&current, &f->identity[role]))) goto failure;
        if (role == 0) continue;
        int result = fstatat(f->descriptor[0], hso7_file_child(f, role),
                            &current, AT_SYMLINK_NOFOLLOW);
        if (f->descriptor[role] < 0) {
            if (result != -1 || errno != ENOENT) goto failure;
        } else if (result != 0 || !hso7_file_private(&current, role) ||
                   !hso7_file_same(&current, &f->identity[role])) goto failure;
    }
    return SQLITE_OK;
failure:
    f->poisoned = 1;
    return SQLITE_IOERR_FSTAT;
}
static int hso7_file_open(const char *name, int flags, int mode) {
    hso7_files *f = hso7_file_scope;
    if (f == NULL) return hso7_original_open(name, flags, mode);
    /* Preserve the original host-entropy dependency, never opened for write. */
    if (name != NULL && !strcmp(name, "/dev/urandom") &&
        (flags & O_ACCMODE) == O_RDONLY && !(flags & (O_CREAT | O_TRUNC)))
        return hso7_original_open(name, flags, mode);
    if (name == NULL || hso7_file_namespace(f) != SQLITE_OK) {
        errno = ESTALE; return -1;
    }
    unsigned role;
    for (role = 0; role < 4 && strcmp(name, f->name[role]); ++role) {}
    if (role == 4 || f->poisoned || (flags & O_TRUNC) ||
        (role == 0 && (flags & O_ACCMODE) != O_RDONLY)) {
        f->poisoned = 1; errno = EPERM; return -1;
    }
    if (f->descriptor[role] < 0) {
        if (role < 2 || !(flags & O_CREAT) || (flags & O_ACCMODE) != O_RDWR) {
            f->poisoned = 1; errno = ENOENT; return -1;
        }
        /* The registry reads all published roles while excluding overlapping
         * bindings. Publish descriptor and identity under that same mutex;
         * a concurrent binder must never observe a partially populated role. */
        if (pthread_mutex_lock(&hso7_file_registry_mutex) != 0) {
            f->poisoned = 1; errno = EBUSY; return -1;
        }
        int fd = openat(f->descriptor[0], hso7_file_child(f, role),
                        O_RDWR | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
        if (fd < 0) {
            int saved = errno;
            pthread_mutex_unlock(&hso7_file_registry_mutex);
            f->poisoned = 1; errno = saved; return -1;
        }
        /* Retain before stat/sync can fail. Never unlink by path on error. */
        f->descriptor[role] = fd;
        f->created |= 1u << role;
        int inspected = fstat(fd, &f->identity[role]);
        if (inspected == 0) f->identity_known |= 1u << role;
        if (inspected != 0 ||
            !hso7_file_private(&f->identity[role], role) ||
            fsync(f->descriptor[0]) != 0 || hso7_file_namespace(f) != SQLITE_OK) {
            f->poisoned = 1;
            pthread_mutex_unlock(&hso7_file_registry_mutex);
            errno = EIO; return -1;
        }
        pthread_mutex_unlock(&hso7_file_registry_mutex);
    }
    /* >=3 avoids robust_open's low-FD close/reopen path. This duplicates the
     * exact retained open-file description rather than reopening a filename. */
    return fcntl(f->descriptor[role], F_DUPFD_CLOEXEC, 3);
}
static int hso7_file_unlink(const char *name) {
    if (hso7_file_scope == NULL) return hso7_original_unlink(name);
    /* PERSIST_WAL must retain sidecars. No path cleanup fallback is allowed. */
    hso7_file_scope->poisoned = 1;
    errno = EPERM;
    return -1;
}
static void hso7_file_install(void) {
    sqlite3_vfs *vfs = sqlite3_vfs_find("unix");
    if (vfs == NULL || vfs->xOpen != unixOpen ||
        (size_t)vfs->szOsFile != sizeof(unixFile)) return;
    hso7_original_open = osOpen;
    hso7_original_unlink = osUnlink;
    if (unixSetSystemCall(vfs, "open", (sqlite3_syscall_ptr)hso7_file_open) != SQLITE_OK)
        return;
    if (unixSetSystemCall(vfs, "unlink", (sqlite3_syscall_ptr)hso7_file_unlink) != SQLITE_OK)
        return;
    hso7_file_hook_status = SQLITE_OK;
}
/* The delivered provider is a private shared ELF. Install before dlopen returns
 * any callable export, not while another owner may be reading aSyscall. SQLite
 * and its syscall table are hidden/local in this ELF; no host library is edited. */
__attribute__((constructor)) static void hso7_files_library_initialize(void) {
    if (sqlite3_initialize() == SQLITE_OK) hso7_file_install();
}
static int hso7_file_thread(const hso7_files *f) {
    return f != NULL && pthread_equal(f->thread, pthread_self());
}
static int hso7_files_allocate(const unsigned char *path, size_t bytes, hso7_files **output) {
    *output = NULL;
    if (path == NULL || bytes < 2 || bytes > 4096 || path[0] != '/' ||
        memchr(path, 0, bytes) != NULL) return SQLITE_MISUSE;
    hso7_files *f = calloc(1, sizeof(*f));
    if (f == NULL) return SQLITE_NOMEM;
    f->thread = pthread_self();
    for (unsigned i = 0; i < 4; ++i) f->descriptor[i] = -1;
    f->name[1] = malloc(bytes + 1);
    if (f->name[1] == NULL) goto failure;
    memcpy(f->name[1], path, bytes); f->name[1][bytes] = 0;
    char *slash = strrchr(f->name[1], '/');
    if (slash == f->name[1] || slash[1] == 0 || !strcmp(slash+1, ".") ||
        !strcmp(slash+1, "..")) goto failure;
    size_t parent_bytes = (size_t)(slash-f->name[1]);
    f->name[0] = malloc(parent_bytes+1);
    if (f->name[0] == NULL) goto failure;
    memcpy(f->name[0], path, parent_bytes); f->name[0][parent_bytes] = 0;
    char *canonical = realpath(f->name[0], NULL);
    int canonical_equal = canonical != NULL && !strcmp(canonical, f->name[0]);
    free(canonical);
    if (!canonical_equal) goto failure;
    for (unsigned i = 2; i < 4; ++i) {
        f->name[i] = malloc(bytes+5);
        if (f->name[i] == NULL) goto failure;
        memcpy(f->name[i], path, bytes);
        memcpy(f->name[i]+bytes, i == 2 ? "-wal" : "-shm", 5);
    }
    *output = f;
    return SQLITE_OK;
failure:
    for (unsigned i = 0; i < 4; ++i) free(f->name[i]);
    free(f);
    return SQLITE_CANTOPEN;
}
int hso7_files_bind(const unsigned char *path, size_t bytes, int parent,
                    int database, int wal, int shm, hso7_files **output) {
    if (output == NULL) return SQLITE_MISUSE;
    *output = NULL;
    if (path == NULL || bytes < 2 || bytes > 4096 || path[0] != '/' ||
        memchr(path, 0, bytes) != NULL || parent < 0 || database < 0 ||
        wal < -1 || shm < -1) return SQLITE_MISUSE;
    hso7_files *f = NULL;
    int allocation = hso7_files_allocate(path, bytes, &f);
    if (allocation != SQLITE_OK) return allocation;
    int locked = 0;
    /* Validate every borrowed descriptor before duplicating any of them. A
     * mistaken sidecar can itself be another owner's database: even closing
     * a temporary duplicate would clear that owner's process POSIX locks. */
    int descriptors[4] = {parent, database, wal, shm};
    hso7_files offered = *f;
    for (unsigned i = 0; i < 4; ++i) {
        offered.descriptor[i] = descriptors[i];
        if (descriptors[i] < 0) continue;
        if (!hso7_file_access(descriptors[i], i) ||
            fstat(descriptors[i], &offered.identity[i]) != 0 ||
            !hso7_file_private(&offered.identity[i], i)) goto failure;
        offered.identity_known |= 1u << i;
    }
    if (hso7_file_namespace(&offered) != SQLITE_OK) goto failure;
    unsigned char header[100];
    if (pread(database, header, sizeof(header), 0) != (ssize_t)sizeof(header) ||
        memcmp(header, "SQLite format 3\0", 16) || header[18] != 2 || header[19] != 2)
        goto failure;
    char *journal = malloc(bytes+9);
    if (journal == NULL) goto failure;
    memcpy(journal, path, bytes); memcpy(journal+bytes, "-journal", 9);
    struct stat journal_stat;
    int absent = lstat(journal, &journal_stat) == -1 && errno == ENOENT;
    free(journal);
    if (!absent || hso7_file_hook_status != SQLITE_OK) goto failure;
    if (pthread_mutex_lock(&hso7_file_registry_mutex) != 0) goto failure;
    locked = 1;
    /* Keep admission and eventual duplicate cleanup under one reservation.
     * Reject overlap with every live main/WAL/SHM, not just its main file. */
    for (hso7_files *item = hso7_file_registry; item != NULL; item = item->next) {
        /* A failed close has no retry or re-admission proof. Keep this private
         * provider quarantined even after its descriptor numbers were retired. */
        if (item->release_failed || item->construction_failed) goto failure;
        for (unsigned i = 1; i < 4; ++i) {
            if (descriptors[i] < 0) continue;
            for (unsigned j = 1; j < 4; ++j) {
                if (item->descriptor[j] >= 0 && !(item->identity_known & (1u << j)))
                    goto failure;
                if (item->descriptor[j] >= 0 &&
                    item->identity[j].st_dev == offered.identity[i].st_dev &&
                    item->identity[j].st_ino == offered.identity[i].st_ino) goto failure;
            }
        }
    }
    memcpy(f->identity, offered.identity, sizeof(f->identity));
    f->identity_known = offered.identity_known;
    for (unsigned i = 0; i < 4; ++i) {
        if (descriptors[i] < 0) continue;
        f->descriptor[i] = fcntl(descriptors[i], F_DUPFD_CLOEXEC, 3);
        if (f->descriptor[i] < 0) goto failure;
    }
    if (hso7_file_namespace(f) != SQLITE_OK) goto failure;
    f->next = hso7_file_registry; hso7_file_registry = f;
    pthread_mutex_unlock(&hso7_file_registry_mutex);
    *output = f;
    return SQLITE_OK;
failure:
    /* No SQLite call has occurred. Before any dup, all borrowed roles passed
     * namespace checks and registry exclusion under the retained mutex. */
    for (unsigned i = 0; i < 4; ++i) {
        if (f->descriptor[i] >= 0) close(f->descriptor[i]);
        free(f->name[i]);
    }
    if (locked) pthread_mutex_unlock(&hso7_file_registry_mutex);
    free(f);
    return SQLITE_CANTOPEN;
}
int hso7_files_attach(hso7_files *f, const char *filename) {
    if (!hso7_file_thread(f) || f->attached || f->poisoned ||
        f->release_failed || f->construction_failed || filename == NULL ||
        strcmp(filename, f->name[1]) || hso7_file_namespace(f) != SQLITE_OK)
        return SQLITE_MISUSE;
    f->attached = 1;
    return SQLITE_OK;
}
int hso7_files_enter(hso7_files *f, int cleanup) {
    if (hso7_file_scope != NULL || !hso7_file_thread(f) ||
        osOpen != hso7_file_open || osUnlink != hso7_file_unlink) return SQLITE_MISUSE;
    int rc = hso7_file_namespace(f);
    if ((!cleanup && f->poisoned) || (rc != SQLITE_OK && !cleanup)) return SQLITE_IOERR_FSTAT;
    hso7_file_scope = f;
    return SQLITE_OK;
}
void hso7_files_leave(hso7_files *f) {
    if (hso7_file_scope == f) hso7_file_scope = NULL;
    else if (f != NULL) f->poisoned = 1;
}
static int hso7_file_actual(hso7_files *f, int fd, unsigned role) {
    struct stat actual;
    return f->descriptor[role] >= 0 && hso7_file_access(fd, role) &&
           fstat(fd, &actual) == 0 &&
           hso7_file_private(&actual, role) && hso7_file_same(&actual, &f->identity[role]);
}
int hso7_files_check(hso7_files *f, sqlite3 *db, hso7_file_observation *output) {
    if (!hso7_file_thread(f) || output == NULL) return SQLITE_MISUSE;
    memset(output, 0, sizeof(*output));
    int rc = hso7_file_namespace(f);
    if (db != NULL) {
        sqlite3_file *main_file = NULL, *journal = NULL;
        sqlite3_vfs *vfs = NULL;
        if (sqlite3_file_control(db, "main", SQLITE_FCNTL_VFS_POINTER, &vfs) != SQLITE_OK ||
            vfs == NULL || vfs->xOpen != unixOpen || (size_t)vfs->szOsFile != sizeof(unixFile) ||
            sqlite3_file_control(db, "main", SQLITE_FCNTL_FILE_POINTER, &main_file) != SQLITE_OK ||
            main_file == NULL || main_file->pMethods != &posixIoMethods) goto failure;
        unixFile *actual = (unixFile *)main_file;
        if (!hso7_file_actual(f, actual->h, 1)) goto failure;
        output->sqlite_present |= 2;
        if (sqlite3_file_control(db, "main", SQLITE_FCNTL_JOURNAL_POINTER, &journal) != SQLITE_OK)
            goto failure;
        if (journal != NULL && journal->pMethods != NULL) {
            if (journal->pMethods != &posixIoMethods && journal->pMethods != &nolockIoMethods)
                goto failure;
            if (!hso7_file_actual(f, ((unixFile *)journal)->h, 2)) goto failure;
            output->sqlite_present |= 4;
        }
        if (actual->pShm != NULL) {
            if (actual->pShm->pShmNode == NULL ||
                !hso7_file_actual(f, actual->pShm->pShmNode->hShm, 3)) goto failure;
            output->sqlite_present |= 8;
        }
    }
    goto finish;
failure:
    f->poisoned = 1; rc = SQLITE_IOERR_FSTAT;
finish:
    for (unsigned i = 0; i < 4; ++i) {
        if (f->descriptor[i] < 0) continue;
        output->present |= 1u << i;
        output->device[i] = (uint64_t)f->identity[i].st_dev;
        output->inode[i] = (uint64_t)f->identity[i].st_ino;
    }
    output->created = f->created; output->poisoned = f->poisoned;
    return f->poisoned ? SQLITE_IOERR_FSTAT : rc;
}
int hso7_files_destroy(hso7_files *f) {
    if (!hso7_file_thread(f) || f->attached || hso7_file_scope == f) return SQLITE_MISUSE;
    if (f->release_failed) return SQLITE_IOERR_CLOSE;
    if (pthread_mutex_lock(&hso7_file_registry_mutex) != 0) return SQLITE_BUSY;
    hso7_files **item = &hso7_file_registry;
    while (*item != NULL && *item != f) item = &(*item)->next;
    if (*item != f) { pthread_mutex_unlock(&hso7_file_registry_mutex); return SQLITE_MISUSE; }
    if (f->construction_failed &&
        (hso7_file_registry != f || f->next != NULL)) {
        /* An opened fd may belong to any other registered owner after a
         * namespace race. Do not close it until their physical owners retire. */
        pthread_mutex_unlock(&hso7_file_registry_mutex);
        return SQLITE_BUSY;
    }
    int status = SQLITE_OK;
    /* Keep the reservation until all closes complete. Otherwise a new SQLite
     * owner could start while our closing duplicate clears its POSIX locks. */
    for (unsigned i = 0; i < 4; ++i) {
        if (f->descriptor[i] < 0) continue;
        if (close(f->descriptor[i]) != 0) status = SQLITE_IOERR_CLOSE;
        /* Linux releases the fd even on non-EBADF close failure. Never retry
         * a number that could already have been reused by another thread. */
        f->descriptor[i] = -1;
    }
    if (status != SQLITE_OK) {
        f->poisoned = 1;
        f->release_failed = 1;
        pthread_mutex_unlock(&hso7_file_registry_mutex);
        return status;
    }
    *item = f->next;
    pthread_mutex_unlock(&hso7_file_registry_mutex);
    for (unsigned i = 0; i < 4; ++i) free(f->name[i]);
    free(f);
    return SQLITE_OK;
}
int hso7_files_release_attached(hso7_files *f) {
    if (!hso7_file_thread(f) || !f->attached || hso7_file_scope == f) return SQLITE_MISUSE;
    f->attached = 0;
    return hso7_files_destroy(f);
}
