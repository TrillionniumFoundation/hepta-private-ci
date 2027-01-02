/* Actual frozen C producer; only JNI/QNN callbacks are synthetic. */
#define main old_control_entry
#include "../../../native/qnn/tests/retire_control_test.c"
#undef main
int main(void){
alarm(20);CHECK(ensure_registry());NativeHandle *h=new_handle(CM_RETIRE_DRAIN);Snapshot s;resources(h);
CHECK(admit_cancellation_capabilities(h));h->refs=1;CHECK(begin_operation(h,boot_ms()+1500,PH_READY,PH_EXECUTING));CHECK(enter_qnn_call(h));
Cancel c={.h=h};pthread_t thread;CHECK(pthread_create(&thread,NULL,cancel_thread,&c)==0);wait_retired(h);
CHECK(!atomic_load(&c.done));leave_qnn_call(h);CHECK(!finish_operation(h,1,&s));CHECK(pthread_join(thread,NULL)==0);CHECK(!c.threw);puts(c.receipt);free(c.receipt);
drop_reference(h);char *text=(char *)Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_nativeClose(&j_env,NULL,(jlong)h->id);
CHECK(text&&!pending_exception&&registered_handle==NULL);puts(text);free(text);return 0;}
