#ifndef HEPTA_LEASED_QNN_HALF_H
#define HEPTA_LEASED_QNN_HALF_H
#include <stdint.h>
#include <string.h>
static inline uint32_t lsq_float_bits(float x){uint32_t b;memcpy(&b,&x,4);return b;}
static inline float lsq_bits_float(uint32_t x){float f;memcpy(&f,&x,4);return f;}
static inline uint16_t lsq_float_to_half(float f) {
  uint32_t u=lsq_float_bits(f),sign=(u>>16)&0x8000u,exp=(u>>23)&255u,mant=u&0x7fffffu;
  if(exp==255u)return (uint16_t)(sign|0x7c00u|(mant?0x0200u:0u));
  if(exp>142u)return (uint16_t)(sign|0x7c00u);
  if(exp<102u)return (uint16_t)sign;
  if(exp<113u){
    uint32_t v=mant|0x800000u,shift=126u-exp;
    uint32_t q=v>>shift,mask=(UINT32_C(1)<<shift)-1u,rem=v&mask,half=UINT32_C(1)<<(shift-1u);
    if(rem>half||(rem==half&&(q&1u)))q++;
    return (uint16_t)(sign|q);
  }
  uint32_t q=((exp-112u)<<10)|(mant>>13),rem=mant&0x1fffu;
  if(rem>0x1000u||(rem==0x1000u&&(q&1u)))q++;
  return (uint16_t)(sign|q);
}
static inline float lsq_half_to_float(uint16_t h) {
  uint32_t sign=((uint32_t)h&0x8000u)<<16,exp=(h>>10)&31u,mant=h&1023u,u;
  if(exp==31u)u=sign|0x7f800000u|(mant<<13);
  else if(exp)u=sign|((exp+112u)<<23)|(mant<<13);
  else if(!mant)u=sign;
  else {unsigned shift=0;while(!(mant&0x400u)){mant<<=1;shift++;}
    u=sign|((113u-shift)<<23)|((mant&1023u)<<13);}
  return lsq_bits_float(u);
}

#endif
