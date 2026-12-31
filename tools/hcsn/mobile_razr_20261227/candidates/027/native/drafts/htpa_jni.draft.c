/* DRAFT: saved while executor was offline; not locally written or compiled.
 * Real JNI declarations are checked against javac -h output, not substitute typedefs.
 * Dense executes only the actual backend selected in the production build list. */
#include <jni.h>
#include "org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative.h"
#include "htpa_bridge.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(jchar) == sizeof(uint16_t), "JNI UTF16 unit width");
_Static_assert(sizeof(jfloat) == sizeof(float), "JNI float width");
_Static_assert(sizeof(jdouble) == sizeof(double), "JNI double width");
static void throw_named(JNIEnv *env, const char *type, const char *message) {
 if ((*env)->ExceptionCheck(env)) return;
 jclass c = (*env)->FindClass(env, type);
 if (c) { (void)(*env)->ThrowNew(env, c, message); (*env)->DeleteLocalRef(env, c); }
}
static int ascii(JNIEnv *env, jstring value, char *out, size_t capacity) {
 if (!value) return 0;
 jsize n = (*env)->GetStringLength(env, value);
 if (n <= 0 || (size_t)n >= capacity) return 0;
 const jchar *p = (*env)->GetStringChars(env, value, NULL);
 if (!p) return 0;
 int ok = 1;
 for (jsize i = 0; i < n; i++) {
  if (p[i] < 0x20 || p[i] > 0x7e) { ok = 0; break; }
  out[i] = (char)p[i];
 }
 out[n] = 0;
 (*env)->ReleaseStringChars(env, value, p);
 return ok;
}
static int utf16(JNIEnv *env, jstring value, uint16_t out[HTPA_ID_UNITS], size_t *length) {
 if (!value) return 0;
 jsize n = (*env)->GetStringLength(env, value);
 if (n <= 0 || (size_t)n > HTPA_ID_UNITS) return 0;
 (*env)->GetStringRegion(env, value, 0, n, (jchar *)out);
 if ((*env)->ExceptionCheck(env)) return 0;
 *length = (size_t)n; return 1;
}
static jstring string_result(JNIEnv *env, int64_t id, const HtpaResult *r, int retire_on_failure) {
 jstring result = (*env)->NewStringUTF(env, r->json);
 if (!result && retire_on_failure) {
  HtpaResult retired; htpa_retire(id, htpa_start(), &retired);
 }
 return result;
}
JNIEXPORT jlong JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeAllocate(
 JNIEnv *env, jclass klass, jstring native_dir, jstring dsp_dir, jfloatArray weights,
 jstring stem_sha, jstring head_sha, jstring binding_sha, jint expected_uid,
 jstring task_id, jstring generation, jlong task_elapsed_ms) {
 (void)klass;
 char nd[HTPA_PATH], dd[HTPA_PATH], stem[65], head[65], binding[65];
 uint16_t task[HTPA_ID_UNITS], worker[HTPA_ID_UNITS]; size_t nt = 0, nw = 0;
 if (!ascii(env, native_dir, nd, sizeof(nd)) || !ascii(env, dsp_dir, dd, sizeof(dd)) ||
     !ascii(env, stem_sha, stem, sizeof(stem)) || !ascii(env, head_sha, head, sizeof(head)) ||
     !ascii(env, binding_sha, binding, sizeof(binding)) || !utf16(env, task_id, task, &nt) ||
     !utf16(env, generation, worker, &nw) || !weights ||
     (*env)->GetArrayLength(env, weights) != (jsize)HTPA_WEIGHTS) {
  throw_named(env, "java/lang/IllegalArgumentException", "HTP allocation requires exact identities, paths and 39368 weights"); return 0;
 }
 float *flat = malloc(HTPA_WEIGHTS * sizeof(*flat));
 if (!flat) { throw_named(env, "java/lang/OutOfMemoryError", "HTP allocation weight copy"); return 0; }
 (*env)->GetFloatArrayRegion(env, weights, 0, (jsize)HTPA_WEIGHTS, flat);
 if ((*env)->ExceptionCheck(env)) { free(flat); return 0; }
 HtpaAllocate a = {nd, dd, flat, HTPA_WEIGHTS, stem, head, binding,
                    task, worker, nt, nw, expected_uid, task_elapsed_ms};
 int code = 0; int64_t id = htpa_allocate(&a, &code);
 memset(flat, 0, HTPA_WEIGHTS * sizeof(*flat)); free(flat);
 /* No exception-producing JNI operation follows successful publication. */
 if (id > 0) return (jlong)id;
 char message[96]; snprintf(message, sizeof(message), "HTP allocation rejected before publication: code=%d", code);
 throw_named(env, "java/lang/IllegalStateException", message); return 0;
}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeOpen(
 JNIEnv *env, jclass klass, jlong id, jlong mono, jlong elapsed_ms) {
 (void)klass; HtpaStart start = htpa_start(); HtpaResult r;
 htpa_open(id, mono, elapsed_ms, start, &r);
 return string_result(env, id, &r, 1);
}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeBeginEvent(
 JNIEnv *env, jclass klass, jlong id, jlong mono, jlong elapsed_ms) {
 (void)klass; HtpaStart start = htpa_start(); HtpaResult r;
 htpa_begin_event(id, mono, elapsed_ms, start, &r);
 return string_result(env, id, &r, 1);
}
JNIEXPORT jobject JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeDense(
 JNIEnv *env, jclass klass, jlong id, jint weight_index, jdoubleArray input, jlong mono) {
 (void)klass; HtpaStart start = htpa_start(); HtpaResult r; double copied[71];
 jsize n = input ? (*env)->GetArrayLength(env, input) : 0;
 if (input && n > 0 && n <= 71) {
  (*env)->GetDoubleArrayRegion(env, input, 0, n, copied);
  if ((*env)->ExceptionCheck(env)) {
   HtpaResult retired; htpa_retire(id, htpa_start(), &retired); return NULL;
  }
  htpa_dense(id, weight_index, copied, (unsigned)n, mono, start, &r);
 } else htpa_dense(id, weight_index, NULL, 0, mono, start, &r);
 jdoubleArray values = (*env)->NewDoubleArray(env, (jsize)r.output_elements);
 if (!values) goto publication_failed;
 if (r.output_elements) (*env)->SetDoubleArrayRegion(env, values, 0, (jsize)r.output_elements, r.values);
 if ((*env)->ExceptionCheck(env)) goto publication_failed;
 jstring evidence = (*env)->NewStringUTF(env, r.json);
 if (!evidence) goto publication_failed;
 jclass result_class = (*env)->FindClass(env, "org/trillionnium/hepta/hcsn/renewal/LeasedStemHtpNative$NativeDense");
 if (!result_class) goto publication_failed;
 jmethodID ctor = (*env)->GetMethodID(env, result_class, "<init>", "([DLjava/lang/String;)V");
 if (!ctor) goto publication_failed;
 jobject result = (*env)->NewObject(env, result_class, ctor, values, evidence);
 if (!result) goto publication_failed;
 (*env)->DeleteLocalRef(env, result_class); (*env)->DeleteLocalRef(env, evidence); (*env)->DeleteLocalRef(env, values);
 return result;
publication_failed:
 /* The Java holder still owns id. Resources remain reachable for owner close.
  * Pending Java exceptions are preserved; this retirement invokes no JNI API. */
 { HtpaResult retired; htpa_retire(id, htpa_start(), &retired); }
 return NULL;
}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeRetire(JNIEnv *env, jclass klass, jlong id) {
 (void)klass; HtpaStart start = htpa_start(); HtpaResult r; htpa_retire(id, start, &r);
 return string_result(env, id, &r, 0);
}
JNIEXPORT jstring JNICALL
Java_org_trillionnium_hepta_hcsn_renewal_LeasedStemHtpNative_nativeClose(JNIEnv *env, jclass klass, jlong id) {
 (void)klass; HtpaStart start = htpa_start(); HtpaResult r; htpa_close(id, start, &r);
 return string_result(env, id, &r, 0);
}
