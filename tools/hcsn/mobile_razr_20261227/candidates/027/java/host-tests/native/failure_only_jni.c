/*
 * HOST TEST FAILURE INJECTION ONLY. Never include this source or its DSO in an APK.
 * No QNN calls, output tensors, successful dense calls or successful cleanup exist.
 * It returns explicit pending/throwing fixtures to the real Java wrapper.
 */
#include <jni.h>
#include "org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"
static jclass fixture(JNIEnv *env) {
    return (*env)->FindClass(env, "org/trillionnium/hepta/hcsn/renewal/HtpJavaHostTests");
}
static jstring pending(JNIEnv *env,jlong id,const char *operation) {
    jclass cls=fixture(env);
    if(!cls)return NULL;
    jmethodID method=(*env)->GetStaticMethodID(env,cls,"nativeFailureReceipt","(JLjava/lang/String;)Ljava/lang/String;");
    if(!method)return NULL;
    jstring op=(*env)->NewStringUTF(env,operation);
    if(!op)return NULL;
    jstring result=(jstring)(*env)->CallStaticObjectMethod(env,cls,method,id,op);
    (*env)->DeleteLocalRef(env,op);(*env)->DeleteLocalRef(env,cls);
    return result;
}
JNIEXPORT jlong JNICALL Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeAllocate
(JNIEnv *env,jclass cls,jstring native_dir,jstring dsp_dir,jfloatArray weights,jstring model,jstring head,
 jstring binding,jint uid,jstring task,jstring generation,jlong task_ms) {
    (void)cls;(void)native_dir;(void)dsp_dir;(void)weights;(void)model;(void)head;
    (void)binding;(void)uid;(void)task;(void)generation;(void)task_ms;
    jclass test=fixture(env);
    if(!test)return 0;
    jmethodID record=(*env)->GetStaticMethodID(env,test,"recordRejectedAllocation","()V");
    if(!record)return 0;
    (*env)->CallStaticVoidMethod(env,test,record);
    if((*env)->ExceptionCheck(env))return 0;
    jclass error=(*env)->FindClass(env,"java/lang/IllegalStateException");
    if(error)(*env)->ThrowNew(env,error,"HOST_FIXTURE_ALLOCATION_REJECTED_NO_QNN");
    return 0;
}
JNIEXPORT jstring JNICALL Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeRetire
(JNIEnv *env,jclass cls,jlong id) {(void)cls;return pending(env,id,"retire");}
JNIEXPORT jstring JNICALL Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeClose
(JNIEnv *env,jclass cls,jlong id) {(void)cls;return pending(env,id,"close");}
