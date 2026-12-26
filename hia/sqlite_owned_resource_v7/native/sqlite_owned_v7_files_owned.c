/* Included after exact SQLite and sqlite_owned_v7_files.c in the same unit.
 * The host must still drain every other SQLite library before handoff. */
static int hso7_owned_conflicts(const hso7_files *offered, unsigned known) {
    for (hso7_files *item = hso7_file_registry; item != NULL; item = item->next) {
        if (item->release_failed || item->construction_failed) return 1;
        for (unsigned i = 1; i < 4; ++i) {
            for (unsigned j = 1; j < 4; ++j) {
                /* Reserve names even while a sidecar does not yet exist. */
                if (!strcmp(offered->name[i], item->name[j])) return 1;
                if (item->descriptor[j] < 0) continue;
                if (!(item->identity_known & (1u << j))) return 1;
                if ((known & (1u << i)) &&
                    item->identity[j].st_dev == offered->identity[i].st_dev &&
                    item->identity[j].st_ino == offered->identity[i].st_ino) return 1;
            }
        }
    }
    return 0;
}

int hso7_files_open_owned(const unsigned char *path, size_t bytes, hso7_files **output) {
    if (output == NULL) return SQLITE_MISUSE;
    *output = NULL;
    hso7_files *f = NULL;
    int status = hso7_files_allocate(path, bytes, &f);
    if (status != SQLITE_OK) return status;
    if (pthread_mutex_lock(&hso7_file_registry_mutex) != 0) goto pure_failure;
    /* lstat cannot release an existing owner's POSIX file locks. */
    unsigned known = 0;
    for (unsigned i = 0; i < 4; ++i) {
        if (lstat(f->name[i], &f->identity[i]) == -1) {
            if (i >= 2 && errno == ENOENT) continue;
            goto before_open_failure;
        }
        if (!hso7_file_private(&f->identity[i], i)) goto before_open_failure;
        known |= 1u << i;
    }
    if (hso7_file_hook_status != SQLITE_OK || hso7_owned_conflicts(f, known))
        goto before_open_failure;
    struct stat expected[4];
    memcpy(expected, f->identity, sizeof(expected));
    f->descriptor[0] = open(f->name[0], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (f->descriptor[0] < 0) goto before_open_failure;
    for (unsigned i = 0; i < 4; ++i) {
        if (!(known & (1u << i))) continue;
        if (i != 0) {
            f->descriptor[i] = openat(f->descriptor[0], hso7_file_child(f, i),
                                       O_RDWR | O_NOFOLLOW | O_CLOEXEC);
            if (f->descriptor[i] < 0) goto after_open_failure;
        }
        /* Keep the fd before inspection. A namespace race could return an
         * unrelated owner's inode; closing it would discard that owner's locks. */
        if (fstat(f->descriptor[i], &f->identity[i]) != 0) goto after_open_failure;
        f->identity_known |= 1u << i;
        if (!hso7_file_access(f->descriptor[i], i) ||
            !hso7_file_private(&f->identity[i], i) ||
            !hso7_file_same(&f->identity[i], &expected[i])) goto after_open_failure;
    }
    if (hso7_file_namespace(f) != SQLITE_OK) goto after_open_failure;
    unsigned char header[100];
    if (pread(f->descriptor[1], header, sizeof(header), 0) != (ssize_t)sizeof(header) ||
        memcmp(header, "SQLite format 3\0", 16) || header[18] != 2 || header[19] != 2)
        goto after_open_failure;
    char *journal = malloc(bytes + 9);
    if (journal == NULL) goto after_open_failure;
    memcpy(journal, path, bytes); memcpy(journal + bytes, "-journal", 9);
    struct stat journal_stat;
    int absent = lstat(journal, &journal_stat) == -1 && errno == ENOENT;
    free(journal);
    if (!absent) goto after_open_failure;
    f->next = hso7_file_registry; hso7_file_registry = f;
    *output = f;
    pthread_mutex_unlock(&hso7_file_registry_mutex);
    return SQLITE_OK;

after_open_failure:
    /* Explicit retained failure, not success or an implicit leak. Destruction
     * waits for all other registered bindings to finish their physical close;
     * the host fences and owns this incident and its lifetime guards meanwhile. */
    f->poisoned = 1;
    f->construction_failed = 1;
    f->next = hso7_file_registry; hso7_file_registry = f;
    *output = f;
    pthread_mutex_unlock(&hso7_file_registry_mutex);
    return SQLITE_IOERR_FSTAT;

before_open_failure:
    pthread_mutex_unlock(&hso7_file_registry_mutex);
pure_failure:
    for (unsigned i = 0; i < 4; ++i) free(f->name[i]);
    free(f);
    return SQLITE_CANTOPEN;
}
