#define _GNU_SOURCE
#include "htpa_scope.h"
#include <time.h>
#include <string.h>
#include <unistd.h>
#include <sys/syscall.h>
#include <sys/types.h>
#include <limits.h>
typedef struct {
 uint64_t task_boot, operation_boot, operation_mono;
 const atomic_int *retired;
 pid_t pid, tid;
 int active;
} Scope;
static _Thread_local Scope current;
static uint64_t clock_ns(clockid_t clock) {
 struct timespec t;
 if (clock_gettime(clock, &t) || t.tv_sec < 0 || t.tv_nsec < 0 ||
     t.tv_nsec >= 1000000000L || (uint64_t)t.tv_sec > UINT64_MAX / UINT64_C(1000000000)) return 0;
 return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}
uint64_t htpa_boottime_ns(void) { return clock_ns(CLOCK_BOOTTIME); }
uint64_t htpa_monotonic_ns(void) { return clock_ns(CLOCK_MONOTONIC); }
uint64_t htpa_scope_deadline(void) { return current.active ? current.operation_boot : 0; }
uint64_t htpa_scope_monotonic_deadline(void) { return current.active ? current.operation_mono : 0; }
int htpa_scope_current(uint64_t exact_operation_boot) {
 if (!current.active || current.pid != getpid() || current.tid != (pid_t)syscall(SYS_gettid) ||
     !current.retired || atomic_load_explicit(current.retired, memory_order_acquire) ||
     exact_operation_boot != current.operation_boot) return 0;
 uint64_t boot = htpa_boottime_ns(), mono = htpa_monotonic_ns();
 return boot && mono && boot < current.task_boot && boot < current.operation_boot &&
        mono < current.operation_mono;
}
int htpa_scope_enter(uint64_t task_boot, uint64_t operation_boot,
                     uint64_t operation_mono, const atomic_int *retired) {
 if (current.active || !task_boot || !operation_boot || operation_boot > task_boot ||
     !operation_mono || !retired) return 0;
 current = (Scope){task_boot, operation_boot, operation_mono, retired,
                   getpid(), (pid_t)syscall(SYS_gettid), 1};
 if (!htpa_scope_current(operation_boot)) { memset(&current, 0, sizeof(current)); return 0; }
 return 1;
}
void htpa_scope_leave(void) { memset(&current, 0, sizeof(current)); }
