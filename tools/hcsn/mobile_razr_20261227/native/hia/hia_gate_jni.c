#include <jni.h>
#include <stdint.h>
#include <stddef.h>

extern uint64_t hepta_hia_hcsn_check(const uint8_t *, uint64_t, uint32_t);
extern const unsigned char __hepta_hia_begin[], __hepta_hia_end[];

JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_hcsn_hia_HiaTensorGate_checkNative(JNIEnv *env, jclass type,
        jbyteArray input, jint kind) {
    (void)type;
    if (input == NULL) return (jlong)hepta_hia_hcsn_check(NULL, 0, (uint32_t)kind);
    jsize length = (*env)->GetArrayLength(env, input);
    if (length > 256) {
        const uint8_t unused = 0;
        return (jlong)hepta_hia_hcsn_check(&unused, (uint64_t)length, (uint32_t)kind);
    }
    uint8_t bytes[256];
    if (length) (*env)->GetByteArrayRegion(env, input, 0, length, (jbyte *)bytes);
    if ((*env)->ExceptionCheck(env)) return -1;
    return (jlong)hepta_hia_hcsn_check(bytes, (uint64_t)length, (uint32_t)kind);
}

JNIEXPORT jbyteArray JNICALL
Java_org_trillionnium_hepta_hcsn_hia_HiaTensorGate_loadedCodeNative(JNIEnv *env, jclass type) {
    (void)type;
    uintptr_t start = (uintptr_t)__hepta_hia_begin, end = (uintptr_t)__hepta_hia_end;
    if (end <= start || end - start > 65536) return NULL;
    jbyteArray result = (*env)->NewByteArray(env, (jsize)(end - start));
    if (result) (*env)->SetByteArrayRegion(env, result, 0, (jsize)(end - start), (const jbyte *)start);
    return result;
}
