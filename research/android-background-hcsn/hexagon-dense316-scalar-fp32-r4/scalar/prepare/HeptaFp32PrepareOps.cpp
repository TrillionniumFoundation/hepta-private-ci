// R2 memory fix: '*' denotes output only, not all operands.
// All four operands are explicitly flat FP32. Each independently supports DDR and TCM.
// The 16 concrete memory combinations per operator preserve the original arithmetic body.
// Hepta host-only candidate: exact IEEE binary32 storage and arithmetic.
// The affine result is rounded after multiply and after add; FMA contraction is disabled.
#include <cstdint>
#include "HTP/core/constraints.h"
#include "HTP/core/op_package_feature_support.h"
#include "HTP/core/op_register_ext.h"
#include "HTP/core/optimize.h"
#include "HTP/core/simple_reg.h"
static_assert(sizeof(float) == 4, "binary32 is required");
BEGIN_PKG_OP_DEFINITION(PKG_HeptaFp32);
template<typename Out,typename W,typename X,typename B>
__attribute__((noinline))
int heptaFp32Affine32(Out &out, const X &x,
                     const W &weight, const B &bias) {
  (void)out;(void)x;(void)weight;(void)bias;
  return GraphStatus::ErrorFatal; // metadata only: ARM inference is prohibited
}
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaFp32Affine32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Affine32Fp32", SNAIL)
DEF_TENSOR_PROPERTIES(Op("Affine32Fp32", "x", "weight", "bias"), Flat("*", "x", "weight", "bias"))

// 316-state HCSN dense seam: W[1,1,R,C], x[1,1,1,C], b/y[1,1,1,R].
// Row-major weights; positive-zero accumulator, ascending columns, bias last.
template<typename Out,typename W,typename X,typename B>
__attribute__((noinline))
int heptaDense316Fp32(Out &out, const W &weight,
                     const X &x, const B &bias) {
  (void)out;(void)x;(void)weight;(void)bias;
  return GraphStatus::ErrorFatal; // metadata only: ARM inference is prohibited
}
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_PACKAGE_OP_AND_COST_AND_FLAGS((heptaDense316Fp32<PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM,PlainFloatTensor_TCM>), "Dense316Fp32", SNAIL)
DEF_TENSOR_PROPERTIES(Op("Dense316Fp32", "weight", "x", "bias"), Flat("*", "weight", "x", "bias"))

END_PKG_OP_DEFINITION(PKG_HeptaFp32);
