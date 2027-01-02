/* Linux/glibc-only fault fixture. No production preload or alternate HIA bytes. */
#include <stddef.h>
#include <unistd.h>

extern void *__libc_calloc(size_t count, size_t size);

void *calloc(size_t count, size_t size) {
    /* The frozen HIA kernel allocates exactly this private reduction scratch. */
    if ((count == 43560 && size == 1) || (count == 1 && size == 43560)) {
        static const char message[] = "hepta gaussian fixture: calloc(43560) returned NULL\n";
        if (write(2, message, sizeof(message) - 1) != (ssize_t)(sizeof(message) - 1)) {
            _exit(125);
        }
        return NULL;
    }
    return __libc_calloc(count, size);
}
