/* HOST-only JNI transport; no QNN library is loaded. */
#include <jni.h>
#define NATIVE(name) Java_org_trillionnium_hepta_hcsn_HcsnQnnNative_##name
static jclass hooks(JNIEnv *e){return (*e)->FindClass(e,"org/trillionnium/hepta/local/NativeBridgeHooks");}
static jlong alloc(JNIEnv *e,jboolean mode){jclass c=hooks(e);jmethodID m=(*e)->GetStaticMethodID(e,c,"allocate","(Z)J");jlong v=(*e)->CallStaticLongMethod(e,c,m,mode);(*e)->DeleteLocalRef(e,c);return v;}
JNIEXPORT jlong JNICALL NATIVE(nativeAllocate)(JNIEnv *e,jclass c,jstring a,jstring b,jfloatArray w,jstring s,jlong epoch,jint uid,jlong deadline){
(void)c;(void)a;(void)b;(void)w;(void)s;(void)epoch;(void)uid;(void)deadline;return alloc(e,JNI_FALSE);}
JNIEXPORT jlong JNICALL NATIVE(nativeAllocateRetireAndDrain)(JNIEnv *e,jclass c,jstring a,jstring b,jfloatArray w,jstring s,jlong epoch,jint uid,jlong deadline){
(void)c;(void)a;(void)b;(void)w;(void)s;(void)epoch;(void)uid;(void)deadline;return alloc(e,JNI_TRUE);}
JNIEXPORT jstring JNICALL NATIVE(nativeOpen)(JNIEnv *e,jclass ignored,jlong id,jlong deadline){
(void)ignored;jclass c=hooks(e);jmethodID m=(*e)->GetStaticMethodID(e,c,"open","(JJ)Ljava/lang/String;");jobject v=(*e)->CallStaticObjectMethod(e,c,m,id,deadline);(*e)->DeleteLocalRef(e,c);return (jstring)v;}
JNIEXPORT jobject JNICALL NATIVE(nativeStep)(JNIEnv *e,jclass ignored,jlong id,jfloatArray f,jfloatArray p,jlong d){
(void)ignored;jclass c=hooks(e);jmethodID m=(*e)->GetStaticMethodID(e,c,"step","(J[F[FJ)Lorg/trillionnium/hepta/hcsn/HcsnQnnNative$NativeStep;");jobject v=(*e)->CallStaticObjectMethod(e,c,m,id,f,p,d);(*e)->DeleteLocalRef(e,c);return v;}
static jstring strcall(JNIEnv *e,const char *name,jlong id){jclass c=hooks(e);jmethodID m=(*e)->GetStaticMethodID(e,c,name,"(J)Ljava/lang/String;");jobject v=(*e)->CallStaticObjectMethod(e,c,m,id);(*e)->DeleteLocalRef(e,c);return (jstring)v;}
JNIEXPORT jstring JNICALL NATIVE(nativeCancel)(JNIEnv *e,jclass c,jlong id){(void)c;return strcall(e,"cancel",id);}
JNIEXPORT jstring JNICALL NATIVE(nativeClose)(JNIEnv *e,jclass c,jlong id){(void)c;return strcall(e,"close",id);}
