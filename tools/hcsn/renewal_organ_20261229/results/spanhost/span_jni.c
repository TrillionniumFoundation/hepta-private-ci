/* ABI adapter only. All arithmetic, state updates and decisions live in libspan.so. */
#include <jni.h>
#include <stdint.h>
#include <stddef.h>
extern uint64_t span(const void*,size_t,const void*,size_t,void*,size_t);

JNIEXPORT jint JNICALL Java_org_hepta_gate_SpanHost_apply(
    JNIEnv* e,jclass cls,jbyteArray src,jbyteArray bank,jbyteArray dst) {
    (void)cls;
    if (!src||!bank||!dst||(*e)->IsSameObject(e,src,dst)||
        (*e)->IsSameObject(e,bank,dst)||(*e)->IsSameObject(e,bank,src)) return -1;
    jsize n=(*e)->GetArrayLength(e,src),m=(*e)->GetArrayLength(e,bank);
    if (n<=0 || n>4096*24 || (*e)->GetArrayLength(e,dst)!=n || m!=5296) return -2;
    jbyte* x=(*e)->GetByteArrayElements(e,src,0);
    jbyte* w=x?(*e)->GetByteArrayElements(e,bank,0):NULL;
    jbyte* y=w?(*e)->GetByteArrayElements(e,dst,0):NULL;
    jint r=y?(jint)span(x,(size_t)n,w,(size_t)m,y,(size_t)n):-3;
    if (y) (*e)->ReleaseByteArrayElements(e,dst,y,r?JNI_ABORT:0);
    if (w) (*e)->ReleaseByteArrayElements(e,bank,w,JNI_ABORT);
    if (x) (*e)->ReleaseByteArrayElements(e,src,x,JNI_ABORT);
    return r;
}
