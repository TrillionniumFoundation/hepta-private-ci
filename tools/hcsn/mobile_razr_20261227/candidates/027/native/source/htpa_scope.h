#ifndef HEPTA_HTPA_SCOPE_H
#define HEPTA_HTPA_SCOPE_H
#include <stdint.h>
#include <stdatomic.h>
uint64_t htpa_boottime_ns(void);
uint64_t htpa_monotonic_ns(void);
/* Retains the caller's original absolute clocks; never renews time. */
int htpa_scope_enter(uint64_t task_boot, uint64_t operation_boot,
                     uint64_t operation_mono, const atomic_int *retired);
int htpa_scope_current(uint64_t exact_operation_boot);
uint64_t htpa_scope_deadline(void);
uint64_t htpa_scope_monotonic_deadline(void);
void htpa_scope_leave(void);
#endif
