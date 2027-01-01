#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static int injected_failure(int fd) {
    int observed = openat(fd, ".hepta-cell-split-fsync-observed",
                          O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC | O_NOFOLLOW,
                          0600);
    if (observed >= 0) {
        const char message[] = "directory fsync returned EIO\n";
        ssize_t recorded = write(observed, message, sizeof(message) - 1);
        (void)recorded;
        close(observed);
    }
    errno = EIO;
    return -1;
}

/* Linux qualification only. No journal content is modified. A marker in the
 * directory selects the visible phase whose directory fsync must return EIO.
 * The marker "any" selects this directory without a journal at this level;
 * this exercises an ancestor that contains newly created directory entries.
 * Every other fsync goes directly to the kernel. */
int fsync(int fd) {
    struct stat metadata;
    if (fstat(fd, &metadata) == 0 && S_ISDIR(metadata.st_mode)) {
        int marker = openat(fd, ".hepta-cell-split-fsync-fault",
                            O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
        if (marker >= 0) {
            char phase[32] = {0};
            ssize_t phase_length = read(marker, phase, sizeof(phase) - 1);
            close(marker);
            if (phase_length > 0) {
                if (strcmp(phase, "any") == 0) {
                    return injected_failure(fd);
                }
                int journal = openat(fd, "cell-split.journal",
                                     O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
                if (journal >= 0) {
                    char bytes[4096] = {0};
                    ssize_t length = read(journal, bytes, sizeof(bytes) - 1);
                    close(journal);
                    char pattern[64];
                    int pattern_length = snprintf(pattern, sizeof(pattern),
                                                  "\"phase\":\"%s\"", phase);
                    if (length > 0 && pattern_length > 0 &&
                        (size_t)pattern_length < sizeof(pattern) &&
                        strstr(bytes, pattern) != NULL) {
                        return injected_failure(fd);
                    }
                }
            }
        }
    }
    return (int)syscall(SYS_fsync, fd);
}
