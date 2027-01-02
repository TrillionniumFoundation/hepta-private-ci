/* HOST-only arithmetic simulations. This file is never linked into the Android candidate. */
#define _GNU_SOURCE
#include "lsq_model.h"
#include "lsq_half.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include <limits.h>
static unsigned checks;
#define CHECK(x) do{if(!(x)){fprintf(stderr,"CHECK %u failed at %s:%d: %s\n",checks,__FILE__,__LINE__,#x);exit(1);}checks++;}while(0)
static const char *ids[]={
 "1111111111111111111111111111111111111111111111111111111111111111",
 "2222222222222222222222222222222222222222222222222222222222222222",
 "3333333333333333333333333333333333333333333333333333333333333333",
 "4444444444444444444444444444444444444444444444444444444444444444"};
typedef struct {int mode,fault,at,retired;unsigned calls;uint64_t deadline;} Mock;
static int current(void *v,uint64_t d){Mock *m=v;return !m->retired&&d==m->deadline;}
static float half(float x){return lsq_half_to_float(lsq_float_to_half(x));}
static int mock_dense(void *v,unsigned slot,const double *x,unsigned n,double *y,unsigned rows,uint64_t d) {
 Mock *m=v;const float *w,*b;unsigned nr,nc;
 if(d!=m->deadline||slot!=m->calls%11||lsq_parameter(slot,&w,&b,&nr,&nc)||nr!=rows||nc!=n)return LSQ_ARGUMENT;
 m->calls++;
 if(m->fault==1&&(int)m->calls==m->at)return LSQ_QNN_FAILURE;
 for(unsigned r=0;r<rows;r++){
  float sum=0;
  for(unsigned c=0;c<n;c++){
   float a=w[r*n+c],z=(float)x[c];
   if(m->mode>=2){a=half(a);z=half(z);}
   if(m->mode==1)sum=fmaf(a,z,sum);
   else if(m->mode==3)sum=half(sum+half(a*z));
   else {float product=a*z;sum=sum+product;}
  }
  float bias=b[r];if(m->mode>=2)bias=half(bias);
  float out=sum+bias;if(m->mode>=2)out=half(out);
  y[r]=out;
 }
 if((int)m->calls==m->at){
  if(m->fault==2)y[0]=NAN;
  if(m->fault==3)y[0]=.1;
  if(m->fault==4)m->retired=1;
 }
 return LSQ_OK;
}
static LsqKernel kernel(Mock *m) {
 LsqKernel k={m,ids[m->mode],m->mode>=2?LSQ_HTP_F16_IO_F16_MATH:LSQ_HOST_F32_REFERENCE,current,mock_dense};return k;
}
typedef struct {const unsigned char *raw;size_t n,pos;} Reader;
static const unsigned char *readn(Reader *r,size_t n){if(n>r->n-r->pos){fprintf(stderr,"fixture truncated\n");exit(2);}const unsigned char *p=r->raw+r->pos;r->pos+=n;return p;}
static uint32_t u32(Reader *r){const unsigned char *p=readn(r,4);return p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static uint64_t u64(Reader *r){uint64_t a=u32(r),b=u32(r);return a|(b<<32);}
static double real(Reader *r){uint64_t b=u64(r);double v;memcpy(&v,&b,8);return v;}
static void doubles(Reader *r,double *v,unsigned n){for(unsigned i=0;i<n;i++)v[i]=real(r);}
static unsigned char *file(const char *p,size_t *n) {
 FILE *f=fopen(p,"rb");CHECK(f);CHECK(fseek(f,0,SEEK_END)==0);long size=ftell(f);CHECK(size>0&&size<6000000);
 CHECK(fseek(f,0,SEEK_SET)==0);unsigned char *b=malloc((size_t)size);CHECK(b);
 CHECK(fread(b,1,(size_t)size,f)==(size_t)size);CHECK(fclose(f)==0);*n=(size_t)size;return b;
}
typedef struct {
 unsigned events;uint64_t scalars,violations,phone_scalars,phone_violations;
 double max_state,max_features,max_original,max_phone;
} Metrics;
static double compare(const double *a,const double *b,unsigned n,uint64_t *scalars,uint64_t *violations) {
 double mx=0;for(unsigned i=0;i<n;i++){
  double e=fabs(a[i]-b[i]);if(!isfinite(a[i])||!isfinite(e)||e>3e-5+3e-5*fabs(b[i]))(*violations)++;
  if(e>mx)mx=e;(*scalars)++;
 }return mx;
}
static Metrics sequence(const unsigned char *raw,size_t bytes,int mode) {
 Metrics m;memset(&m,0,sizeof(m));Reader r={raw,bytes,0};
 CHECK(!memcmp(readn(&r,8),"HCSNREF1",8));CHECK(u32(&r)==6);CHECK(real(&r)==3e-12&&real(&r)==3e-12);
 Mock mock={mode,0,0,0,0,UINT64_C(1000000000000)};LsqKernel k=kernel(&mock);
 for(unsigned c=0;c<6;c++){
  unsigned n=u32(&r);CHECK(n>0&&n<256);readn(&r,n);unsigned count=u32(&r);CHECK(count>0&&count<=1000);
  LsqState s;CHECK(lsq_initial(k.runtime_core,k.precision,&s)==0);
  for(unsigned e=0;e<count;e++){
   double input[32],output[28],packed[316],features[71],phone[28];
   doubles(&r,input,32);double elapsed=real(&r);
   doubles(&r,output,28);doubles(&r,packed,316);doubles(&r,features,71);
   int64_t cursor=(int64_t)u64(&r);double physical=real(&r);int receipt=(int32_t)u32(&r);int64_t receipt_cursor=(int64_t)u64(&r);
   const float *w,*bias;unsigned rows,cols;CHECK(lsq_parameter(10,&w,&bias,&rows,&cols)==0&&rows==28&&cols==71);
   for(unsigned row=0;row<28;row++){double sum=0;for(unsigned col=0;col<71;col++)sum+=(double)w[row*71+col]*features[col];phone[row]=sum;}
   LsqState before=s;LsqResult actual;memset(&actual,0xa7,sizeof(actual));unsigned calls=mock.calls;
   int rc=lsq_step(&k,input,&s,elapsed,mock.deadline,&actual);
   CHECK(rc==LSQ_OK);CHECK(mock.calls==calls+11&&actual.dense_calls==11);
   CHECK(!memcmp(&s,&before,sizeof(s)));
   CHECK(actual.state.cursor==cursor&&actual.state.receipt==receipt&&actual.state.receipt_cursor==receipt_cursor);
   CHECK(actual.state.physical_time==physical);
   double v=compare(actual.state.values,packed,316,&m.scalars,&m.violations);if(v>m.max_state)m.max_state=v;
   v=compare(actual.features,features,71,&m.scalars,&m.violations);if(v>m.max_features)m.max_features=v;
   v=compare(actual.original_output,output,28,&m.scalars,&m.violations);if(v>m.max_original)m.max_original=v;
   v=compare(actual.phone_output,phone,28,&m.phone_scalars,&m.phone_violations);if(v>m.max_phone)m.max_phone=v;
   s=actual.state;m.events++;
  }
 }
 CHECK(r.pos==r.n&&m.events==1344&&m.scalars==557760&&m.phone_scalars==37632);
 if(mode<2)CHECK(m.violations==0&&m.phone_violations==0);
 else CHECK(m.violations+m.phone_violations>0);
 return m;
}
static void negatives(void) {
 for(unsigned kind=0;kind<12;kind++){
  Mock m={0,0,0,0,0,9000};LsqKernel k=kernel(&m);LsqState s;CHECK(lsq_initial(k.runtime_core,k.precision,&s)==0);
  double x[32]={0},elapsed=.1;uint64_t deadline=m.deadline;
  if(kind==0)x[4]=NAN;if(kind==1)x[4]=INFINITY;if(kind==2)x[4]=1.01;
  if(kind==3)x[0]=.5;if(kind==4)elapsed=-1;if(kind==5)elapsed=NAN;if(kind==6)elapsed=1000001;
  if(kind==7)s.values[270]=1.1;if(kind==8)s.runtime_core[0]='8';if(kind==9)s.precision=LSQ_HTP_F16_IO_F16_MATH;
  if(kind==10)s.cursor=INT64_MAX;if(kind==11)deadline++;
  LsqState before=s;LsqResult out,original;memset(&out,0xa6,sizeof(out));original=out;
  CHECK(lsq_step(&k,x,&s,elapsed,deadline,&out)!=LSQ_OK);CHECK(m.calls==0);
  CHECK(!memcmp(&s,&before,sizeof(s))&&!memcmp(&out,&original,sizeof(out)));
 }
 for(int fault=1;fault<=4;fault++)for(unsigned point=0;point<4;point++){
  int points[]={1,5,10,11};Mock m={0,fault,points[point],0,0,9000};LsqKernel k=kernel(&m);
  LsqState s,before;CHECK(lsq_initial(k.runtime_core,k.precision,&s)==0);before=s;
  LsqResult out,original;memset(&out,0xa6,sizeof(out));original=out;double x[32]={0};
  CHECK(lsq_step(&k,x,&s,.1,m.deadline,&out)!=LSQ_OK);CHECK(m.calls==(unsigned)m.at);
  CHECK(!memcmp(&s,&before,sizeof(s))&&!memcmp(&out,&original,sizeof(out)));
 }
 LsqState s;CHECK(lsq_initial("bad",LSQ_HOST_F32_REFERENCE,&s)!=LSQ_OK);
 CHECK(lsq_initial(ids[0],(LsqPrecision)0,&s)!=LSQ_OK);
 CHECK(lsq_initial(ids[0],LSQ_HOST_F32_REFERENCE,&s)==LSQ_OK);
 CHECK(lsq_validate_state(ids[1],LSQ_HOST_F32_REFERENCE,&s)==LSQ_IDENTITY);
 CHECK(lsq_validate_state(ids[0],LSQ_HTP_F16_IO_F16_MATH,&s)==LSQ_IDENTITY);
 CHECK(lsq_validate_state(ids[0],LSQ_HOST_F32_REFERENCE,&s)==LSQ_OK);
 s.receipt=1;s.receipt_cursor=0;CHECK(lsq_validate_state(ids[0],LSQ_HOST_F32_REFERENCE,&s)!=LSQ_OK);
 unsigned finite=0;
 for(unsigned i=0;i<65536;i++){
  float f=lsq_half_to_float((uint16_t)i);
  if(isfinite(f)){if(lsq_float_to_half(f)!=i){fprintf(stderr,"half roundtrip %u\n",i);exit(1);}finite++;}
 }
 CHECK(finite==63488);
 CHECK(lsq_float_to_half(1.00048828125f)==0x3c00);
 CHECK(lsq_float_to_half(1.00146484375f)==0x3c02);
 CHECK(lsq_float_to_half(-0.0f)==0x8000);
 CHECK(lsq_float_to_half(65520.0f)==0x7c00);
 CHECK(lsq_float_to_half(0x1p-25f)==0);
 CHECK(lsq_float_to_half(0x1.000002p-25f)==1);
}
static void slow_negative(unsigned *frozen,double *err) {
 *frozen=0;double worst=0;
 for(unsigned m=0;m<15;m++){
  double amount=lsq_rates[m]*.01,d=exp(-amount),g=-expm1(-amount),realvalue=.5;
  float dh=half((float)d),gh=half((float)g),approx=.5f;
  for(unsigned j=0;j<4096;j++){realvalue=d*realvalue+g*.2;approx=half(half(dh*approx)+half(gh*half(.2f)));}
  if(approx==.5f)(*frozen)++;
  worst+=((double)approx-realvalue)*lsq_memory_weights[m];
 }
 *err=fabs(2*worst);CHECK(*frozen==5&&fabs(*err-0.07532272213976757)<3e-12);
}
int main(int argc,char **argv) {
 CHECK(argc==2);size_t bytes=0;unsigned char *raw=file(argv[1],&bytes);
 Metrics results[4];for(int i=0;i<4;i++)results[i]=sequence(raw,bytes,i);
 negatives();unsigned frozen;double error;slow_negative(&frozen,&error);
 printf("{\"schema\":\"hepta.leased-qnn.host-numeric-qualification.v1\",\"passed\":true,\"host_assertions\":%u,",checks);
 printf("\"qnn_runtime_calls\":0,\"phone_operations\":0,\"actual_htp_executed\":false,\"synthetic_sequences\":true,");
 printf("\"original_oracle_tolerance\":[3e-12,3e-12],\"unchanged_mixed_tolerance\":[3e-5,3e-5],\"profiles\":[");
 const char *names[]={"HOST_F32_SEPARATE","HOST_F32_FMA","HOST_F16_STORAGE_F32_ACCUMULATION","HOST_F16_EACH_PRODUCT_AND_ACCUMULATION"};
 for(unsigned i=0;i<4;i++){
  Metrics *r=&results[i];
  printf("%s{\"profile\":\"%s\",\"events\":%u,\"scalars\":%llu,\"phone_scalars\":%llu,"
   "\"violations\":%llu,\"phone_violations\":%llu,\"max_state_abs_error\":%.17g,"
   "\"max_feature_abs_error\":%.17g,\"max_original_output_abs_error\":%.17g,\"max_phone_output_abs_error\":%.17g,"
   "\"passes_unchanged_mixed_tolerance\":%s,\"actual_htp_rounding_simulated\":false}",
   i?",":"",names[i],r->events,(unsigned long long)r->scalars,(unsigned long long)r->phone_scalars,
   (unsigned long long)r->violations,(unsigned long long)r->phone_violations,
   r->max_state,r->max_features,r->max_original,r->max_phone,i<2?"true":"false");
 }
 printf("],\"stable_gain_all_f16_theta_negative\":{\"frozen_modes\":%u,\"weighted_memory_error\":%.17g},"
  "\"f16_request_is_not_numerically_admitted\":true,\"no_mobile_backend_adoption\":true}\n",frozen,error);
 free(raw);return 0;
}
