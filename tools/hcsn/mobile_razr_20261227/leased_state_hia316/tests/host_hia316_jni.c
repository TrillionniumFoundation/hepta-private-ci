#include <jni.h>
#include <stdint.h>
extern uint64_t hepta_hia_leased316_check(const uint8_t *, uint64_t, uint32_t);
JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_local_LeasedStemNativeFencePort_checkNative(
        JNIEnv *env, jclass type, jbyteArray input, jint kind) {
    (void)type;
    if (input == NULL) return (jlong)hepta_hia_leased316_check(NULL, 0, (uint32_t)kind);
    jsize n = (*env)->GetArrayLength(env, input);
    if (n > 2528) {
        const uint8_t unused = 0;
        return (jlong)hepta_hia_leased316_check(&unused, (uint64_t)n, (uint32_t)kind);
    }
    uint8_t bytes[2528];
    if (n) (*env)->GetByteArrayRegion(env, input, 0, n, (jbyte *)bytes);
    if ((*env)->ExceptionCheck(env)) return -1;
    return (jlong)hepta_hia_leased316_check(bytes, (uint64_t)n, (uint32_t)kind);
}
