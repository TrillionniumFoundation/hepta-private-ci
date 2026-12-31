#ifndef HEPTA_HTPA_BRIDGE_H
#define HEPTA_HTPA_BRIDGE_H
#include "htpa_backend.h"
#include <stdint.h>
#include <stddef.h>
#define HTPA_ID_UNITS 512u
#define HTPA_JSON_ID (HTPA_ID_UNITS * 6u + 3u)
#define HTPA_PATH 1024u
#define HTPA_JSON_CAP 24576u
typedef struct {
 uint64_t boot, mono;
 int uid, pid, tid;
} HtpaStart;
typedef struct {
 const char *native_dir, *dsp_dir;
 const float *weights;
 size_t weight_count;
 const char *stem_sha, *head_sha, *binding_sha;
 const uint16_t *task_id, *worker_generation;
 size_t task_units, generation_units;
 int expected_uid;
 int64_t task_deadline_elapsed_ms;
} HtpaAllocate;
typedef struct {
 int code;
 unsigned output_elements;
 double values[64];
 char json[HTPA_JSON_CAP];
} HtpaResult;
HtpaStart htpa_start(void);
/* A zero result owns no published registry entry and no QNN allocation. */
int64_t htpa_allocate(const HtpaAllocate *, int *code);
void htpa_open(int64_t, int64_t mono, int64_t elapsed_ms, HtpaStart, HtpaResult *);
void htpa_begin_event(int64_t, int64_t mono, int64_t elapsed_ms, HtpaStart, HtpaResult *);
void htpa_dense(int64_t, int weight_index, const double *, unsigned count,
                 int64_t mono, HtpaStart, HtpaResult *);
void htpa_retire(int64_t, HtpaStart, HtpaResult *);
void htpa_close(int64_t, HtpaStart, HtpaResult *);
#endif
