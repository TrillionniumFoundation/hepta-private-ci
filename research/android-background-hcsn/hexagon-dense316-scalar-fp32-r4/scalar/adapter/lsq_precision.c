#include "lsq_model.h"
#include <string.h>
/* A source/ELF-bound custom scalar implementation, not the built-in HTP FP16 contract.
 * Numerical/ISA evidence remains separate from hardware precision telemetry. */
int lsq_precision_contract(LsqPrecision p,LsqPrecisionContract *out) {
 if(!out)return LSQ_ARGUMENT;
 memset(out,0,sizeof(*out));out->profile=(unsigned)p;
 if(p==LSQ_HOST_F32_REFERENCE){out->tensor_bits=32;out->math_bits=32;out->name="HOST_FP32_REFERENCE_ONLY";return LSQ_OK;}
 if(p!=LSQ_HTP_CUSTOM_SCALAR_F32)return LSQ_UNSUPPORTED;
 out->tensor_bits=32;out->math_bits=32;out->name="CUSTOM_HEXAGON_SCALAR_FP32";
 out->htp_math_contract_eligible=1;out->hardware_precision_observed=0;
 return LSQ_OK;
}
