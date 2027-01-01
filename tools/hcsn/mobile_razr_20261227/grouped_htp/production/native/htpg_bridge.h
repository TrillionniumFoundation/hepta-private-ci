#ifndef HEPTA_HTPG_BRIDGE_H
#define HEPTA_HTPG_BRIDGE_H
#include "htpg_backend.h"
#include <stdint.h>
#include <stddef.h>
#define HTPG_ID_UNITS 512u
#define HTPG_JSON_ID (HTPG_ID_UNITS * 6u + 3u)
#define HTPG_PATH 1024u
#define HTPG_JSON_CAP 24576u
typedef struct {
 uint64_t boot, mono;
 int uid, pid, tid;
} HtpgStart;
typedef struct {
 const char *native_dir, *dsp_dir;
 const float *weights;
 size_t weight_count;
 const char *stem_sha, *head_sha, *binding_sha;
 const uint16_t *task_id, *worker_generation;
 size_t task_units, generation_units;
 int expected_uid;
 int64_t task_deadline_elapsed_ms;
} HtpgAllocate;
typedef struct {
 int code;
 unsigned output_elements;
 double values[64];
 char json[HTPG_JSON_CAP];
} HtpgResult;
HtpgStart htpg_start(void);
/* A zero result owns no published registry entry and no QNN allocation. */
int64_t htpg_allocate(const HtpgAllocate *, int *code);
void htpg_open(int64_t, int64_t mono, int64_t elapsed_ms, HtpgStart, HtpgResult *);
void htpg_begin_event(int64_t,int64_t admitted_event_id,int64_t mono,int64_t elapsed_ms,HtpgStart,HtpgResult *);
void htpg_finish_event(int64_t,int64_t admitted_event_id,int64_t mono,int64_t elapsed_ms,HtpgStart,HtpgResult *);
void htpg_dense(int64_t,int64_t admitted_event_id, int weight_index, const double *, unsigned count,
                 int64_t mono, HtpgStart, HtpgResult *);
void htpg_retire(int64_t, HtpgStart, HtpgResult *);
void htpg_close(int64_t, HtpgStart, HtpgResult *);
#endif
