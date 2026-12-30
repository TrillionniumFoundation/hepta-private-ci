/* Bounded evidence and explicit IEEE-754 conversion for the isolated QNN provider. */
#ifndef HEPTA_QNN_UTIL_H
#define HEPTA_QNN_UTIL_H
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define EVIDENCE_CAP (1024u*1024u)
typedef struct { char *data; size_t length, capacity; int ok; } Json;
static int json_init(Json *j) {
  memset(j,0,sizeof(*j));j->capacity=EVIDENCE_CAP;
  j->data=(char *)calloc(1,j->capacity);j->ok=j->data!=NULL;return j->ok;
}
static void jp(Json *j,const char *fmt,...) {
  if(!j->ok)return;
  va_list args;va_start(args,fmt);
  int n=vsnprintf(j->data+j->length,j->capacity-j->length,fmt,args);va_end(args);
  if(n<0||(size_t)n>=j->capacity-j->length){j->ok=0;return;}j->length+=(size_t)n;
}
static void js(Json *j,const char *s) {
  if(!s){jp(j,"null");return;}jp(j,"\"");
  size_t n=strnlen(s,8193);if(n>8192){j->ok=0;return;}
  for(size_t i=0;i<n;i++){
    unsigned char c=(unsigned char)s[i];
    if(c=='"'||c=='\\')jp(j,"\\%c",c);
    else if(c<32||c>=127)jp(j,"\\u%04x",(unsigned)c);
    else jp(j,"%c",c);
  }jp(j,"\"");
}
static const char *jb(int x){return x?"true":"false";}
static uint32_t float_bits(float x){uint32_t b;memcpy(&b,&x,4);return b;}
static float bits_float(uint32_t x){float f;memcpy(&f,&x,4);return f;}
static uint16_t float_to_half_rne(float f) {
  uint32_t u=float_bits(f),sign=(u>>16)&0x8000u,exp=(u>>23)&255u,mant=u&0x7fffffu;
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
static float half_to_float(uint16_t h) {
  uint32_t sign=((uint32_t)h&0x8000u)<<16,exp=(h>>10)&31u,mant=h&1023u,u;
  if(exp==31u)u=sign|0x7f800000u|(mant<<13);
  else if(exp)u=sign|((exp+112u)<<23)|(mant<<13);
  else if(!mant)u=sign;
  else {unsigned shift=0;while(!(mant&0x400u)){mant<<=1;shift++;}
    u=sign|((113u-shift)<<23)|((mant&1023u)<<13);}
  return bits_float(u);
}
static void float_hex(Json *j,const float *v,unsigned n) {
  static const char hex[]="0123456789abcdef";jp(j,"\"");
  for(unsigned i=0;i<n;i++){uint32_t u=float_bits(v[i]);
    for(unsigned k=0;k<4;k++){unsigned b=(u>>(8*k))&255u;jp(j,"%c%c",hex[b>>4],hex[b&15]);}}
  jp(j,"\"");
}
static int unit_values(const float *v,unsigned n) {
  for(unsigned i=0;i<n;i++)if(!isfinite(v[i])||v[i]<0.0f||v[i]>1.0f)return 0;
  return 1;
}
#endif
