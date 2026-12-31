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
  if (x.dim(0)!=1 || x.dim(1)!=1 || x.dim(2)!=1 || x.dim(3)!=32 ||
      weight.dim(0)!=1 || weight.dim(1)!=1 || weight.dim(2)!=1 || weight.dim(3)!=32 ||
      bias.dim(0)!=1 || bias.dim(1)!=1 || bias.dim(2)!=1 || bias.dim(3)!=32)
    return GraphStatus::ErrorFatal;
  out.set_dims(x);
  const float *xp = reinterpret_cast<const float *>(&x.get_raw(0,0,0,0));
  const float *wp = reinterpret_cast<const float *>(&weight.get_raw(0,0,0,0));
  const float *bp = reinterpret_cast<const float *>(&bias.get_raw(0,0,0,0));
  float *op = reinterpret_cast<float *>(&out.get_raw(0,0,0,0));
  // Final precision probe deliberately uses Hexagon scalar IEEE binary32.
  // Official SDK19 HVX sf intrinsics may lower to qfloat32; those are not used here.
  // The compiler flags prohibit vectorization, reassociation and FMA contraction.
  for (unsigned i=0;i<32;i++) {
    float product = xp[i] * wp[i];
    op[i] = product + bp[i];
  }
  return GraphStatus::Success;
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
  const unsigned rows=weight.dim(2), cols=weight.dim(3);
  if (!((rows==64 && (cols==32 || cols==64)) || (rows==28 && cols==71)) ||
      weight.dim(0)!=1 || weight.dim(1)!=1 ||
      x.dim(0)!=1 || x.dim(1)!=1 || x.dim(2)!=1 || x.dim(3)!=cols ||
      bias.dim(0)!=1 || bias.dim(1)!=1 || bias.dim(2)!=1 || bias.dim(3)!=rows ||
      out.dim(0)!=1 || out.dim(1)!=1 || out.dim(2)!=1 || out.dim(3)!=rows)
    return GraphStatus::ErrorFatal;
  const float *wp=reinterpret_cast<const float *>(&weight.get_raw(0,0,0,0));
  const float *xp=reinterpret_cast<const float *>(&x.get_raw(0,0,0,0));
  const float *bp=reinterpret_cast<const float *>(&bias.get_raw(0,0,0,0));
  float *yp=reinterpret_cast<float *>(&out.get_raw(0,0,0,0));
  for (unsigned row=0;row<rows;row++) {
    float sum=0.0f;
    for (unsigned col=0;col<cols;col++) {
      float product=wp[row*cols+col]*xp[col];
      sum=sum+product;
    }
    yp[row]=sum+bp[row];
  }
  return GraphStatus::Success;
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
