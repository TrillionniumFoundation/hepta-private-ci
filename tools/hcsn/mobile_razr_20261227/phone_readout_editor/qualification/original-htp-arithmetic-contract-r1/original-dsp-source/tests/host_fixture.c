/* HOST reference qualification only; never linked to the Android adapter. */
#define _GNU_SOURCE
#include "lsq_model.h"
#include "probe_reference.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
typedef struct {unsigned calls;uint64_t deadline;} Host;
static int current(void *p,uint64_t d){Host *h=p;return d==h->deadline;}
static int scalar(void *p,unsigned slot,const double *x,unsigned n,double *y,unsigned rows,uint64_t d){
 Host *h=p;const float *w,*b;unsigned nr,nc;
 if(d!=h->deadline||slot!=h->calls%11||lsq_parameter(slot,&w,&b,&nr,&nc)||nr!=rows||nc!=n)return LSQ_ARGUMENT;
 h->calls++;
 for(unsigned r=0;r<rows;r++){float sum=0.0f;for(unsigned j=0;j<n;j++){float product=w[r*n+j]*(float)x[j];sum=sum+product;}y[r]=(double)(float)(sum+b[r]);}
 return LSQ_OK;
}
static unsigned long long violations=0,scalars=0;static double maxima[4];
static void compare(const double *a,const double *b,unsigned n,unsigned group){
 for(unsigned i=0;i<n;i++){double err=fabs(a[i]-b[i]);if(!isfinite(a[i])||err>3e-5+3e-5*fabs(b[i]))violations++;if(err>maxima[group])maxima[group]=err;scalars++;}
}
int main(int argc,char **argv){
 if(argc!=3)return 64;
 LpqReference ref;lpq_reference_init(&ref);if(!lpq_reference_open(&ref,argv[1],argv[2]))return 1;
 const char *id="1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef";
 Host host={0,UINT64_C(600000000000)};LsqKernel k={&host,id,LSQ_HTP_CUSTOM_SCALAR_F32,current,scalar};
 unsigned events=0;int exact=1;
 for(unsigned c=0;c<6;c++){
  LsqState s;if(lsq_initial(id,k.precision,&s))return 2;
  for(unsigned e=0;e<ref.counts[c];e++){
   LpqEvent v;LsqResult result;if(!lpq_reference_event(&ref,c,e,&v))return 3;
   if(lsq_step(&k,v.input,&s,v.elapsed,host.deadline,&result))return 4;
   compare(result.state.values,v.state,316,0);compare(result.features,v.features,71,1);
   compare(result.original_output,v.original,28,2);compare(result.phone_output,v.phone,28,3);
   if(result.dense_calls!=11||result.state.cursor!=v.cursor||result.state.receipt!=v.receipt||
      result.state.receipt_cursor!=v.receipt_cursor||result.state.physical_time!=v.physical)exact=0;
   s=result.state;events++;
  }
 }
 int identity=lpq_reference_unchanged(&ref);lpq_reference_close(&ref);
 int pass=events==1344&&host.calls==14784&&scalars==595392&&!violations&&exact&&identity;
 printf("{\"schema\":\"hepta.custom-scalar.host-fixture.v1\",\"passed\":%s,\"host_only\":true,\"qnn_runtime_calls\":0,\"device_execution\":false,\"events\":%u,\"dense_calls\":%u,\"state_values\":316,\"checked_scalars\":%llu,\"violations\":%llu,\"atol\":3e-5,\"rtol\":3e-5,\"exact_cursor_clock_receipt\":%s,\"fixtures_unchanged\":%s,\"max_abs_errors\":[%.17g,%.17g,%.17g,%.17g]}\n",pass?"true":"false",events,host.calls,scalars,violations,exact?"true":"false",identity?"true":"false",maxima[0],maxima[1],maxima[2],maxima[3]);
 return pass?0:1;
}
