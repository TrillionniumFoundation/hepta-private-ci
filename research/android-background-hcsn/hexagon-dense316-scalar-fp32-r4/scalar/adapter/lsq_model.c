/* Original leased-stem equations; explicit QNN dense/F64-state numerical profile.
 * No CPU dense implementation, fallback, task adoption, state journal or Android input.
 * Compile without fast-math and with -ffp-contract=off. */
#define _GNU_SOURCE
#include "lsq_model.h"
#include <math.h>
#include <string.h>
#include <limits.h>
static int identity_ok(const char *s) {
 if(!s||strnlen(s,65)!=64)return 0;
 for(unsigned i=0;i<64;i++)if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))return 0;
 return 1;
}
static int finite_array(const double *v,unsigned n) {
 if(!v)return 0;for(unsigned i=0;i<n;i++)if(!isfinite(v[i]))return 0;return 1;
}
static double clip(double x,double a,double b){return fmax(a,fmin(b,x));}
int lsq_initial(const char *runtime_core,LsqPrecision precision,LsqState *out) {
 if(!identity_ok(runtime_core)||!out)return LSQ_ARGUMENT;
 LsqPrecisionContract contract;int policy=lsq_precision_contract(precision,&contract);if(policy)return policy;
 LsqState s;memset(&s,0,sizeof(s));memcpy(s.runtime_core,runtime_core,65);
 s.receipt_cursor=-1;s.precision=precision;
 for(unsigned i=0;i<128;i++){s.values[i]=lsq_config[3];s.values[128+i]=lsq_config[4];}
 for(unsigned i=256;i<316;i++)s.values[i]=.5;
 *out=s;return LSQ_OK;
}
int lsq_validate_state(const char *runtime_core,LsqPrecision precision,const LsqState *s) {
 if(!identity_ok(runtime_core)||!s||memcmp(runtime_core,s->runtime_core,65)||s->precision!=precision)return LSQ_IDENTITY;
 LsqPrecisionContract contract;int policy=lsq_precision_contract(precision,&contract);if(policy)return policy;
 if(s->cursor<0||!isfinite(s->physical_time)||s->physical_time<0)return LSQ_STATE_REJECTED;
 if(s->receipt < -1||s->receipt>1||
    (s->receipt==0?s->receipt_cursor!=-1:
       (s->receipt_cursor<0||s->receipt_cursor>=s->cursor))||
    (!lsq_exact_receipt&&s->receipt!=0))return LSQ_STATE_REJECTED;
 for(unsigned i=0;i<316;i++)if(!isfinite(s->values[i])||s->values[i]<-1e-12||s->values[i]>1+1e-12)
   return LSQ_STATE_REJECTED;
 return LSQ_OK;
}
static int dense(const LsqKernel *k,unsigned slot,const double *in,unsigned n,
                 double *out,unsigned rows,uint64_t deadline,unsigned *calls) {
 if(!k->current(k->opaque,deadline))return LSQ_RETIRED_OR_DEADLINE;
 int rc=k->dense(k->opaque,slot,in,n,out,rows,deadline);(*calls)++;
 if(rc!=LSQ_OK)return rc;
 if(!k->current(k->opaque,deadline))return LSQ_RETIRED_OR_DEADLINE;
 for(unsigned i=0;i<rows;i++)if(!isfinite(out[i])||out[i]!=(double)(float)out[i])return LSQ_NONFINITE;
 return LSQ_OK;
}
int lsq_step(const LsqKernel *k,const double input[32],const LsqState *s,
             double elapsed,uint64_t deadline,LsqResult *out) {
 if(!k||!out||!input||!s||!identity_ok(k->runtime_core)||!k->current||!k->dense)return LSQ_ARGUMENT;
 LsqPrecisionContract contract;int policy=lsq_precision_contract(k->precision,&contract);if(policy)return policy;
 int rc=lsq_validate_state(k->runtime_core,k->precision,s);if(rc)return rc;
 if(s->cursor==INT64_MAX||!isfinite(elapsed)||elapsed<0||elapsed>1e6)return LSQ_ARGUMENT;
 double x[32];memcpy(x,input,sizeof(x));
 for(unsigned i=0;i<32;i++)if(!isfinite(x[i])||fabs(x[i])>1)return LSQ_ARGUMENT;
 if(lsq_exact_receipt&&x[0]!=-1&&x[0]!=0&&x[0]!=1)return LSQ_ARGUMENT;
 if(!k->current(k->opaque,deadline))return LSQ_RETIRED_OR_DEADLINE;
 LsqResult r;memset(&r,0,sizeof(r));memcpy(r.state.runtime_core,k->runtime_core,65);r.state.precision=k->precision;
 double hidden[64],drive[64],time[64],gate[64],mix[64],u[64],projected[64];
 rc=dense(k,0,x,32,hidden,64,deadline,&r.dense_calls);if(rc)return rc;
 for(unsigned layer=0;layer<2;layer++){
  double squares=0;for(unsigned j=0;j<64;j++)squares+=hidden[j]*hidden[j];
  double norm=sqrt(squares/64+lsq_config[2]);if(!isfinite(norm)||norm<=0)return LSQ_NONFINITE;
  for(unsigned j=0;j<64;j++)u[j]=hidden[j]/norm;
  unsigned base=1+4*layer;
  rc=dense(k,base,u,64,drive,64,deadline,&r.dense_calls);if(rc)return rc;
  rc=dense(k,base+1,u,64,time,64,deadline,&r.dense_calls);if(rc)return rc;
  rc=dense(k,base+2,u,64,gate,64,deadline,&r.dense_calls);if(rc)return rc;
  for(unsigned j=0;j<64;j++){
   double dt=lsq_config[0]+(lsq_config[1]-lsq_config[0])/(1+exp(-clip(time[j],-700,700)));
   double distance=.825-drive[j],y=fmax(distance,0);
   double z=exp(-y),gap=-expm1(-y);
   double call=gap*gap*((469.0/2474.0)*(2+z)+(2944.0/11133.0)*(3+2*z+z*z));
   call+=(640.0/3711.0)*(y*exp(-4*y)-gap);call=clip(call,0,1);
   double put=(1+3*y)*exp(-3*y);
   double hit=distance>=0?(.625+.5*y)*z*z:1-.375*exp(2*fmin(distance,0));
   double lambda=.5+hit,eq=.5/(.5+hit);
   double steady=(3*call+9*put+4*eq*hit)/16;
   double db=exp(-.75*dt),da=exp(-lambda*dt);
   double absolute=fabs(lambda-.75)*dt;
   double ratio=absolute==0?1:-expm1(-absolute)/absolute;
   double g=.75*.25*hit*dt*exp(-fmin(lambda,.75)*dt)*ratio;
   double rb=-expm1(-.75*dt)*steady-g*eq;
   double ra=-expm1(-lambda*dt)*eq;
   unsigned index=layer*64+j;
   double b=db*s->values[index]+g*s->values[128+index]+rb;
   double a=da*s->values[128+index]+ra;
   r.state.values[index]=b;r.state.values[128+index]=a;
   mix[j]=6*(b-.375)/(1+exp(-clip(gate[j],-700,700)));
  }
  rc=dense(k,base+3,mix,64,projected,64,deadline,&r.dense_calls);if(rc)return rc;
  for(unsigned j=0;j<64;j++)hidden[j]=hidden[j]+lsq_config[5]*projected[j];
  if(!finite_array(hidden,64))return LSQ_NONFINITE;
 }
 for(unsigned c=0;c<4;c++)for(unsigned m=0;m<15;m++){
  double amount=lsq_rates[m]*elapsed,decay=exp(-amount),gain=-expm1(-amount);
  unsigned index=256+c*15+m;
  r.state.values[index]=decay*s->values[index]+gain*r.state.values[64+c];
 }
 r.state.receipt=s->receipt;r.state.receipt_cursor=s->receipt_cursor;
 if(lsq_exact_receipt&&x[0]!=0){r.state.receipt=(int)x[0];r.state.receipt_cursor=s->cursor;}
 r.state.cursor=s->cursor+1;r.state.physical_time=s->physical_time+elapsed;
 memcpy(r.features,hidden,sizeof(hidden));
 for(unsigned c=0;c<4;c++){
  double sum=0;for(unsigned m=0;m<15;m++)sum+=r.state.values[256+c*15+m]*lsq_memory_weights[m];
  r.features[64+c]=2*(sum-.5);
 }
 r.features[68]=r.state.receipt;r.features[69]=lsq_exact_receipt&&r.state.receipt==0?1:0;r.features[70]=1;
 rc=lsq_validate_state(k->runtime_core,k->precision,&r.state);if(rc)return rc;
 if(!finite_array(r.features,71))return LSQ_NONFINITE;
 rc=dense(k,9,r.features,71,r.original_output,28,deadline,&r.dense_calls);if(rc)return rc;
 rc=dense(k,10,r.features,71,r.phone_output,28,deadline,&r.dense_calls);if(rc)return rc;
 if(!k->current(k->opaque,deadline))return LSQ_RETIRED_OR_DEADLINE;
 /* This returns a numeric proposal only. HIA effect authorization and durable commit remain external. */
 *out=r;return LSQ_OK;
}
