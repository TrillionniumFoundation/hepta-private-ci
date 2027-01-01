#ifndef HEPTA_HGQP_RUNTIME_H
#define HEPTA_HGQP_RUNTIME_H
#include "probe_integrity.h"
#include "lsq_qnn_bank.h"
#include "System/QnnSystemInterface.h"
typedef struct {
 LpqFile files[8];void *libraries[4];const QnnInterface_t *provider;QNN_INTERFACE_VER_TYPE api;
 Qnn_LogHandle_t log;Qnn_BackendHandle_t backend;Qnn_DeviceHandle_t device;
 /* deadline_ns is the immutable task lifetime, never the shorter open bound. */
 uint64_t deadline_ns,last_rc,open_deadline_ns,open_monotonic_ns;int opening;int rc_present,environment_held,previous_present,cleanup_known;
 char stage[64],cleanup_stage[64],previous[LPQ_PATH],leased[LPQ_PATH],native_dir[LPQ_PATH],dsp_dir[LPQ_PATH];
 uint64_t cleanup_rc;int cleanup_rc_present;
} HgqpRuntime;
extern const char *const hgqp_sdk_names[8],*const hgqp_sdk_hashes[8];
extern const uint64_t hgqp_sdk_bytes[8];
void hgqp_runtime_init(HgqpRuntime *);
int hgqp_runtime_open(HgqpRuntime *,const char *,const char *,uint64_t,uint64_t,uint64_t);
int hgqp_runtime_current(const HgqpRuntime *);
int hgqp_runtime_close(HgqpRuntime *);
#endif
