/* Strict same-release loading, original graph, and bounded hardware profile. */
#ifndef HEPTA_QNN_BACKEND_H
#define HEPTA_QNN_BACKEND_H
#include <link.h>
#include <sys/stat.h>
typedef Qnn_ErrorHandle_t (*ProvidersFn)(const QnnInterface_t ***,uint32_t *);
typedef Qnn_ErrorHandle_t (*SystemProvidersFn)(const QnnSystemInterface_t ***,uint32_t *);
typedef struct { Json json;uint64_t ids[2048],accelerator[2048];unsigned count,positive;int complete; } ProfileEvidence;
static int profile_visit(NativeHandle *h,ProfileEvidence *p,QnnProfile_EventId_t id,unsigned depth) {
  if(depth>8||p->count>=2048)return 0;
  for(unsigned i=0;i<p->count;i++)if(p->ids[i]==(uint64_t)id)return 0;
  QnnProfile_EventData_t d=QNN_PROFILE_EVENT_DATA_INIT;
  if(h->api.profileGetEventData(id,&d)!=QNN_SUCCESS)return 0;
  if(d.identifier&&strnlen(d.identifier,2049)>2048)return 0;
  if(p->count)jp(&p->json,",");p->ids[p->count++]=(uint64_t)id;
  jp(&p->json,"{\"id\":%" PRIu64 ",\"type\":%u,\"unit\":%u,\"value\":%" PRIu64 ",\"depth\":%u,\"identifier\":",
     (uint64_t)id,d.type,d.unit,(uint64_t)d.value,depth);js(&p->json,d.identifier);jp(&p->json,"}");
  if(d.type==QNN_HTP_PROFILE_EVENTTYPE_GRAPH_EXECUTE_ACCEL_TIME_MICROSEC&&
     d.unit==QNN_PROFILE_EVENTUNIT_MICROSEC&&d.value>0)p->accelerator[p->positive++]=d.value;
  const QnnProfile_EventId_t *children=NULL;uint32_t count=0;
  if(h->api.profileGetSubEvents(id,&children,&count)!=QNN_SUCCESS||
     (count&&!children)||count>2048-p->count)return 0;
  for(uint32_t i=0;i<count;i++)if(!profile_visit(h,p,children[i],depth+1))return 0;
  return p->json.ok;
}
static int collect_profile(NativeHandle *h,ProfileEvidence *p,int require_accelerator) {
  if(!json_init(&p->json)){set_error(h,"EVIDENCE_ALLOCATION_FAILED","profile_json",0);return 0;}
  jp(&p->json,"{\"events\":[");
  const QnnProfile_EventId_t *events=NULL;uint32_t count=0;int ok=1;
  if(h->api.profileGetEvents(h->profile,&events,&count)!=QNN_SUCCESS||
     count>2048||(count&&!events)){ok=0;}
  if(ok)for(uint32_t i=0;i<count;i++)if(!profile_visit(h,p,events[i],0)){ok=0;break;}
  p->complete=ok&&p->json.ok;
  jp(&p->json,"],\"complete\":%s,\"event_count\":%u,\"positive_3004_count\":%u,"
              "\"nested_times_summed\":false,\"accelerator_us\":[",jb(p->complete),p->count,p->positive);
  for(unsigned i=0;i<p->positive;i++)jp(&p->json,"%s%" PRIu64,i?",":"",p->accelerator[i]);
  jp(&p->json,"]}");
  ok=p->complete&&p->json.ok&&(!require_accelerator||p->positive>0);
  if(!ok)set_error(h,"HARDWARE_PROFILE_REJECTED","profile_capture",0);return ok;
}
static void append_profile(Json *j,const ProfileEvidence *p) {
  if(p->json.data&&p->json.ok)jp(j,"%s",p->json.data);
  else jp(j,"{\"events\":[],\"complete\":false,\"event_count\":0,\"positive_3004_count\":0,\"accelerator_us\":[]}");
}
static int qnn_check(NativeHandle *h,const char *stage,Qnn_ErrorHandle_t rc) {
  if(rc==QNN_SUCCESS)return 1;set_error(h,"QNN_API_FAILED",stage,(uint64_t)rc);return 0;
}
static int free_profile(NativeHandle *h) {
  if(!h->profile)return 1;
  Qnn_ErrorHandle_t rc=h->api.profileFree(h->profile);
  if(!qnn_check(h,"profile_free",rc))return 0;h->profile=NULL;return 1;
}
static void qnn_logger(const char *fmt,QnnLog_Level_t level,uint64_t stamp,va_list args) {
  char line[1536];(void)vsnprintf(line,sizeof(line),fmt,args);
  fprintf(stderr,"hepta-qnn-app level=%u time=%" PRIu64 " %s\n",(unsigned)level,stamp,line);
}
static const char *const library_names[4]={"libQnnSystem.so","libQnnHtpPrepare.so","libQnnHtpV79Stub.so","libQnnHtp.so"};
typedef struct {NativeHandle *h;unsigned counts[4];int wrong;} LoadedCheck;
static int loaded_callback(struct dl_phdr_info *info,size_t size,void *arg) {
  (void)size;LoadedCheck *c=(LoadedCheck *)arg;
  if(!info->dlpi_name||!info->dlpi_name[0])return 0;
  const char *base=strrchr(info->dlpi_name,'/');base=base?base+1:info->dlpi_name;
  for(unsigned i=0;i<4;i++)if(!strcmp(base,library_names[i])){
    char actual[PATH_MAX];c->counts[i]++;
    if(!realpath(info->dlpi_name,actual)||strcmp(actual,c->h->paths[i]))c->wrong=1;
  }
  return 0;
}
static int matching_loaded_libraries(NativeHandle *h) {
  LoadedCheck c;memset(&c,0,sizeof(c));c.h=h;dl_iterate_phdr(loaded_callback,&c);
  if(c.wrong)return 0;for(unsigned i=0;i<4;i++)if(c.counts[i]!=1)return 0;return 1;
}
static int acquire_environment(NativeHandle *h) {
  const char *before=getenv("ADSP_LIBRARY_PATH");
  if(before&&strnlen(before,sizeof(h->previous_adsp))>=sizeof(h->previous_adsp))return 0;
  h->previous_adsp_present=before!=NULL;
  if(before)snprintf(h->previous_adsp,sizeof(h->previous_adsp),"%s",before);
  int n=snprintf(h->leased_adsp,sizeof(h->leased_adsp),"%s;/vendor/lib/rfsa/adsp",h->dsp_dir);
  if(n<0||(size_t)n>=sizeof(h->leased_adsp))return 0;
  if(setenv("ADSP_LIBRARY_PATH",h->leased_adsp,1))return 0;
  h->environment_held=1;return 1;
}
/* Raw capabilities are recorded; unknown/error results are never downgraded. */
static int admit_cancellation_capabilities(NativeHandle *h) {
  QNN_INTERFACE_VER_TYPE *a=&h->api;h->cancellation_admitted=0;
  if(!cancellation_mode_valid(h->cancellation_mode)||!a->propertyHasCapability){
    set_error(h,"CANCELLATION_MODE_OR_CAPABILITY_API_REJECTED","signal_capability",0);return 0;}
  if(h->cancellation_mode==CM_ABORT_SIGNAL&&(!a->signalCreate||!a->signalTrigger||!a->signalFree)){
    set_error(h,"REQUIRED_QNN_FUNCTION_MISSING","function_table",0);return 0;}
  h->capability_rc[0]=a->propertyHasCapability(QNN_PROPERTY_SIGNAL_SUPPORT_ABORT);
  h->capability_rc[1]=a->propertyHasCapability(QNN_PROPERTY_GRAPH_SUPPORT_FINALIZE_SIGNAL);
  h->capability_rc[2]=a->propertyHasCapability(QNN_PROPERTY_GRAPH_SUPPORT_EXECUTE_SIGNAL);
  h->capabilities_read=1;
  for(unsigned i=0;i<3;i++){
    Qnn_ErrorHandle_t rc=h->capability_rc[i];
    if(h->cancellation_mode==CM_ABORT_SIGNAL&&rc!=QNN_PROPERTY_SUPPORTED){
      set_error(h,"REQUIRED_ABORT_SIGNAL_UNSUPPORTED","signal_capability",rc);return 0;}
    if(h->cancellation_mode==CM_RETIRE_DRAIN&&rc!=QNN_PROPERTY_SUPPORTED&&rc!=QNN_PROPERTY_NOT_SUPPORTED){
      set_error(h,"SIGNAL_CAPABILITY_QUERY_REJECTED","signal_capability",rc);return 0;}
  }
  h->cancellation_admitted=1;return 1;
}
static int load_backend(NativeHandle *h) {
  if(!acquire_environment(h)){set_error(h,"ENVIRONMENT_LEASE_FAILED","environment",0);return 0;}
  for(unsigned i=0;i<4;i++){
    if(!operation_continue(h))return 0;
    int n=snprintf(h->paths[i],sizeof(h->paths[i]),"%s/%s",h->native_dir,library_names[i]);
    if(n<0||(size_t)n>=sizeof(h->paths[i])){set_error(h,"LIBRARY_PATH_REJECTED","library_path",0);return 0;}
    h->libraries[i]=dlopen(h->paths[i],RTLD_NOW|RTLD_LOCAL);
    if(!h->libraries[i]){fprintf(stderr,"hepta-qnn-app dlopen %s: %s\n",library_names[i],dlerror());
      set_error(h,"APP_NAMESPACE_LIBRARY_LOAD_FAILED",library_names[i],0);return 0;}
  }
  if(!matching_loaded_libraries(h)){set_error(h,"LOADED_LIBRARY_IDENTITY_MISMATCH","dl_iterate_phdr",0);return 0;}
  void *symbol=dlsym(h->libraries[0],"QnnSystemInterface_getProviders");
  SystemProvidersFn sys=NULL;memcpy(&sys,&symbol,sizeof(sys));
  const QnnSystemInterface_t **systems=NULL;uint32_t scount=0;
  if(!sys||!qnn_check(h,"system_providers",sys(&systems,&scount))||!systems||!scount||scount>32){
    set_error(h,"SYSTEM_PROVIDER_REJECTED","system_providers",0);return 0;}
  int system_ok=0;
  for(uint32_t i=0;i<scount;i++)if(systems[i]){
    Qnn_Version_t v=systems[i]->systemApiVersion;
    if(v.major==1&&v.minor==4&&v.patch==0){h->system_version=v;system_ok++;}
  }
  if(system_ok!=1){set_error(h,"SYSTEM_API_VERSION_MISMATCH","system_version",0);return 0;}
  symbol=dlsym(h->libraries[3],"QnnInterface_getProviders");ProvidersFn get=NULL;memcpy(&get,&symbol,sizeof(get));
  Dl_info actual;memset(&actual,0,sizeof(actual));char resolved[PATH_MAX];
  if(!get||!dladdr(symbol,&actual)||!actual.dli_fname||!realpath(actual.dli_fname,resolved)||
     strcmp(resolved,h->paths[3])){set_error(h,"HTP_SYMBOL_ORIGIN_MISMATCH","dlsym",0);return 0;}
  const QnnInterface_t **providers=NULL;uint32_t count=0;
  if(!qnn_check(h,"htp_providers",get(&providers,&count))||!providers||!count||count>32)return 0;
  const QnnInterface_t *chosen=NULL;unsigned matches=0;
  for(uint32_t i=0;i<count;i++)if(providers[i]){
    const QnnInterface_t *p=providers[i];Qnn_Version_t c=p->apiVersion.coreApiVersion,b=p->apiVersion.backendApiVersion;
    if(p->backendId==6&&c.major==2&&c.minor==27&&c.patch==0&&b.major==5&&b.minor==37&&b.patch==0&&
       p->providerName&&!strcmp(p->providerName,"HTP_QTI_AISW")){chosen=p;matches++;}
  }
  if(matches!=1){set_error(h,"STRICT_QNN_API_VERSION_MISMATCH","provider_selection",0);return 0;}
  h->api=chosen->QNN_INTERFACE_VER_NAME;h->api_version=chosen->apiVersion;h->backend_id=chosen->backendId;
  QNN_INTERFACE_VER_TYPE *a=&h->api;
  if(!a->propertyHasCapability||!a->logCreate||!a->logFree||!a->backendCreate||!a->backendFree||
     !a->backendGetBuildId||!a->deviceCreate||!a->deviceFree||!a->contextCreate||!a->contextFree||
     !a->graphCreate||!a->tensorCreateGraphTensor||!a->backendValidateOpConfig||!a->graphAddNode||
     !a->graphFinalize||!a->graphExecute||!a->profileCreate||!a->profileFree||!a->profileGetEvents||
     !a->profileGetEventData||!a->profileGetSubEvents){
    set_error(h,"REQUIRED_QNN_FUNCTION_MISSING","function_table",0);return 0;}
  const char *build=NULL;if(!qnn_check(h,"backend_build_id",a->backendGetBuildId(&build))||
      !build||strcmp(build,QNN_BUILD)){set_error(h,"QNN_BUILD_ID_MISMATCH","build_id",0);return 0;}
  snprintf(h->build_id,sizeof(h->build_id),"%s",build);
  return admit_cancellation_capabilities(h)&&operation_continue(h);
}
static int open_graph(NativeHandle *h,ProfileEvidence *p,double *finalize_ms) {
  if(!load_backend(h))return 0;QNN_INTERFACE_VER_TYPE *a=&h->api;
#define OPEN_CALL(stage,expr,handle) do{if(!operation_continue(h)||!qnn_check(h,stage,(expr))||!(handle)){set_error(h,"NULL_QNN_HANDLE",stage,0);return 0;}}while(0)
  OPEN_CALL("log_create",a->logCreate(qnn_logger,QNN_LOG_LEVEL_INFO,&h->log),h->log);
  OPEN_CALL("backend_create",a->backendCreate(h->log,NULL,&h->backend),h->backend);
  OPEN_CALL("device_create",a->deviceCreate(h->log,NULL,&h->device),h->device);
  OPEN_CALL("context_create",a->contextCreate(h->backend,h->device,NULL,&h->context),h->context);
  if(h->cancellation_mode==CM_ABORT_SIGNAL){
    QnnSignal_Config_t config=QNN_SIGNAL_CONFIG_INIT;config.option=QNN_SIGNAL_CONFIG_OPTION_ABORT;
    const QnnSignal_Config_t *configs[]={&config,NULL};
    OPEN_CALL("signal_create_abort",a->signalCreate(h->backend,configs,&h->signal),h->signal);
  }else if(h->cancellation_mode!=CM_RETIRE_DRAIN||!h->cancellation_admitted||h->signal){
    set_error(h,"SIGNAL_CUSTODY_REJECTED","signal_create_policy",0);return 0;
  }
  OPEN_CALL("graph_create",a->graphCreate(h->context,"hepta_hcsn_4092_fp16_r2_stable_sigmoid",NULL,&h->graph),h->graph);
  h->construction=(FullGraph *)calloc(1,sizeof(FullGraph));
  if(!h->construction){set_error(h,"GRAPH_ALLOCATION_FAILED","construction",0);return 0;}
  h->construction->api=a;h->construction->backend=h->backend;h->construction->graph=h->graph;
  building_handle=h;int built=build_full_graph(h->construction,h->half_weights);building_handle=NULL;
  if(!built||h->construction->nodes!=174||h->construction->count!=212){
    set_error(h,"FIXED_GRAPH_CONSTRUCTION_REJECTED","graph_build",0);return 0;}
  OPEN_CALL("finalize_profile_create",a->profileCreate(h->backend,QNN_PROFILE_LEVEL_DETAILED,&h->profile),h->profile);
#undef OPEN_CALL
  if(!enter_qnn_call(h))return 0;
  uint64_t start=mono_ns();Qnn_ErrorHandle_t rc=a->graphFinalize(h->graph,h->profile,h->signal);
  uint64_t end=mono_ns();leave_qnn_call(h);*finalize_ms=(double)(end-start)/1e6;
  int result=qnn_check(h,"graph_finalize",rc)&&start&&end>=start;
  if(!collect_profile(h,p,0))result=0;
  if(!free_profile(h))result=0;return result&&operation_continue(h);
}
static void runtime_json(Json *j,NativeHandle *h) {
  jp(j,",\"core_api\":[%u,%u,%u],\"backend_api\":[%u,%u,%u],\"system_api\":[%u,%u,%u],"
       "\"backend_id\":%u,\"build_id\":",
     h->api_version.coreApiVersion.major,h->api_version.coreApiVersion.minor,h->api_version.coreApiVersion.patch,
     h->api_version.backendApiVersion.major,h->api_version.backendApiVersion.minor,h->api_version.backendApiVersion.patch,
     h->system_version.major,h->system_version.minor,h->system_version.patch,h->backend_id);js(j,h->build_id);
  jp(j,",\"loaded_paths\":[");for(unsigned i=0;i<4;i++){if(i)jp(j,",");js(j,h->libraries[i]?h->paths[i]:NULL);}
  jp(j,"],\"native_library_dir\":");js(j,h->native_dir);jp(j,",\"dsp_dir\":");js(j,h->dsp_dir);
  jp(j,",\"selinux_context\":");js(j,h->selinux);
  jp(j,",\"signal_capabilities\":{\"abort\":%s,\"finalize\":%s,\"execute\":%s,\"checked\":%s,\"raw_rc\":[",
     jb(h->capabilities_read&&h->capability_rc[0]==0),jb(h->capabilities_read&&h->capability_rc[1]==0),
     jb(h->capabilities_read&&h->capability_rc[2]==0),jb(h->capabilities_read));
  for(unsigned i=0;i<3;i++){if(i)jp(j,",");if(h->capabilities_read)jp(j,"%" PRIu64,(uint64_t)h->capability_rc[i]);else jp(j,"null");}
  jp(j,"]},\"failure_stage\":");js(j,h->stage[0]?h->stage:NULL);jp(j,",\"last_qnn_rc\":%" PRIu64,h->last_rc);
}
#endif
