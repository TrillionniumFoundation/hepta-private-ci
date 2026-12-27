/* Compiled traversal over distinct frames. A nonzero return is the failing row plus one. */
#include <stdint.h>
#include <string.h>

typedef uint64_t (*kernel)(const unsigned char *,uint64_t,unsigned char *,uint64_t,
                           unsigned char *,uint64_t);

struct row {
    const unsigned char *input;
    uint64_t size;
    uint64_t expected[7];
};

uint64_t copy_only(const unsigned char *p,uint64_t size,unsigned char *out,uint64_t room,
                   unsigned char *known,uint64_t bytes) {
    (void)p;
    (void)size;
    if (room!=56 || bytes!=56) return 1;
    memcpy(out,known,56);
    return 0;
}

uint64_t run(kernel fn,const struct row *rows,uint64_t n,uint64_t passes) {
    for (uint64_t j=0;j<passes;j++) {
        for (uint64_t i=0;i<n;i++) {
            const struct row *r=rows+i;
            uint64_t out[7]={0,0,0};
            uint64_t supplied[7];
            memcpy(supplied,r->expected,56);
            uint64_t status=fn(r->input,r->size,(unsigned char *)out,56,
                               (unsigned char *)supplied,56);
            if (status!=0 || memcmp(out,r->expected,56)!=0) return i+1;
        }
    }
    return 0;
}
