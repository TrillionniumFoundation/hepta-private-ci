#ifndef HEPTA_LPQ_REFERENCE_H
#define HEPTA_LPQ_REFERENCE_H
#include "probe_integrity.h"
#include "lsq_model.h"
#define LPQ_FIXTURE_SHA "2bba29ef17c67a2fba447ca0aed60e1fcb83743cafc0d4771af1b375cb49c3ac"
#define LPQ_PHONE_REFERENCE_SHA "e0bd1c5a0c24baf881408a2e6ae26f3bc1c6cf02a894f7cf7002492eac439a5e"
#define LPQ_EVENTS 1344
typedef struct {double input[32],elapsed,original[28],state[316],features[71],phone[28];int64_t cursor,receipt_cursor;double physical;int receipt;} LpqEvent;
typedef struct {LpqFile fixture,phone;unsigned char *data,*phone_data;size_t offsets[6];unsigned counts[6];} LpqReference;
extern const char *const lpq_case_names[6];
extern const unsigned lpq_case_counts[6];
void lpq_reference_init(LpqReference *);
int lpq_reference_open(LpqReference *,const char *,const char *);
int lpq_reference_validate(LpqReference *);
int lpq_reference_event(const LpqReference *,unsigned,unsigned,LpqEvent *);
int lpq_reference_unchanged(const LpqReference *);
void lpq_reference_close(LpqReference *);
#endif
