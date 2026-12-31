/* Source-only hybrid: exact parent C + emitted HIA next64, no host fallback. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

extern uint64_t next64(uint64_t, uint64_t);
static double hia_widen(double, double, unsigned);
#define nextafter(x, y) hia_widen((x), (y), __LINE__)
#define main parent_cash_main
#include "parent/cash_gplus_native.c"
#undef main
#undef nextafter

#define CALL_CAP UINT64_C(40000)
#define TRACE_CAP UINT64_C(10485760)
#define CALL_RESERVATION UINT64_C(256)
static int trace_fd = -1;
static uint64_t call_count = 0;
static uint64_t reserved_bytes = 0;
static uint64_t written_bytes = 0;

static void trace_on_exit(void) {
    if (trace_fd >= 0) {
        int fd = trace_fd;
        trace_fd = -1;
        /* Failure never invents a complete footer. */
        (void)fsync(fd);
        (void)close(fd);
    }
}
static _Noreturn void trace_fail(const char *why) {
    fprintf(stderr, "hybrid next64 failure: %s\n", why);
    exit(2);
}
static void reserve_bytes(uint64_t n) {
    if (n > TRACE_CAP - reserved_bytes) trace_fail("nonrefundable trace byte cap");
    reserved_bytes += n;
}
static void write_reserved(const char *raw, size_t n, uint64_t allowance) {
    if (n == 0 || n > allowance || written_bytes > TRACE_CAP - n)
        trace_fail("bounded trace record");
    size_t offset = 0;
    while (offset < n) {
        ssize_t got = write(trace_fd, raw + offset, n - offset);
        if (got < 0 && errno == EINTR) continue;
        if (got <= 0) trace_fail("trace write");
        offset += (size_t)got;
        written_bytes += (uint64_t)got;
    }
}
static double hia_widen(double x, double toward, unsigned site) {
    uint64_t target = word(toward), direction;
    if (target == UINT64_C(0x7ff0000000000000)) direction = 1;
    else if (target == UINT64_C(0xfff0000000000000)) direction = 0;
    else if (site == 173 && word(x) == 0 &&
             target == UINT64_C(0x3ff0000000000000)) direction = 1;
    else trace_fail("target outside frozen parent call sites");
    if (call_count >= CALL_CAP) trace_fail("native call cap");
    reserve_bytes(CALL_RESERVATION);
    uint64_t ordinal = ++call_count;
    uint64_t input = word(x);
    uint64_t result = next64(input, direction);
    unsigned node = (site == 163 || site == 164 || site == 165 || site == 173)
                    ? 0 : sequence + 1;
    char line[256];
    int n = snprintf(line, sizeof line,
        "{\"kind\":\"next64\",\"n\":%" PRIu64 ",\"case\":\"%s\","
        "\"node\":%u,\"site\":%u,\"direction\":%" PRIu64 ","
        "\"input\":\"%016" PRIx64 "\",\"output\":\"%016" PRIx64 "\"}\n",
        ordinal, case_id, node, site, direction, input, result);
    if (n <= 0 || (size_t)n >= sizeof line) trace_fail("call record capacity");
    write_reserved(line, (size_t)n, CALL_RESERVATION);
    return value(result);
}
int main(int argc, char **argv) {
    if (argc != 3) trace_fail("input path and new call-trace path required");
    trace_fd = open(argv[2], O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (trace_fd < 0) trace_fail("exclusive call trace");
    if (atexit(trace_on_exit) != 0) trace_fail("exit registration");
    struct stat st;
    if (fstat(trace_fd, &st) != 0 || !S_ISREG(st.st_mode) || st.st_nlink != 1 ||
        fchmod(trace_fd, 0600) != 0)
        trace_fail("private regular call trace");
    const char *header =
        "{\"kind\":\"begin\",\"schema\":\"hepta.hia-next64.hybrid.calls.v1\","
        "\"object_sha256\":\"fc1b9c5c7ed3e869e75bcf19eed79d802301de9cd226b9bc214e215f55609e7e\","
        "\"parent_c_sha256\":\"26fd922f3b45704b6f47775bdc19848e044693814478b3c61199e54e05808627\"}\n";
    reserve_bytes(512);
    write_reserved(header, strlen(header), 512);
    char *parent_argv[3] = {argv[0], argv[1], NULL};
    int rc = parent_cash_main(2, parent_argv);
    if (rc != 0) return rc;
    char footer[256];
    reserve_bytes(256);
    int n = snprintf(footer, sizeof footer,
        "{\"kind\":\"complete\",\"calls\":%" PRIu64 ",\"native_nodes\":%u,"
        "\"reserved_bytes\":%" PRIu64 "}\n",
        call_count, total_nodes, reserved_bytes);
    if (n <= 0 || (size_t)n >= sizeof footer) trace_fail("footer capacity");
    write_reserved(footer, (size_t)n, 256);
    if (fsync(trace_fd) != 0) trace_fail("complete trace fsync");
    int fd = trace_fd;
    trace_fd = -1;
    if (close(fd) != 0) trace_fail("complete trace close");
    return 0;
}

