#define _GNU_SOURCE
#include <stdint.h>
#include <sched.h>
#include <sys/resource.h>
#include <time.h>

typedef void (*slot_function)(const uint64_t *, uint64_t *);

static uint64_t nanoseconds(struct timespec value) {
    return (uint64_t)value.tv_sec * 1000000000ULL + (uint64_t)value.tv_nsec;
}

// Python crosses this ABI once per measured block, not once per native call.
int measure_block(slot_function function, const uint64_t *arguments,
                  uint64_t *results, uint64_t count, uint64_t *stats) {
    struct timespec wall_start, wall_end, cpu_start, cpu_end;
    struct rusage before, after;
    int first_cpu = sched_getcpu();
    if (getrusage(RUSAGE_THREAD, &before) ||
        clock_gettime(CLOCK_THREAD_CPUTIME_ID, &cpu_start) ||
        clock_gettime(CLOCK_MONOTONIC_RAW, &wall_start)) {
        return 1;
    }
    for (uint64_t i = 0; i < count; ++i) {
        function(arguments, results);
    }
    if (clock_gettime(CLOCK_MONOTONIC_RAW, &wall_end) ||
        clock_gettime(CLOCK_THREAD_CPUTIME_ID, &cpu_end) ||
        getrusage(RUSAGE_THREAD, &after)) {
        return 1;
    }
    stats[0] = nanoseconds(wall_end) - nanoseconds(wall_start);
    stats[1] = nanoseconds(cpu_end) - nanoseconds(cpu_start);
    stats[2] = (uint64_t)(after.ru_nvcsw - before.ru_nvcsw);
    stats[3] = (uint64_t)(after.ru_nivcsw - before.ru_nivcsw);
    stats[4] = (uint64_t)first_cpu;
    stats[5] = (uint64_t)sched_getcpu();
    return 0;
}
