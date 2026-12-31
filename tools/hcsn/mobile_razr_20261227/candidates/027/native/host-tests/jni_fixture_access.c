/* HOST TEST ONLY helper exports; excluded from production link. */
#include <jni.h>
#include "org_trillionnium_hepta_hcsn_renewal_HostJniContractTest.h"
#include "htpa_scope.h"
#include "htpa_backend.h"
#include "lsq_model.h"
#include "fixture.h"
#include <unistd.h>
#define JNI_NAME(x) Java_org_trillionnium_hepta_hcsn_renewal_HostJniContractTest_##x
JNIEXPORT jlong JNICALL JNI_NAME(bootNanos)(JNIEnv *e,jclass c){(void)e;(void)c;return (jlong)htpa_boottime_ns();}
JNIEXPORT jint JNICALL JNI_NAME(uid)(JNIEnv *e,jclass c){(void)e;(void)c;return (jint)getuid();}
JNIEXPORT jint JNICALL JNI_NAME(live)(JNIEnv *e,jclass c){(void)e;(void)c;return (jint)fixture_live();}
JNIEXPORT void JNICALL JNI_NAME(mode)(JNIEnv *e,jclass c,jint value){(void)e;(void)c;if(value>=0&&value<=7)fixture_mode((enum FixtureMode)value);}
JNIEXPORT jfloatArray JNICALL JNI_NAME(parameters)(JNIEnv *e,jclass c){
 (void)c;jfloatArray a=(*e)->NewFloatArray(e,(jsize)HTPA_WEIGHTS);if(!a)return NULL;
 jsize p=0;
 for(unsigned s=0;s<11;s++){
  const float *w,*b;unsigned rows,cols;if(lsq_parameter(s,&w,&b,&rows,&cols))return NULL;
  jsize n=(jsize)(rows*cols);(*e)->SetFloatArrayRegion(e,a,p,n,w);p+=n;
  if(s<9){(*e)->SetFloatArrayRegion(e,a,p,(jsize)rows,b);p+=(jsize)rows;}
  if((*e)->ExceptionCheck(e))return NULL;
 }
 return p==(jsize)HTPA_WEIGHTS?a:NULL;
}
