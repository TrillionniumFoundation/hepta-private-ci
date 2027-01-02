/* HOST-only explicit receipt and cleanup fixtures. No QNN runtime is loaded. */
#define main lpq_test_program_main
#define lsq_bank_last_receipt lpq_test_last_receipt
#include "../source-r2/leased_qnn_numeric_probe.c"
#undef main
#undef lsq_bank_last_receipt
static unsigned checks;
#define C(x) do{checks++;if(!(x)){fprintf(stderr,"assertion %u failed: %s at %d\n",checks,#x,__LINE__);exit(1);}}while(0)
static LsqDenseReceipt fixture_receipt;
const LsqDenseReceipt *lpq_test_last_receipt(const LsqBank *bank){(void)bank;return &fixture_receipt;}
static int mutation,unchanged_failure;
static int fake_current(void *p,uint64_t d){(void)p;return d>lpq_clock_ns();}
static int fixture_dense(void *p,unsigned slot,const double *in,unsigned n,double *out,unsigned rows,uint64_t deadline){
 (void)p;(void)in;(void)n;
 if(unchanged_failure)return LSQ_RETIRED_OR_DEADLINE;
 memset(&fixture_receipt,0,sizeof(fixture_receipt));LsqDenseReceipt *r=&fixture_receipt;
 uint64_t now=lpq_clock_ns();r->slot=slot;r->requested_profile=3216;r->tensor_bits=32;r->math_bits=16;r->math_contract_documented=1;r->graph_nodes=1;r->graph_tensors=4;
 r->started_ns=now;r->returned_ns=now;r->admission_ns=now;r->finished_ns=now;r->profile_complete=1;r->positive_3004_count=1;r->positive_3004_us[0]=1;r->hardware_execute_observed=1;r->output_accepted=1;r->output_payload_finite=1;r->output_elements=rows;r->finite_output_elements=rows;
 switch(mutation){case 1:r->slot++;break;case 2:r->requested_profile=1616;break;case 3:r->tensor_bits=16;break;case 4:r->math_bits=32;break;case 5:r->hardware_precision_observed=1;break;case 6:r->finite_output_elements--;break;case 7:r->admission_ns=deadline;break;case 8:r->returned_ns=now-1;break;case 9:r->retired=1;break;case 10:r->positive_3004_count=0;break;case 11:r->output_discarded=1;break;case 12:r->profile_rc=1000;break;case 13:r->graph_nodes=2;break;case 14:r->output_elements--;break;case 15:r->finished_ns=deadline;break;}
 for(unsigned i=0;i<rows;i++)out[i]=1.25;
 return LSQ_OK;
}
static void receipt_cases(void){
 double in[32]={0},out[64];uint64_t d=lpq_clock_ns()+UINT64_C(1000000000);
 for(mutation=0;mutation<=15;mutation++){
  FILE *f=tmpfile();C(f);Probe p;memset(&p,0,sizeof(p));p.bank=(LsqBank *)(uintptr_t)1;p.trace=f;p.trace_ok=p.receipt_ok=1;p.deadline=d;p.original=(LsqKernel){NULL,"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",LSQ_HTP_F32_IO_F16_MATH,fake_current,fixture_dense};
  int r=probe_dense(&p,0,in,32,out,64,d);
  C(r==(mutation?LSQ_PROFILE_REJECTED:LSQ_OK));C(p.hardware_calls==(mutation?0u:1u));C(p.call_index==1);C(p.receipt_ok==!mutation);
  fflush(f);rewind(f);char raw[4096];size_t n=fread(raw,1,sizeof(raw)-1,f);raw[n]=0;C(strstr(raw,"\"fresh_raw_receipt\":true")!=NULL);fclose(f);
 }
 mutation=0;unchanged_failure=1;FILE *f=tmpfile();C(f);Probe p;memset(&p,0,sizeof(p));p.bank=(LsqBank *)(uintptr_t)1;p.trace=f;p.trace_ok=p.receipt_ok=1;p.deadline=d;p.original=(LsqKernel){NULL,NULL,LSQ_HTP_F32_IO_F16_MATH,fake_current,fixture_dense};
 C(probe_dense(&p,0,in,32,out,64,d)==LSQ_RETIRED_OR_DEADLINE);C(!p.hardware_calls);fflush(f);rewind(f);char raw[4096];size_t n=fread(raw,1,sizeof(raw)-1,f);raw[n]=0;C(strstr(raw,"\"fresh_raw_receipt\":false,\"raw\":null")!=NULL);fclose(f);unchanged_failure=0;
}
static char order[16];static unsigned order_n;static int free_failure;
static Qnn_ErrorHandle_t free_device(Qnn_DeviceHandle_t h){(void)h;order[order_n++]='D';return free_failure==1?1000:0;}
static Qnn_ErrorHandle_t free_backend(Qnn_BackendHandle_t h){(void)h;order[order_n++]='B';return free_failure==2?1000:0;}
static Qnn_ErrorHandle_t free_log(Qnn_LogHandle_t h){(void)h;order[order_n++]='L';return free_failure==3?1000:0;}
static void cleanup_cases(void){
 for(free_failure=0;free_failure<=3;free_failure++){
  LpqRuntime r;lpq_runtime_init(&r);r.api.deviceFree=free_device;r.api.backendFree=free_backend;r.api.logFree=free_log;r.device=(void *)1;r.backend=(void *)2;r.log=(void *)3;
  memset(order,0,sizeof(order));order_n=0;int ok=lpq_runtime_close(&r);C(ok==!free_failure);
  C(!strcmp(order,free_failure==1?"D":free_failure==2?"DB":"DBL"));
  C(r.cleanup_known==!free_failure);C(r.cleanup_rc_present==(free_failure!=0));
  if(free_failure==1)C(r.device&&r.backend&&r.log);
  if(free_failure==2)C(!r.device&&r.backend&&r.log);
  if(free_failure==3)C(!r.device&&!r.backend&&r.log);
 }
 LpqRuntime r;lpq_runtime_init(&r);r.environment_held=1;strcpy(r.leased,"explicit-test-lease");
 const char *before=getenv("ADSP_LIBRARY_PATH");char *saved=before?strdup(before):NULL;
 C(setenv("ADSP_LIBRARY_PATH","changed-by-explicit-host-fixture",1)==0);C(!lpq_runtime_close(&r));C(r.environment_held&&!r.cleanup_known);C(!strcmp(r.cleanup_stage,"environment_identity_changed"));C(!strcmp(getenv("ADSP_LIBRARY_PATH"),"changed-by-explicit-host-fixture"));
 C(setenv("ADSP_LIBRARY_PATH",r.leased,1)==0);C(lpq_runtime_close(&r));C(!getenv("ADSP_LIBRARY_PATH"));
 lpq_runtime_init(&r);r.environment_held=1;r.previous_present=1;strcpy(r.previous,"previous-fixture-value");strcpy(r.leased,"explicit-second-lease");C(setenv("ADSP_LIBRARY_PATH",r.leased,1)==0);C(lpq_runtime_close(&r));C(!strcmp(getenv("ADSP_LIBRARY_PATH"),r.previous));
 if(saved){C(setenv("ADSP_LIBRARY_PATH",saved,1)==0);free(saved);}else C(unsetenv("ADSP_LIBRARY_PATH")==0);
}
static void hash_cases(void){
 struct {const char *data,*hash;} v[]={{"","e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},{"abc","ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"},{"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq","248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"}};
 for(unsigned k=0;k<3;k++){LpqSha256 s;char h[65];lpq_sha_init(&s);for(size_t j=0;j<strlen(v[k].data);j++)lpq_sha_update(&s,v[k].data+j,1);lpq_sha_final(&s,h);C(!strcmp(h,v[k].hash));}
 uint64_t value=0;C(decimal_u64("18446744073709551615",&value)&&value==UINT64_MAX);C(!decimal_u64("18446744073709551616",&value));C(!decimal_u64("-1",&value));C(!decimal_u64("0",&value));C(!decimal_u64("1x",&value));C(start_ticks()>0);C(lpq_clock_ns()>0);
}
static void file_cases(const char *dir){
 char path[LPQ_PATH],link[LPQ_PATH],other[LPQ_PATH];snprintf(path,sizeof(path),"%s/owned-abc",dir);snprintf(link,sizeof(link),"%s/owned-link",dir);snprintf(other,sizeof(other),"%s/owned-other",dir);
 int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW,0600);C(fd>=0);C(write(fd,"abc",3)==3);C(close(fd)==0);
 const char *sha="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad";
 LpqFile f;lpq_file_init(&f);C(lpq_file_open(&f,path,3,sha));C(lpq_file_unchanged(&f));char b[4]={0};C(lpq_read_at(&f,b,3,0)&&!strcmp(b,"abc"));C(!lpq_read_at(&f,b,4,0));C(!lpq_read_at(&f,b,1,4));
 fd=open(path,O_WRONLY|O_NOFOLLOW);C(fd>=0);C(pwrite(fd,"z",1,0)==1);close(fd);C(!lpq_file_unchanged(&f));lpq_file_close(&f);C(!lpq_file_open(&f,path,3,sha));
 fd=open(path,O_WRONLY|O_NOFOLLOW);C(fd>=0);C(pwrite(fd,"a",1,0)==1);close(fd);C(lpq_file_open(&f,path,3,sha));C(rename(path,other)==0);C(!lpq_file_unchanged(&f));lpq_file_close(&f);C(rename(other,path)==0);
 C(symlink(path,link)==0);C(!lpq_file_open(&f,link,3,sha));C(unlink(link)==0);C(linkat(AT_FDCWD,path,AT_FDCWD,link,0)==0);C(!lpq_file_open(&f,path,3,sha));C(unlink(link)==0);
 C(chmod(path,0666)==0);C(!lpq_file_open(&f,path,3,sha));C(chmod(path,0600)==0);C(!lpq_file_open(&f,path,4,sha));C(!lpq_file_open(&f,path,3,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"));
}
static void mutate_double(LpqReference *r,size_t offset,double value){double old;memcpy(&old,r->data+offset,8);memcpy(r->data+offset,&value,8);C(!lpq_reference_validate(r));memcpy(r->data+offset,&old,8);C(lpq_reference_validate(r));}
static void reference_cases(const char *fixture,const char *sidecar){
 LpqReference r;lpq_reference_init(&r);C(lpq_reference_open(&r,fixture,sidecar));C(lpq_reference_unchanged(&r));unsigned events=0;
 for(unsigned c=0;c<6;c++)for(unsigned e=0;e<r.counts[c];e++){LpqEvent v;C(lpq_reference_event(&r,c,e,&v));C(v.cursor==(int64_t)e+1);events++;}
 C(events==1344);LpqEvent v;C(!lpq_reference_event(&r,6,0,&v));C(!lpq_reference_event(&r,0,128,&v));
 const size_t offs[]={0,8,28,32};for(unsigned j=0;j<4;j++){unsigned char saved=r.data[offs[j]];r.data[offs[j]]^=1;C(!lpq_reference_validate(&r));r.data[offs[j]]=saved;C(lpq_reference_validate(&r));}
 unsigned char saved=r.phone_data[16];r.phone_data[16]^=1;C(!lpq_reference_validate(&r));r.phone_data[16]=saved;C(lpq_reference_validate(&r));
 mutate_double(&r,12,3e-5);mutate_double(&r,r.offsets[0],2.);mutate_double(&r,r.offsets[0]+8,NAN);mutate_double(&r,r.offsets[0]+256,-1.);mutate_double(&r,r.offsets[0]+488,2.);mutate_double(&r,r.offsets[0]+3592,1.);
 uint64_t raw;memcpy(&raw,r.data+r.offsets[0]+3584,8);uint64_t bad=2;memcpy(r.data+r.offsets[0]+3584,&bad,8);C(!lpq_reference_validate(&r));memcpy(r.data+r.offsets[0]+3584,&raw,8);C(lpq_reference_validate(&r));
 double old;memcpy(&old,r.phone_data+144,8);double nan=NAN;memcpy(r.phone_data+144,&nan,8);C(!lpq_reference_validate(&r));memcpy(r.phone_data+144,&old,8);C(lpq_reference_validate(&r));
 C(lpq_reference_unchanged(&r));lpq_reference_close(&r);C(!r.data&&!r.phone_data&&r.fixture.fd<0&&r.phone.fd<0);
}
int main(int argc,char **argv){
 if(argc==3&&!strcmp(argv[1],"--sha")){
  FILE *f=fopen(argv[2],"rb");if(!f)return 2;LpqSha256 s;lpq_sha_init(&s);char b[37];size_t n;while((n=fread(b,1,sizeof(b),f)))lpq_sha_update(&s,b,n);if(ferror(f)){fclose(f);return 2;}fclose(f);char h[65];lpq_sha_final(&s,h);puts(h);return 0;
 }
 if(argc!=4)return 64;
 hash_cases();file_cases(argv[3]);reference_cases(argv[1],argv[2]);receipt_cases();cleanup_cases();
 printf("{\"schema\":\"hepta.leased-qnn.numeric-probe-host-contract.v1\",\"passed\":true,\"assertions\":%u,\"qnn_runtime_calls\":0,\"synthetic_receipts_and_cleanup_handles\":true,\"actual_reference_events_decoded\":1344,\"phone_operations\":0}\n",checks);return 0;
}
