#include "hgq_output_guard.h"
#include "lsq_model.h"
#include "lsq_half.h"
#include <math.h>
#include <string.h>
int hgq_output_sentinel(void *buffer,unsigned rows,unsigned bits) {
 if(!buffer||!rows||rows>192||(bits!=16&&bits!=32))return LSQ_ARGUMENT;
 unsigned char *p=buffer;
 for(unsigned i=0;i<rows;i++){
  if(bits==32){uint32_t qnan=UINT32_C(0x7fc00000);memcpy(p+i*4,&qnan,4);}
  else {uint16_t qnan=UINT16_C(0x7e00);memcpy(p+i*2,&qnan,2);}
 }
 return LSQ_OK;
}
int hgq_output_finite(const void *buffer,unsigned rows,unsigned bits,double *out,unsigned *count) {
 if(!buffer||!out||!count||!rows||rows>192||(bits!=16&&bits!=32))return LSQ_ARGUMENT;
 const unsigned char *p=buffer;double values[192];unsigned good=0;
 for(unsigned i=0;i<rows;i++){
  if(bits==32){float value;memcpy(&value,p+i*4,4);values[i]=value;}
  else {uint16_t value;memcpy(&value,p+i*2,2);values[i]=lsq_half_to_float(value);}
  if(isfinite(values[i]))good++;
 }
 *count=good;
 if(good!=rows)return LSQ_NONFINITE;
 memcpy(out,values,rows*sizeof(double));return LSQ_OK;
}
