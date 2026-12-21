/* SOURCE ONLY. Linux x86_64 glibc capture shim; no floating-point arithmetic. */
#define _GNU_SOURCE 1
#include <fenv.h>
#include <features.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#pragma STDC FENV_ACCESS ON
#if !defined(__linux__) || !defined(__x86_64__) || !defined(__GLIBC__)
#error "This finite qualification binds Linux x86_64 glibc, not a portable fenv ABI."
#endif
_Static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "little endian");
_Static_assert(sizeof(void *) == 8 && sizeof(fenv_t) == 32, "fixed pointer/fenv layout");
_Static_assert(offsetof(fenv_t, __mxcsr) == 28, "fixed MXCSR offset");
_Static_assert(FE_TONEAREST == 0 && FE_DOWNWARD == 0x400 && FE_UPWARD == 0x800 &&
               FE_TOWARDZERO == 0xc00 && FE_ALL_EXCEPT == 0x3d, "fixed fenv constants");

typedef uint64_t (*actor_fn)(const uint8_t *, uint64_t, const uint8_t *,
                             uint64_t, uint8_t *, uint64_t, uint64_t);
static void put(uint8_t *report, unsigned slot, uint64_t value) {
    memcpy(report + 8 * slot, &value, 8);
}
static uint32_t flags(const fenv_t *environment) {
    return (environment->__status_word | environment->__mxcsr) & FE_ALL_EXCEPT;
}
static int rounded(const fenv_t *environment, uint32_t mode) {
    return (environment->__control_word & 0xc00) == mode &&
           ((environment->__mxcsr >> 3) & 0xc00) == mode;
}
static int approved(uint32_t mode, uint32_t sticky) {
    return (mode == 0 && sticky == 0) || (mode == 0x400 && sticky == 0x25) ||
           (mode == 0x800 && sticky == 0x38) || (mode == 0xc00 && sticky == 0x3d);
}
/* Pointers come from verified symbols or this worker's live allocations.
   This helper cannot establish arbitrary pointer provenance.
   report is a disjoint, writable 256-byte allocation owned by the caller. */
uint32_t ordered_actor_capture(uintptr_t entry, const uint8_t *x, uint64_t nx,
        const uint8_t *parameters, uint64_t np, uint8_t *out, uint64_t no,
        uint64_t mask, uint32_t mode, uint32_t sticky, uint8_t *report, uint64_t nr) {
    if (report == NULL || nr != 256) return 1;
    memset(report, 0, 256);
    fenv_t original, before, after, restored;
    /* fegetenv may leave reserved bytes unspecified; zero each destination so
       the full-32-byte comparisons always read defined storage. */
    memset(&original, 0, sizeof original);
    memset(&before, 0, sizeof before);
    memset(&after, 0, sizeof after);
    memset(&restored, 0, sizeof restored);
    uint32_t status = 0, have_original = 0, called = 0, restore_status = 0;
    uint64_t returned = 0;
    if (entry == 0 || !approved(mode, sticky)) {
        status |= 2; goto finish;
    }
    if (fegetenv(&original) != 0) {
        status |= 4; goto finish;
    }
    have_original = 1;
    if ((original.__control_word & 0x3f) != 0x3f ||
        (original.__mxcsr & 0x1f80) != 0x1f80) {
        status |= 8; goto cleanup;
    }
    if (fesetround((int)mode) != 0 || feclearexcept(FE_ALL_EXCEPT) != 0 ||
        feraiseexcept((int)sticky) != 0) {
        status |= 16; goto cleanup;
    }
    if (fegetenv(&before) != 0 || flags(&before) != sticky || !rounded(&before, mode)) {
        status |= 32; goto cleanup;
    }
    called = 1;
    /* No Python, float argument, clock, logging or oracle lies between the
       adjacent fenv captures and this one actual actor invocation. */
    returned = ((actor_fn)entry)(x, nx, parameters, np, out, no, mask);
    if (fegetenv(&after) != 0) status |= 64;
    if (memcmp(&before, &after, sizeof before) != 0) status |= 128;
cleanup:
    if (have_original) {
        if (fesetenv(&original) != 0) {
            restore_status |= 1;
        } else if (fegetenv(&restored) != 0) {
            restore_status |= 2;
        } else if (memcmp(&original, &restored, sizeof original) != 0) {
            restore_status |= 4;
        }
        if (restore_status != 0) status |= 256;
    }
finish:
    put(report, 0, UINT64_C(0x4f52444636344331));
    put(report, 1, sizeof(fenv_t));
    put(report, 2, called);
    put(report, 3, returned);
    put(report, 4, mode);
    put(report, 5, sticky);
    put(report, 6, status);
    put(report, 7, restore_status);
    put(report, 8, flags(&before));
    put(report, 9, flags(&after));
    put(report, 10, before.__control_word & 0xc00);
    put(report, 11, after.__control_word & 0xc00);
    put(report, 12, original.__mxcsr);
    put(report, 13, before.__mxcsr);
    put(report, 14, after.__mxcsr);
    put(report, 15, restored.__mxcsr);
    memcpy(report + 128, &original, 32);
    memcpy(report + 160, &before, 32);
    memcpy(report + 192, &after, 32);
    memcpy(report + 224, &restored, 32);
    return status;
}

