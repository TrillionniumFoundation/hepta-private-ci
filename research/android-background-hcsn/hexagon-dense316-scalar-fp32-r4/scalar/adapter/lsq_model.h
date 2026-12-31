#ifndef HEPTA_LEASED_QNN_MODEL_H
#define HEPTA_LEASED_QNN_MODEL_H
#include <stdint.h>
#include <stddef.h>
#define LSQ_INPUTS 32
#define LSQ_WIDTH 64
#define LSQ_STATE 316
#define LSQ_FEATURES 71
#define LSQ_OUTPUTS 28
#define LSQ_GRAPHS 11
#define LSQ_MODEL_SHA "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"
#define LSQ_PHONE_HEAD_SHA "936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929"
#define LSQ_CORE_PAYLOAD_SHA "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09"
/* Tensor storage precision is separate from the HTP arithmetic contract. */
typedef enum {
 LSQ_F32_MATH_REQUIRED=32, LSQ_LEGACY_F16_REQUEST=16,
 LSQ_HTP_F32_IO_F16_MATH=3216, LSQ_HTP_F16_IO_F16_MATH=1616,
 LSQ_HTP_CUSTOM_SCALAR_F32=3232, LSQ_HOST_F32_REFERENCE=1179792178
} LsqPrecision;
typedef struct {
 unsigned profile,tensor_bits,math_bits;
 int htp_math_contract_eligible,hardware_precision_observed;
 const char *name;
} LsqPrecisionContract;
typedef enum {
 LSQ_OK=0, LSQ_ARGUMENT=1, LSQ_IDENTITY=2, LSQ_STATE_REJECTED=3,
 LSQ_RETIRED_OR_DEADLINE=4, LSQ_DENSE_FAILURE=5, LSQ_NONFINITE=6,
 LSQ_WRONG_THREAD=7, LSQ_QNN_FAILURE=8, LSQ_PROFILE_REJECTED=9,
 LSQ_CLEANUP_PENDING=10, LSQ_UNSUPPORTED=11
} LsqCode;
typedef struct {
 char runtime_core[65];
 int64_t cursor, receipt_cursor;
 double physical_time;
 int receipt;
 LsqPrecision precision;
 double values[LSQ_STATE];
} LsqState;
typedef struct {
 LsqState state;
 double features[LSQ_FEATURES], original_output[LSQ_OUTPUTS], phone_output[LSQ_OUTPUTS];
 unsigned dense_calls;
} LsqResult;
/* Caller admission owns the real App/HIA scope. This numerical seam grants no action authority.
 * Every dense must use exactly the supplied original event deadline. A failure never selects CPU. */
typedef struct {
 void *opaque;
 const char *runtime_core;
 LsqPrecision precision;
 int (*current)(void *,uint64_t original_deadline_ns);
 int (*dense)(void *,unsigned slot,const double *,unsigned,double *,unsigned,uint64_t);
} LsqKernel;
int lsq_precision_contract(LsqPrecision,LsqPrecisionContract *);
extern const double lsq_config[6],lsq_rates[15],lsq_memory_weights[15];
extern const int lsq_exact_receipt;
int lsq_parameter(unsigned slot,const float **weight,const float **bias,unsigned *rows,unsigned *cols);
int lsq_initial(const char *runtime_core,LsqPrecision precision,LsqState *out);
int lsq_validate_state(const char *runtime_core,LsqPrecision precision,const LsqState *state);
int lsq_step(const LsqKernel *kernel,const double input[LSQ_INPUTS],
             const LsqState *previous,double elapsed,uint64_t original_deadline_ns,LsqResult *out);
#endif
