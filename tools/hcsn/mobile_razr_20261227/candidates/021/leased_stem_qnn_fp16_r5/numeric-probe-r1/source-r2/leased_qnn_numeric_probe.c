/* Standalone ARM64 numerical qualification only. No JNI, App registration, UI or action authority.
 * One supplied BOOTTIME deadline covers identity, load, open, every event and every dense.
 * Cleanup waits for real synchronous QNN returns; this executable promises no hard return bound.
 */
#define _GNU_SOURCE
#include "probe_runtime.h"
#include "probe_reference.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <sys/syscall.h>
#include <unistd.h>
typedef struct {
 LsqKernel original;LsqBank *bank;FILE *trace;unsigned case_index,event_index,call_index;
 uint64_t deadline,successful_calls,hardware_calls,positive_events,violations,phone_violations,completed;
 double maximum[4];int trace_ok,receipt_ok;
} Probe;
static const char *boolean(int b){return b?"true":"false";}
static void quoted(FILE *f,const char *s){fputc('"',f);for(const unsigned char *p=(const unsigned char *)s;*p;p++){if(*p=='"'||*p=='\\')fprintf(f,"\\%c",*p);else if(*p<32||*p>=127)fprintf(f,"\\u%04x",*p);else fputc(*p,f);}fputc('"',f);}
static void vector(FILE *f,const double *a,unsigned n){fputc('[',f);for(unsigned i=0;i<n;i++){if(i)fputc(',',f);if(isfinite(a[i]))fprintf(f,"%.17g",a[i]);else fputs("null",f);}fputc(']',f);}
static void state(FILE *f,const LsqState *s){fprintf(f,"{\"cursor\":%" PRId64 ",\"receipt\":%d,\"receipt_cursor\":%" PRId64 ",\"physical_time\":%.17g,\"values\":",s->cursor,s->receipt,s->receipt_cursor,s->physical_time);vector(f,s->values,316);fputc('}',f);}
static void dense_receipt(FILE *f,const LsqDenseReceipt *r){
 fprintf(f,"{\"slot\":%u,\"requested_profile\":%u,\"tensor_bits\":%u,\"math_bits\":%u,\"math_contract_documented\":%s,\"hardware_precision_observed\":%s,\"graph_nodes\":%u,\"graph_tensors\":%u,\"execute_rc\":%" PRIu64 ",\"profile_rc\":%" PRIu64 ",\"started_ns\":%" PRIu64 ",\"returned_ns\":%" PRIu64 ",\"admission_ns\":%" PRIu64 ",\"finished_ns\":%" PRIu64 ",\"profile_events\":%u,\"positive_3004_count\":%u,\"profile_complete\":%s,\"output_accepted\":%s,\"output_discarded\":%s,\"retired\":%s,\"deadline_expired_at_finished\":%s,\"hardware_execute_observed\":%s,\"output_elements\":%u,\"finite_output_elements\":%u,\"output_payload_finite\":%s,\"nested_times_summed\":false,\"positive_3004_us\":[",
 r->slot,r->requested_profile,r->tensor_bits,r->math_bits,boolean(r->math_contract_documented),boolean(r->hardware_precision_observed),r->graph_nodes,r->graph_tensors,r->execute_rc,r->profile_rc,r->started_ns,r->returned_ns,r->admission_ns,r->finished_ns,r->profile_events,r->positive_3004_count,boolean(r->profile_complete),boolean(r->output_accepted),boolean(r->output_discarded),boolean(r->retired),boolean(r->deadline_expired),boolean(r->hardware_execute_observed),r->output_elements,r->finite_output_elements,boolean(r->output_payload_finite));
 for(unsigned i=0;i<r->positive_3004_count;i++)fprintf(f,"%s%" PRIu64,i?",":"",r->positive_3004_us[i]);fputs("]}",f);
}
static int probe_current(void *opaque,uint64_t deadline){Probe *p=opaque;return p&&p->trace_ok&&p->receipt_ok&&deadline==p->deadline&&p->original.current(p->original.opaque,deadline);}
static int probe_dense(void *opaque,unsigned slot,const double *in,unsigned n,double *out,unsigned rows,uint64_t deadline){
 Probe *p=opaque;if(!p||deadline!=p->deadline||slot!=p->call_index||p->call_index>=11)return LSQ_IDENTITY;
 LsqDenseReceipt before;memset(&before,0,sizeof(before));const LsqDenseReceipt *old=lsq_bank_last_receipt(p->bank);if(old)before=*old;
 uint64_t entered=lpq_clock_ns();int rc=p->original.dense(p->original.opaque,slot,in,n,out,rows,deadline);
 uint64_t returned=lpq_clock_ns();const LsqDenseReceipt *last=lsq_bank_last_receipt(p->bank);
 int fresh=last&&(rc==LSQ_OK||memcmp(&before,last,sizeof(before)));
 fprintf(p->trace,"{\"kind\":\"dense\",\"case\":%u,\"event\":%u,\"call\":%u,\"deadline_ns\":%" PRIu64 ",\"wrapper_entered_ns\":%" PRIu64 ",\"wrapper_returned_ns\":%" PRIu64 ",\"code\":%d,\"input_f64_before_tensor_conversion\":",p->case_index,p->event_index,p->call_index,deadline,entered,returned,rc);
 vector(p->trace,in,n);fputs(",\"output_returned\":",p->trace);if(rc==LSQ_OK)vector(p->trace,out,rows);else fputs("null",p->trace);
 fprintf(p->trace,",\"fresh_raw_receipt\":%s,\"raw\":",boolean(fresh));if(fresh)dense_receipt(p->trace,last);else fputs("null",p->trace);fputs("}\n",p->trace);
 if(rc==LSQ_OK){
  p->successful_calls++;
  if(!fresh||last->slot!=slot||last->requested_profile!=(unsigned)p->original.precision||last->tensor_bits!=(p->original.precision==LSQ_HTP_F32_IO_F16_MATH?32u:16u)||last->graph_nodes!=1||last->graph_tensors!=4||!last->output_accepted||last->output_discarded||last->retired||last->output_elements!=rows||last->profile_rc||!last->output_payload_finite||last->finite_output_elements!=rows||last->execute_rc||!last->hardware_execute_observed||!last->profile_complete||!last->positive_3004_count||last->positive_3004_count>128||last->math_bits!=16||last->hardware_precision_observed||last->admission_ns>=deadline||last->started_ns<entered||last->returned_ns<last->started_ns||last->admission_ns<last->returned_ns||last->finished_ns<last->admission_ns||last->finished_ns>returned)p->receipt_ok=0;
  else{p->hardware_calls++;p->positive_events+=last->positive_3004_count;}
 }
 p->call_index++;if(ferror(p->trace))p->trace_ok=0;
 return rc?rc:(p->trace_ok&&p->receipt_ok?LSQ_OK:LSQ_PROFILE_REJECTED);
}
static void errors(Probe *p,unsigned group,const double *actual,const double *expected,unsigned n){
 for(unsigned i=0;i<n;i++){double e=fabs(actual[i]-expected[i]);if(e>p->maximum[group])p->maximum[group]=e;if(!isfinite(actual[i])||e>3e-5+3e-5*fabs(expected[i])){if(group==3)p->phone_violations++;else p->violations++;}}
}
static int run_trajectories(Probe *p,LpqReference *ref,const char *runtime,LsqPrecision precision){
 LsqKernel k={p,runtime,precision,probe_current,probe_dense};
 for(unsigned c=0;c<6;c++){
  LsqState parent;if(lsq_initial(runtime,precision,&parent)!=LSQ_OK)return LSQ_STATE_REJECTED;
  for(unsigned e=0;e<ref->counts[c];e++){
   if(!probe_current(p,p->deadline)||!lpq_reference_unchanged(ref))return LSQ_RETIRED_OR_DEADLINE;
   LpqEvent v;if(!lpq_reference_event(ref,c,e,&v))return LSQ_IDENTITY;
   p->case_index=c;p->event_index=e;p->call_index=0;
   fprintf(p->trace,"{\"kind\":\"event_input\",\"case\":%u,\"event\":%u,\"original_deadline_ns\":%" PRIu64 ",\"elapsed\":%.17g,\"input\":",c,e,p->deadline,v.elapsed);vector(p->trace,v.input,32);fputs(",\"parent\":",p->trace);state(p->trace,&parent);fputs("}\n",p->trace);
   if(ferror(p->trace)){p->trace_ok=0;return LSQ_ARGUMENT;}
   LsqResult result;memset(&result,0,sizeof(result));int rc=lsq_step(&k,v.input,&parent,v.elapsed,p->deadline,&result);
   uint64_t proposal_ns=lpq_clock_ns();
   int proposed=rc==LSQ_OK&&proposal_ns&&proposal_ns<p->deadline&&probe_current(p,p->deadline)&&result.dense_calls==11&&p->call_index==11;
   if(!rc&&!proposed)rc=LSQ_RETIRED_OR_DEADLINE;
   fprintf(p->trace,"{\"kind\":\"event_result\",\"case\":%u,\"event\":%u,\"code\":%d,\"proposal_guard_ns\":%" PRIu64 ",\"numerical_proposal_accepted\":%s,\"business_state_committed\":false",c,e,rc,proposal_ns,boolean(proposed));
   if(proposed){
    fputs(",\"proposed_state\":",p->trace);state(p->trace,&result.state);fputs(",\"features\":",p->trace);vector(p->trace,result.features,71);fputs(",\"original_output\":",p->trace);vector(p->trace,result.original_output,28);fputs(",\"phone_output\":",p->trace);vector(p->trace,result.phone_output,28);
    errors(p,0,result.state.values,v.state,316);errors(p,1,result.features,v.features,71);errors(p,2,result.original_output,v.original,28);errors(p,3,result.phone_output,v.phone,28);
    int exact=result.state.cursor==v.cursor&&result.state.receipt==v.receipt&&result.state.receipt_cursor==v.receipt_cursor&&result.state.physical_time==v.physical;
    if(!exact)p->violations++;fprintf(p->trace,",\"exact_cursor_clock_receipt\":%s",boolean(exact));
   }
   fputs("}\n",p->trace);if(ferror(p->trace)){p->trace_ok=0;return LSQ_ARGUMENT;}
   if(rc)return rc;
   /* Numerical recurrence only. No HIA/business ledger or action adoption exists here. */
   if(!probe_current(p,p->deadline))return LSQ_RETIRED_OR_DEADLINE;
   parent=result.state;p->completed++;
  }
 }
 return LSQ_OK;
}
static int decimal_u64(const char *s,uint64_t *v){if(!s||!*s||strlen(s)>20)return 0;uint64_t n=0;for(const char *p=s;*p;p++){if(*p<'0'||*p>'9'||n>(UINT64_MAX-(unsigned)(*p-'0'))/10)return 0;n=n*10+(unsigned)(*p-'0');}*v=n;return n!=0;}
static FILE *new_file(int dir,const char *name){int fd=openat(dir,name,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);if(fd<0)return NULL;FILE *f=fdopen(fd,"w");if(!f)close(fd);return f;}
static int finish_file(FILE *f){if(!f)return 0;int ok=!ferror(f)&&fflush(f)==0&&fsync(fileno(f))==0;if(fclose(f))ok=0;return ok;}
static int identity_text(const char *path,char *out,size_t cap){FILE *f=fopen(path,"rb");if(!f)return 0;size_t n=fread(out,1,cap-1,f);int ok=!ferror(f)&&feof(f);fclose(f);while(n&&(out[n-1]=='\n'||out[n-1]=='\r'||out[n-1]==0))n--;out[n]=0;return ok&&n>0;}
static uint64_t start_ticks(void){char text[4096];if(!identity_text("/proc/self/stat",text,sizeof(text)))return 0;char *p=strrchr(text,')');if(!p||p[1]!=' ')return 0;p+=2;for(unsigned i=0;i<19;i++){p=strchr(p,' ');if(!p)return 0;p++;}char *q=strchr(p,' ');if(q)*q=0;uint64_t n=0;return decimal_u64(p,&n)?n:0;}
static int make_output(const char *p){if(!p||p[0]!='/'||strlen(p)>=LPQ_PATH)return -1;if(mkdir(p,0700))return -1;char resolved[LPQ_PATH];if(!realpath(p,resolved)||strcmp(p,resolved))return -1;int fd=open(p,O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);struct stat s;if(fd<0||fstat(fd,&s)||s.st_uid!=getuid()||(s.st_mode&0777)!=0700){if(fd>=0)close(fd);return -1;}return fd;}
static void failure_json(FILE *f,const LsqFailure *x){
 fprintf(f,"{\"recorded\":%s,\"code\":%d,\"stage\":",boolean(x->recorded),x->code);quoted(f,x->stage);fprintf(f,",\"slot\":%u,\"qnn_rc_present\":%s,\"qnn_rc\":%" PRIu64 ",\"cleanup_failure_recorded\":%s,\"cleanup_stage\":",x->slot,boolean(x->qnn_rc_present),x->qnn_rc,boolean(x->cleanup_failure_recorded));quoted(f,x->cleanup_stage);fprintf(f,",\"cleanup_qnn_rc\":%" PRIu64 "}",x->cleanup_qnn_rc);
}
int main(int argc,char **argv){
 const char *keys[9]={"--profile","--native-dir","--dsp-dir","--fixture","--phone-reference","--deadline-boottime-ns","--nonce","--self-sha256","--output-dir"};
 const char *v[9]={0};
 if(argc!=19){fputs("Exactly nine named argument pairs are required.\n",stderr);return 64;}
 for(int i=1;i<argc;i+=2){unsigned k=0;for(;k<9;k++)if(!strcmp(argv[i],keys[k]))break;if(k==9||v[k])return 64;v[k]=argv[i+1];}
 for(unsigned i=0;i<9;i++)if(!v[i])return 64;
 LsqPrecision precision;
 if(!strcmp(v[0],"FP32_IO_FP16_MATH"))precision=LSQ_HTP_F32_IO_F16_MATH;
 else if(!strcmp(v[0],"FP16_IO_FP16_MATH"))precision=LSQ_HTP_F16_IO_F16_MATH;
 else{fputs("UNSUPPORTED_PRECISION: QNN 2.37 HTP FP32 math is not supported.\n",stderr);return 65;}
 uint64_t deadline=0,started=lpq_clock_ns();
 if(!decimal_u64(v[5],&deadline)||!started||deadline<=started||deadline-started>UINT64_C(600000000000)||!lpq_hex(v[6],32)||!lpq_hex(v[7],64)||getuid()!=geteuid())return 64;
 int dir=make_output(v[8]);if(dir<0)return 73;
 FILE *open_receipt=new_file(dir,"OPEN.json");FILE *trace=new_file(dir,"TRAJECTORY.jsonl");
 if(!open_receipt||!trace){if(open_receipt)finish_file(open_receipt);if(trace)finish_file(trace);close(dir);return 74;}
 static char trace_buffer[65536];setvbuf(trace,trace_buffer,_IOFBF,sizeof(trace_buffer));
 LpqRuntime runtime;lpq_runtime_init(&runtime);LpqReference reference;lpq_reference_init(&reference);
 LpqFile self;lpq_file_init(&self);LsqControl control;memset(&control,0,sizeof(control));int control_live=0;
 LsqBank *bank=NULL;LsqFailure bank_failure;memset(&bank_failure,0,sizeof(bank_failure));Probe probe;memset(&probe,0,sizeof(probe));probe.trace=trace;probe.trace_ok=1;probe.receipt_ok=1;probe.deadline=deadline;
 int code=LSQ_ARGUMENT,opened=0,ran=0,bank_close_code=0,bank_destroy_code=0,control_close_code=0,bank_clean=1,trace_complete=0,artifacts_current=0;
 const char *failure_stage="identity";char actual_self[LPQ_PATH],boot[128]={0},selinux[256]={0},core[65]={0};uint64_t ticks=start_ticks();struct stat proc;
 if(!realpath(argv[0],actual_self)||!lpq_file_open(&self,actual_self,0,v[7])||stat("/proc/self/exe",&proc)||proc.st_dev!=self.st.st_dev||proc.st_ino!=self.st.st_ino||!identity_text("/proc/sys/kernel/random/boot_id",boot,sizeof(boot))||strlen(boot)!=36||!ticks)goto cleanup;
 (void)identity_text("/proc/self/attr/current",selinux,sizeof(selinux));
 for(unsigned i=0;i<36;i++)if(!((boot[i]>='0'&&boot[i]<='9')||(boot[i]>='a'&&boot[i]<='f')||((i==8||i==13||i==18||i==23)&&boot[i]=='-')))goto cleanup;
 if(lpq_clock_ns()>=deadline){code=LSQ_RETIRED_OR_DEADLINE;failure_stage="identity_deadline";goto cleanup;}
 failure_stage="reference_identity";
 if(!lpq_reference_open(&reference,v[3],v[4]))goto cleanup;
 if(lpq_clock_ns()>=deadline){code=LSQ_RETIRED_OR_DEADLINE;failure_stage="reference_deadline";goto cleanup;}
 char binding[2048];int length=snprintf(binding,sizeof(binding),"hepta.leased-qnn.standalone.v1\n%s\n%s\n%s\n%s\n%s\n%u\n%s\n%" PRIu64 "\n%u\n%u\n%u\n%" PRIu64 "\n%s\n",v[7],LSQ_MODEL_SHA,LSQ_PHONE_HEAD_SHA,LPQ_FIXTURE_SHA,LPQ_PHONE_REFERENCE_SHA,(unsigned)precision,v[6],deadline,(unsigned)getuid(),(unsigned)getpid(),(unsigned)syscall(SYS_gettid),ticks,boot);
 if(length<0||(size_t)length>=sizeof(binding))goto cleanup;
 LpqSha256 hash;lpq_sha_init(&hash);lpq_sha_update(&hash,binding,(size_t)length);for(unsigned i=0;i<6;i++)lpq_sha_update(&hash,lpq_sdk_hashes[i],64);lpq_sha_final(&hash,core);
 failure_stage="runtime_open";
 if(!lpq_runtime_open(&runtime,v[1],v[2],deadline)){code=LSQ_QNN_FAILURE;goto cleanup;}
 failure_stage="control_init";code=lsq_control_init(&control,core,deadline);if(code)goto cleanup;control_live=1;
 failure_stage="bank_open";code=lsq_bank_open(runtime.provider,runtime.backend,runtime.device,&control,precision,deadline,&bank);if(code)goto cleanup;
 if(!lpq_runtime_current(&runtime)||!lpq_file_unchanged(&self)||!lpq_reference_unchanged(&reference)){code=LSQ_IDENTITY;failure_stage="open_return_identity";goto cleanup;}
 opened=1;probe.bank=bank;probe.original=lsq_bank_kernel(bank);if(!probe.original.current||!probe.original.dense){code=LSQ_ARGUMENT;failure_stage="kernel_missing";goto cleanup;}
 fprintf(open_receipt,"{\"schema\":\"hepta.leased-qnn.numeric-open.v1\",\"passed\":true,\"execution_context\":\"standalone_native_numeric_only\",\"ordinary_app_admission\":false,\"uid\":%u,\"pid\":%u,\"tid\":%u,\"start_ticks\":%" PRIu64 ",\"boot_id\":",(unsigned)getuid(),(unsigned)getpid(),(unsigned)syscall(SYS_gettid),ticks);quoted(open_receipt,boot);fputs(",\"selinux\":",open_receipt);quoted(open_receipt,selinux);fputs(",\"runtime_core\":",open_receipt);quoted(open_receipt,core);fputs(",\"nonce\":",open_receipt);quoted(open_receipt,v[6]);
 fprintf(open_receipt,",\"original_deadline_ns\":%" PRIu64 ",\"requested_profile\":%u,\"tensor_bits\":%u,\"math_bits\":16,\"hardware_precision_observed\":false,\"provider\":\"HTP_QTI_AISW\",\"backend_id\":6,\"sdk_build\":\"v2.37.0.250724175447_124859\",\"core_api\":\"2.27.0\",\"backend_api\":\"5.37.0\",\"system_api\":\"1.4.0\",\"graphs\":%u,\"no_cpu_dense_fallback\":true,\"business_state_committed\":false}\n",deadline,(unsigned)precision,precision==LSQ_HTP_F32_IO_F16_MATH?32:16,lsq_bank_graph_count(bank));
 if(!finish_file(open_receipt)){open_receipt=NULL;code=LSQ_ARGUMENT;failure_stage="open_receipt_write";goto cleanup;}open_receipt=NULL;
 failure_stage="numeric_trajectories";ran=1;code=run_trajectories(&probe,&reference,core,precision);
 if(code==LSQ_OK){failure_stage="numeric_return_identity";if(!lpq_runtime_current(&runtime)||!lpq_file_unchanged(&self)||!lpq_reference_unchanged(&reference))code=LSQ_IDENTITY;else{artifacts_current=1;failure_stage="";}}
cleanup:
 if(open_receipt){fprintf(open_receipt,"{\"schema\":\"hepta.leased-qnn.numeric-open.v1\",\"passed\":false,\"code\":%d,\"stage\":",code);quoted(open_receipt,failure_stage);fputs(",\"loader_stage\":",open_receipt);quoted(open_receipt,runtime.stage);fprintf(open_receipt,",\"qnn_rc_present\":%s,\"qnn_rc\":%" PRIu64 ",\"ordinary_app_admission\":false}\n",boolean(runtime.rc_present),runtime.last_rc);if(!finish_file(open_receipt))probe.trace_ok=0;open_receipt=NULL;}
 trace_complete=finish_file(trace);trace=NULL;if(!trace_complete)probe.trace_ok=0;
 uint64_t cleanup_started=lpq_clock_ns();
 if(control_live)lsq_control_retire(&control);
 if(bank){bank_close_code=lsq_bank_close(bank);bank_clean=lsq_bank_cleanup_known(bank);(void)lsq_bank_failure(bank,&bank_failure);if(bank_clean){bank_destroy_code=lsq_bank_destroy(bank);if(!bank_destroy_code)bank=NULL;}else bank_destroy_code=LSQ_CLEANUP_PENDING;}
 if(bank_clean&&bank_destroy_code==0&&control_live){control_close_code=lsq_control_destroy(&control);if(!control_close_code)control_live=0;}
 int runtime_clean=bank_clean&&bank_destroy_code==0&&control_close_code==0?lpq_runtime_close(&runtime):0;
 int cleanup_known=bank_clean&&bank_destroy_code==0&&!control_live&&runtime_clean;
 uint64_t finished=lpq_clock_ns();
 int numerical_passed=opened&&ran&&code==LSQ_OK&&probe.completed==1344&&probe.successful_calls==14784&&probe.hardware_calls==14784&&probe.receipt_ok&&probe.trace_ok&&!probe.violations&&!probe.phone_violations&&artifacts_current;
 int passed=numerical_passed&&cleanup_known&&finished&&finished<deadline;
 if(code==LSQ_OK&&!numerical_passed&&!failure_stage[0])failure_stage="numeric_tolerance_or_trace";
 FILE *result=new_file(dir,"RESULT.json");
 if(!result){lpq_reference_close(&reference);lpq_file_close(&self);close(dir);return 74;}
 fprintf(result,"{\"schema\":\"hepta.leased-qnn.numeric-result.v1\",\"passed\":%s,\"numerical_gate_passed\":%s,\"code\":%d,\"failure_stage\":",boolean(passed),boolean(numerical_passed),code);quoted(result,failure_stage);fputs(",\"loader_failure_stage\":",result);quoted(result,runtime.stage);fprintf(result,",\"loader_qnn_rc_present\":%s,\"loader_qnn_rc\":%" PRIu64 ",\"runtime_core\":",boolean(runtime.rc_present),runtime.last_rc);quoted(result,core);
 fputs(",\"nonce\":",result);quoted(result,v[6]);fputs(",\"self_sha256\":",result);quoted(result,v[7]);
 fprintf(result,",\"uid\":%u,\"pid\":%u,\"tid\":%u,\"start_ticks\":%" PRIu64 ",\"original_deadline_ns\":%" PRIu64 ",\"started_ns\":%" PRIu64 ",\"cleanup_started_ns\":%" PRIu64 ",\"result_gate_ns\":%" PRIu64 ",\"deadline_expired_at_result_gate\":%s,\"requested_profile\":%u,\"tensor_bits\":%u,\"math_bits\":16,\"hardware_precision_observed\":false,\"events_completed\":%" PRIu64 ",\"dense_calls_succeeded\":%" PRIu64 ",\"hardware_execute_receipts\":%" PRIu64 ",\"positive_3004_events\":%" PRIu64 ",\"original_fixture_scalars\":%" PRIu64 ",\"phone_scalars\":%" PRIu64 ",\"violations\":%" PRIu64 ",\"phone_violations\":%" PRIu64 ",\"atol\":3e-5,\"rtol\":3e-5,\"max_abs_errors\":",
 (unsigned)getuid(),(unsigned)getpid(),(unsigned)syscall(SYS_gettid),ticks,deadline,started,cleanup_started,finished,boolean(!finished||finished>=deadline),(unsigned)precision,precision==LSQ_HTP_F32_IO_F16_MATH?32:16,probe.completed,probe.successful_calls,probe.hardware_calls,probe.positive_events,probe.completed*415,probe.completed*28,probe.violations,probe.phone_violations);vector(result,probe.maximum,4);
 fprintf(result,",\"trace_complete\":%s,\"artifacts_verified_at_numeric_return\":%s,\"bank_failure\":",boolean(trace_complete),boolean(artifacts_current));failure_json(result,&bank_failure);
 fprintf(result,",\"bank_close_code\":%d,\"bank_destroy_code\":%d,\"control_close_code\":%d,\"bank_cleanup_known\":%s,\"runtime_cleanup_known\":%s,\"cleanup_known\":%s,\"runtime_cleanup_stage\":",bank_close_code,bank_destroy_code,control_close_code,boolean(bank_clean),boolean(runtime_clean),boolean(cleanup_known));quoted(result,runtime.cleanup_stage);
 fprintf(result,",\"runtime_cleanup_rc_present\":%s,\"runtime_cleanup_rc\":%" PRIu64 ",\"model_sha256\":\"%s\",\"phone_head_sha256\":\"%s\",\"fixture_sha256\":\"%s\",\"phone_reference_sha256\":\"%s\",\"execution_context\":\"standalone_native_numeric_only\",\"app_or_ui_input\":false,\"ordinary_app_admission\":false,\"business_state_committed\":false,\"cpu_dense_fallback\":false,\"hard_abort_claimed\":false,\"hard_return_bound_claimed\":false,\"hardware_fp32_math_claimed\":false,\"process_exit_evidence_required\":true}\n",boolean(runtime.cleanup_rc_present),runtime.cleanup_rc,LSQ_MODEL_SHA,LSQ_PHONE_HEAD_SHA,LPQ_FIXTURE_SHA,LPQ_PHONE_REFERENCE_SHA);
 int report_written=finish_file(result)&&fsync(dir)==0;close(dir);lpq_reference_close(&reference);lpq_file_close(&self);
 /* Unreleased QNN objects stay owned until process termination, never reported as cleanup-known. */
 return report_written&&passed?0:2;
}
