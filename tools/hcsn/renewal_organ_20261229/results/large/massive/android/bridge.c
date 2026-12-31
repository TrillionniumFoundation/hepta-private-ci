#include <jni.h>
#include <stdint.h>
#define ARGS uint64_t, uint64_t, uint64_t, uint64_t
extern uint64_t prior(ARGS);
extern uint64_t selected(ARGS);
extern uint64_t all24(ARGS);
typedef uint64_t (*readout)(ARGS);
JNIEXPORT jlong JNICALL Java_org_hepta_intentlab_Route_score(JNIEnv *env,jclass cls,
        jint which,jlong p,jlong q,jlong r,jlong s) {
    (void)env;
    (void)cls;
    static const readout heads[3]={prior,selected,all24};
    if ((unsigned)which >= 3 || ((uint64_t)(p|q|r) >> 50) || ((uint64_t)s >> 49)) return -1;
    return (jlong)heads[which]((uint64_t)p,(uint64_t)q,(uint64_t)r,(uint64_t)s);
}
