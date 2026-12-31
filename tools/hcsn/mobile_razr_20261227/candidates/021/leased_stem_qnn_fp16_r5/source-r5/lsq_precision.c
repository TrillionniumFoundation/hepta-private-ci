#include "lsq_model.h"
#include <string.h>
int lsq_precision_contract(LsqPrecision p,LsqPrecisionContract *out) {
 if(!out)return LSQ_ARGUMENT;
 memset(out,0,sizeof(*out));out->profile=(unsigned)p;
 if(p==LSQ_F32_MATH_REQUIRED||p==LSQ_LEGACY_F16_REQUEST)return LSQ_UNSUPPORTED;
 if(p==LSQ_HOST_F32_REFERENCE){
  out->tensor_bits=32;out->math_bits=32;out->name="HOST_FP32_REFERENCE_ONLY";return LSQ_OK;
 }
 if(p==LSQ_HTP_F32_IO_F16_MATH){out->tensor_bits=32;out->name="HTP_FP32_IO_FP16_MATH";}
 else if(p==LSQ_HTP_F16_IO_F16_MATH){out->tensor_bits=16;out->name="HTP_FP16_IO_FP16_MATH";}
 else return LSQ_ARGUMENT;
 out->math_bits=16;out->htp_math_contract_eligible=1;
 /* Published SDK contract; this is not hardware precision telemetry. */
 out->hardware_precision_observed=0;return LSQ_OK;
}
