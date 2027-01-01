/* Isolated numerical-process loader; no App admission, signal-abort claim, or CPU backend. */
#define _GNU_SOURCE
#include "grouped_runtime.h"
#include "htpa_scope.h"
#include "QnnSdkBuildId.h"
#include "grouped_package_pins.h"
#include <dlfcn.h>
#include <link.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <inttypes.h>
#ifdef __ANDROID__
#include <android/dlext.h>
#endif
const char *const hgqp_sdk_names[8]={"libQnnSystem.so","libQnnHtpPrepare.so","libQnnHtpV79Stub.so","libQnnHtp.so","libQnnHtpV79.so","libQnnHtpV79Skel.so","libHeptaGroupedFp32Prepare.so","libHeptaGroupedFp32Htp.so"};
const char *const hgqp_sdk_hashes[8]={
"57ee2bb5c0042a5bb212e79ab185915b3eba07d469ab09725529210b4a11b84b",
"c4535509766ec0e47969a41541d8301907de734529b620381a7d49fa562383db",
"e1f604549d645b3c71280a8bed83a71796bc5928013839a837023ddd695c83ce",
"976c165553748118106773ac3db94f896806c39f49577eb8c95d70c2352bdcb7",
"df08dd31e5cb9d257d8afcf9ff3b542cf93bf0e05a16262f37e893bbb110a9d8",
"73ef9a1740e89e6abb858bee54b19f0d6c2a1f26a64399a14d51609d94ed8bc1",HEPTA_GROUPED_PREPARE_SHA,HEPTA_GROUPED_DSP_SHA};
const uint64_t hgqp_sdk_bytes[8]={2549880,69147960,713912,2465168,12455388,9452344,HEPTA_GROUPED_PREPARE_BYTES,HEPTA_GROUPED_DSP_BYTES};
typedef Qnn_ErrorHandle_t (*ProvidersFn)(const QnnInterface_t ***,uint32_t *);
typedef Qnn_ErrorHandle_t (*SystemProvidersFn)(const QnnSystemInterface_t ***,uint32_t *);
static int fail(HgqpRuntime *r,const char *stage,int has,uint64_t rc){if(!r->stage[0]){snprintf(r->stage,sizeof(r->stage),"%s",stage);r->rc_present=has;r->last_rc=rc;}return 0;}
static int checked(HgqpRuntime *r,const char *stage,Qnn_ErrorHandle_t rc){return rc==QNN_SUCCESS?1:fail(r,stage,1,rc);}
static int timely(const HgqpRuntime *r){
 uint64_t n=lpq_clock_ns(),d=htpa_scope_deadline();
 return n&&n<r->deadline_ns&&d&&d<=r->deadline_ns&&htpa_scope_current(d)&&
  (!r->opening||(d==r->open_deadline_ns&&htpa_scope_monotonic_deadline()==r->open_monotonic_ns));
}
static int directory(const char *p,char out[LPQ_PATH]){struct stat s;if(!p||p[0]!='/'||strlen(p)>=LPQ_PATH||strchr(p,';')||strchr(p,':')||!realpath(p,out)||strcmp(p,out)||lstat(p,&s)||!S_ISDIR(s.st_mode)||(s.st_mode&0022))return 0;return 1;}
void hgqp_runtime_init(HgqpRuntime *r){memset(r,0,sizeof(*r));for(unsigned i=0;i<8;i++)lpq_file_init(&r->files[i]);}
int hgqp_runtime_current(const HgqpRuntime *r){if(!r||!r->provider||!r->backend||!r->device||!timely(r))return 0;for(unsigned i=0;i<8;i++)if(!lpq_file_unchanged(&r->files[i]))return 0;return 1;}
static void logger(const char *fmt,QnnLog_Level_t level,uint64_t stamp,va_list args){char b[1536];vsnprintf(b,sizeof(b),fmt,args);fprintf(stderr,"leased-qnn level=%u time=%" PRIu64 " %s\n",(unsigned)level,stamp,b);}
typedef struct{HgqpRuntime *r;unsigned count[4];int mismatch;} Loaded;
static int visit(struct dl_phdr_info *i,size_t bytes,void *opaque){(void)bytes;Loaded *c=opaque;if(!i->dlpi_name||!*i->dlpi_name)return 0;const char *p=strrchr(i->dlpi_name,'/');p=p?p+1:i->dlpi_name;for(unsigned k=0;k<4;k++)if(!strcmp(p,hgqp_sdk_names[k])){char actual[LPQ_PATH];c->count[k]++;if(!realpath(i->dlpi_name,actual)||strcmp(actual,c->r->files[k].path))c->mismatch=1;}return 0;}
static int origin(void *symbol,const LpqFile *f){Dl_info d;char p[LPQ_PATH];memset(&d,0,sizeof(d));return symbol&&dladdr(symbol,&d)&&d.dli_fname&&realpath(d.dli_fname,p)&&!strcmp(p,f->path)&&lpq_file_unchanged(f);}
int hgqp_runtime_open(HgqpRuntime *r,const char *native_dir,const char *dsp_dir,uint64_t deadline,uint64_t open_deadline,uint64_t open_monotonic){
 if(!r||r->deadline_ns||!deadline||!open_deadline||!open_monotonic||open_deadline>deadline||
    htpa_scope_deadline()!=open_deadline||htpa_scope_monotonic_deadline()!=open_monotonic)return 0;
 /* Immutable task lifetime and original open operation are stored before any load. */
 r->deadline_ns=deadline;r->open_deadline_ns=open_deadline;r->open_monotonic_ns=open_monotonic;r->opening=1;
 if(!timely(r))return fail(r,"original_deadline_expired",0,0);
 if(!directory(native_dir,r->native_dir)||!directory(dsp_dir,r->dsp_dir))return fail(r,"runtime_directory_identity",0,0);
 for(unsigned i=0;i<8;i++){char p[LPQ_PATH];int n=snprintf(p,sizeof(p),"%s/%s",(i<4||i==6)?r->native_dir:r->dsp_dir,hgqp_sdk_names[i]);if(!timely(r))return fail(r,"artifact_verification_deadline",0,0);if(n<0||(size_t)n>=sizeof(p)||!lpq_file_open(&r->files[i],p,hgqp_sdk_bytes[i],hgqp_sdk_hashes[i]))return fail(r,"sdk_artifact_identity",0,0);}
 if(!timely(r))return fail(r,"artifact_verification_deadline",0,0);
 const char *old=getenv("ADSP_LIBRARY_PATH");r->previous_present=old!=NULL;if(old){if(strlen(old)>=sizeof(r->previous))return fail(r,"environment_too_long",0,0);strcpy(r->previous,old);}
 int n=snprintf(r->leased,sizeof(r->leased),"%s;/vendor/lib/rfsa/adsp",r->dsp_dir);
 if(n<0||(size_t)n>=sizeof(r->leased)||setenv("ADSP_LIBRARY_PATH",r->leased,1))return fail(r,"environment_acquire",0,0);
 r->environment_held=1;
 for(unsigned i=0;i<4;i++){
  if(!timely(r))return fail(r,"library_load_deadline",0,0);
#ifdef __ANDROID__
  android_dlextinfo x;memset(&x,0,sizeof(x));x.flags=ANDROID_DLEXT_USE_LIBRARY_FD;x.library_fd=r->files[i].fd;
  r->libraries[i]=android_dlopen_ext(r->files[i].path,RTLD_NOW|RTLD_LOCAL,&x);
#else
  /* HOST builds are compile/test only; this exact Android runtime is never substituted. */
  return fail(r,"android_runtime_required",0,0);
#endif
  if(!r->libraries[i]){const char *e=dlerror();fprintf(stderr,"leased-qnn load %s: %s\n",hgqp_sdk_names[i],e?e:"unknown");return fail(r,"sdk_library_load",0,0);}
  if(!lpq_file_unchanged(&r->files[i]))return fail(r,"library_changed_during_load",0,0);
 }
 Loaded c;memset(&c,0,sizeof(c));c.r=r;dl_iterate_phdr(visit,&c);if(c.mismatch)return fail(r,"loaded_library_origin",0,0);
 for(unsigned i=0;i<4;i++)if(c.count[i]!=1)return fail(r,"loaded_library_count",0,0);
 if(!timely(r))return fail(r,"provider_deadline",0,0);
 void *symbol=dlsym(r->libraries[0],"QnnSystemInterface_getProviders");SystemProvidersFn systems=NULL;memcpy(&systems,&symbol,sizeof(systems));
 if(!origin(symbol,&r->files[0]))return fail(r,"system_symbol_origin",0,0);
 const QnnSystemInterface_t **ss=NULL;uint32_t ns=0;
 if(!systems||!checked(r,"system_providers",systems(&ss,&ns))||!ss||ns>32||!ns)return fail(r,"system_provider_rejected",0,0);
 unsigned matches=0;for(uint32_t i=0;i<ns;i++)if(ss[i]&&ss[i]->systemApiVersion.major==1&&ss[i]->systemApiVersion.minor==4&&ss[i]->systemApiVersion.patch==0)matches++;
 if(matches!=1)return fail(r,"system_api_version",0,0);
 symbol=dlsym(r->libraries[3],"QnnInterface_getProviders");ProvidersFn providers=NULL;memcpy(&providers,&symbol,sizeof(providers));
 if(!origin(symbol,&r->files[3]))return fail(r,"htp_symbol_origin",0,0);
 const QnnInterface_t **pp=NULL;uint32_t np=0;
 if(!timely(r))return fail(r,"provider_deadline",0,0);
 if(!providers||!checked(r,"htp_providers",providers(&pp,&np))||!pp||!np||np>32)return fail(r,"htp_provider_rejected",0,0);
 matches=0;for(uint32_t i=0;i<np;i++)if(pp[i]){
  const QnnInterface_t *p=pp[i];Qnn_Version_t a=p->apiVersion.coreApiVersion,b=p->apiVersion.backendApiVersion;
  if(p->backendId==6&&p->providerName&&strnlen(p->providerName,64)==12&&!strcmp(p->providerName,"HTP_QTI_AISW")&&a.major==2&&a.minor==27&&a.patch==0&&b.major==5&&b.minor==37&&b.patch==0){r->provider=p;matches++;}
 }
 if(matches!=1)return fail(r,"htp_exact_provider_version",0,0);
 r->api=r->provider->QNN_INTERFACE_VER_NAME;
 if(!r->api.backendGetBuildId||!r->api.logCreate||!r->api.logFree||!r->api.backendRegisterOpPackage||!r->api.backendCreate||!r->api.backendFree||!r->api.deviceCreate||!r->api.deviceFree)return fail(r,"loader_api_incomplete",0,0);
 const char *build=NULL;
 if(!timely(r))return fail(r,"build_id_deadline",0,0);
 if(!checked(r,"backend_build_id",r->api.backendGetBuildId(&build))||!build||strcmp(build,"v2.37.0.250724175447_124859"))return fail(r,"exact_sdk_build_id",0,0);
 if(!timely(r))return fail(r,"log_create_deadline",0,0);
 if(!checked(r,"log_create",r->api.logCreate(logger,QNN_LOG_LEVEL_INFO,&r->log))||!r->log)return fail(r,"log_handle_missing",0,0);
 if(!timely(r))return fail(r,"backend_create_deadline",0,0);
 if(!checked(r,"backend_create",r->api.backendCreate(r->log,NULL,&r->backend))||!r->backend)return fail(r,"backend_handle_missing",0,0);
 if(!timely(r))return fail(r,"prepare_package_register_deadline",0,0);
 if(!checked(r,"prepare_package_register",r->api.backendRegisterOpPackage(r->backend,r->files[6].path,"heptaGroupedFp32InterfaceProvider","CPU")))return 0;
 if(!timely(r)||!lpq_file_unchanged(&r->files[6]))return fail(r,"prepare_package_return_guard",0,0);
 if(!checked(r,"htp_package_register",r->api.backendRegisterOpPackage(r->backend,r->files[7].path,"heptaGroupedFp32InterfaceProvider","HTP")))return 0;
 if(!timely(r)||!lpq_file_unchanged(&r->files[7]))return fail(r,"htp_package_return_guard",0,0);
 if(!timely(r))return fail(r,"device_create_deadline",0,0);
 if(!checked(r,"device_create",r->api.deviceCreate(r->log,NULL,&r->device))||!r->device)return fail(r,"device_handle_missing",0,0);
 if(!hgqp_runtime_current(r))return fail(r,"runtime_return_guard",0,0);
 r->opening=0;return 1;
}
static int clean(HgqpRuntime *r,const char *stage,Qnn_ErrorHandle_t rc){if(rc==QNN_SUCCESS)return 1;if(!r->cleanup_stage[0]){snprintf(r->cleanup_stage,sizeof(r->cleanup_stage),"%s",stage);r->cleanup_rc=rc;r->cleanup_rc_present=1;}return 0;}
int hgqp_runtime_close(HgqpRuntime *r){
 if(!r)return 0;r->cleanup_known=0;
 /* The caller first proves its bank/context has really drained and closed. */
 if(r->device){if(!r->api.deviceFree||!clean(r,"device_free",r->api.deviceFree(r->device)))return 0;r->device=NULL;}
 if(r->backend){if(!r->api.backendFree||!clean(r,"backend_free",r->api.backendFree(r->backend)))return 0;r->backend=NULL;}
 if(r->log){if(!r->api.logFree||!clean(r,"log_free",r->api.logFree(r->log)))return 0;r->log=NULL;}
 for(int i=3;i>=0;i--)if(r->libraries[i]){if(dlclose(r->libraries[i])){snprintf(r->cleanup_stage,sizeof(r->cleanup_stage),"library_close");return 0;}r->libraries[i]=NULL;}
 if(r->environment_held){const char *v=getenv("ADSP_LIBRARY_PATH");if(!v||strcmp(v,r->leased)){snprintf(r->cleanup_stage,sizeof(r->cleanup_stage),"environment_identity_changed");return 0;}if(r->previous_present?setenv("ADSP_LIBRARY_PATH",r->previous,1):unsetenv("ADSP_LIBRARY_PATH")){snprintf(r->cleanup_stage,sizeof(r->cleanup_stage),"environment_restore");return 0;}r->environment_held=0;}
 for(unsigned i=0;i<8;i++)lpq_file_close(&r->files[i]);r->cleanup_known=1;return 1;
}
