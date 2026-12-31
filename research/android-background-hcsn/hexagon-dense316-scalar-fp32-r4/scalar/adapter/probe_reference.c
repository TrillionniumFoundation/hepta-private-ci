#include "probe_reference.h"
#include <stdlib.h>
#include <string.h>
#include <math.h>
const char *const lpq_case_names[6]={"zero_inputs_zero_elapsed","signed_coordinate_impulses","dense_bounded_synthetic","elapsed_and_receipt_edges","receipt_frontier_with_zero_elapsed","long_continuous_trajectory"};
const unsigned lpq_case_counts[6]={128,64,256,64,64,768};
static uint32_t u32(const unsigned char *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static uint64_t u64(const unsigned char *p){return (uint64_t)u32(p)|(uint64_t)u32(p+4)<<32;}
static double f64(const unsigned char *p){uint64_t b=u64(p);double d;memcpy(&d,&b,8);return d;}
static int vec(const unsigned char **p,double *out,unsigned n){for(unsigned i=0;i<n;i++){out[i]=f64(*p);*p+=8;if(!isfinite(out[i]))return 0;}return 1;}
void lpq_reference_init(LpqReference *r){memset(r,0,sizeof(*r));lpq_file_init(&r->fixture);lpq_file_init(&r->phone);}
int lpq_reference_event(const LpqReference *r,unsigned c,unsigned e,LpqEvent *out){
 if(!r||!r->data||!r->phone_data||!out||c>=6||e>=r->counts[c])return 0;
 size_t off=r->offsets[c]+(size_t)e*3612;if(off+3612>4854762)return 0;
 const unsigned char *p=r->data+off;unsigned global=e;for(unsigned i=0;i<c;i++)global+=r->counts[i];
 const unsigned char *q=r->phone_data+144+(size_t)global*224;if(global>=1344)return 0;
 if(!vec(&p,out->input,32)||!vec(&p,&out->elapsed,1)||!vec(&p,out->original,28)||!vec(&p,out->state,316)||!vec(&p,out->features,71)||!vec(&q,out->phone,28))return 0;
 uint64_t bits=u64(p);memcpy(&out->cursor,&bits,8);p+=8;out->physical=f64(p);p+=8;uint32_t rec=u32(p);memcpy(&out->receipt,&rec,4);p+=4;bits=u64(p);memcpy(&out->receipt_cursor,&bits,8);
 return isfinite(out->physical);
}
int lpq_reference_validate(LpqReference *r){
 if(!r||!r->data||!r->phone_data||memcmp(r->data,"HCSNREF1",8)||u32(r->data+8)!=6||f64(r->data+12)!=3e-12||f64(r->data+20)!=3e-12)return 0;
 if(memcmp(r->phone_data,"LSQPHN01",8)||u32(r->phone_data+8)!=1344||u32(r->phone_data+12)!=28||memcmp(r->phone_data+16,LPQ_FIXTURE_SHA,64)||memcmp(r->phone_data+80,LSQ_PHONE_HEAD_SHA,64))return 0;
 size_t at=28;unsigned total=0;
 for(unsigned c=0;c<6;c++){
  if(at+4>4854762)return 0;unsigned n=u32(r->data+at);at+=4;
  if(n!=strlen(lpq_case_names[c])||at+n+4>4854762||memcmp(r->data+at,lpq_case_names[c],n))return 0;at+=n;
  r->counts[c]=u32(r->data+at);at+=4;if(r->counts[c]!=lpq_case_counts[c])return 0;
  r->offsets[c]=at;at+=(size_t)r->counts[c]*3612;if(at>4854762)return 0;total+=r->counts[c];
  double physical=0;int receipt=0;int64_t receipt_cursor=-1;
  for(unsigned e=0;e<r->counts[c];e++){
   LpqEvent v;if(!lpq_reference_event(r,c,e,&v))return 0;
   for(unsigned i=0;i<32;i++)if(fabs(v.input[i])>1)return 0;
   if((v.input[0]!=0&&v.input[0]!=1&&v.input[0]!=-1)||v.elapsed<0||v.elapsed>1e6)return 0;
   physical+=v.elapsed;if(v.input[0]!=0){receipt=(int)v.input[0];receipt_cursor=e;}
   if(v.cursor!=(int64_t)e+1||v.physical!=physical||v.receipt!=receipt||v.receipt_cursor!=receipt_cursor||v.features[68]!=receipt||v.features[69]!=(receipt==0)||v.features[70]!=1)return 0;
   for(unsigned i=0;i<128;i++)if(fabs(v.state[i])>1.000001)return 0;
   for(unsigned i=128;i<256;i++)if(v.state[i]<0||v.state[i]>1)return 0;
  }
 }
 return at==4854762&&total==1344;
}
int lpq_reference_open(LpqReference *r,const char *fixture,const char *phone){
 if(!r||r->data||r->phone_data||r->fixture.fd!=-1||r->phone.fd!=-1)return 0;
 if(!lpq_file_open(&r->fixture,fixture,4854762,LPQ_FIXTURE_SHA)||!lpq_file_open(&r->phone,phone,301200,LPQ_PHONE_REFERENCE_SHA))return 0;
 r->data=malloc(4854762);r->phone_data=malloc(301200);
 return r->data&&r->phone_data&&lpq_read_at(&r->fixture,r->data,4854762,0)&&lpq_read_at(&r->phone,r->phone_data,301200,0)&&lpq_reference_unchanged(r)&&lpq_reference_validate(r);
}
int lpq_reference_unchanged(const LpqReference *r){return r&&lpq_file_unchanged(&r->fixture)&&lpq_file_unchanged(&r->phone);}
void lpq_reference_close(LpqReference *r){if(!r)return;free(r->data);free(r->phone_data);r->data=NULL;r->phone_data=NULL;lpq_file_close(&r->fixture);lpq_file_close(&r->phone);}
