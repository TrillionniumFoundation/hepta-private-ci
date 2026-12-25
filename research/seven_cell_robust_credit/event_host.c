/* Test-only Linux AMD64 caller. Arrays and library addresses come exclusively
 * from our fixed, verified input set. No untrusted ABI is exposed as a service. */
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>

typedef uint64_t (*Reg)(const uint8_t *, uint64_t, uint8_t *, uint64_t, uint8_t *, uint64_t);
typedef uint64_t (*Gate)(uint64_t, uint64_t, uint64_t);
typedef uint64_t (*TimeStep)(uint64_t, uint64_t, uint64_t, uint64_t);
typedef uint64_t (*Combined)(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
typedef struct { Reg reg; Gate gate; TimeStep time; Combined combined; } Api;
typedef struct { int64_t n, family, option, tau; } Path;
typedef struct { int32_t m, z, w, write; } Outcome;

static const int64_t H = INT64_C(134217728);
static const uint64_t MASK = (UINT64_C(1) << 29) - 1;
typedef struct { uint8_t bytes[68]; } State;
typedef struct { uint8_t pre[16], data[68], post[16]; } Protected;
typedef struct { uint8_t pre[16], data[88], post[16]; } Output;

static uint64_t load(const uint8_t *p, size_t i) {
    uint64_t v;
    memcpy(&v, p + i * 8, 8);
    return v;
}
static void store(uint8_t *p, size_t i, uint64_t v) {
    memcpy(p+i*8, &v, 8);
}
static void initial(State *s, uint64_t generation) {
    memset(s, 0, sizeof(*s));
    store(s->bytes, 0, 1);
    store(s->bytes, 1, 1);
    store(s->bytes, 2, generation);
    store(s->bytes, 3, 1);
}

/* Preserve both full inputs and validate all 88 returned bytes. */
static bool call(Reg f, State *s, uint64_t op, int32_t value, int32_t *read) {
    Protected source, command;
    Output output;
    memset(&source, 0xd3, sizeof(source));
    memset(&command, 0xd3, sizeof(command));
    memset(&output, 0xd3, sizeof(output));
    memset(output.data, 0x6d, 88);
    memcpy(source.data, s->bytes, 68);
    uint64_t revision = load(s->bytes, 4);
    uint64_t epoch = load(s->bytes, 3);
    uint64_t target = epoch + (op == 4);
    uint64_t present = load(s->bytes, 6);
    if ((op == 1 && present) || (op != 1 && op != 3 && op != 4)) return false;
    uint64_t header[8] = {1, op, load(s->bytes, 2), epoch, revision, revision+1, target, 0};
    memcpy(command.data, header, 64);
    memcpy(command.data+64, &value, 4);
    Protected before = source, request = command;
    Output expected;
    memset(&expected, 0xd3, sizeof(expected));
    memset(expected.data, 0, 88);
    uint8_t *next = expected.data+16;
    memcpy(next, s->bytes, 68);
    store(next, 3, target);
    store(next, 4, revision+1);
    store(next, 5, revision+1);
    if (op == 3) {
        store(expected.data, 0, present);
        store(expected.data, 1, epoch);
        memcpy(expected.data+84, s->bytes+64, 4);
    } else {
        store(next, 6, op == 1);
        memcpy(next+64, &value, 4);
    }
    uint64_t status = f(source.data,68,output.data,88,command.data,68);
    if (status != 88 || memcmp(&source,&before,sizeof(source)) ||
        memcmp(&command,&request,sizeof(command)) || memcmp(&output,&expected,sizeof(output)))
        return false;
    memcpy(s->bytes,output.data+16,68);
    if (read) memcpy(read,output.data+84,4);
    return true;
}

static bool update(Reg f, State *s, bool first, bool write, int32_t x, int32_t fixed, int32_t *actual) {
    int32_t original;
    if (first && !call(f,s,1,x,NULL)) return false;
    if (write && (!call(f,s+1,4,0,NULL) || !call(f,s+1,1,x,NULL))) return false;
    return call(f,s,3,0,&original) && original == fixed && call(f,s+1,3,0,actual);
}

/* mode 0 separate, 1 combined, 2 arithmetic control. All paths use HIA MEM. */
uint64_t evaluate_paths(const Api *api, uint64_t mode, const Path *paths, size_t count,
                        const int32_t *inputs, size_t length, Outcome *out) {
    if (!api || mode>2 || !paths || !inputs || !out || !api->reg || !api->time ||
        !api->gate || !api->combined || count>64 || length>64*640) return 0;
    size_t offset=0;
    for (size_t k=0; k<count; ++k) {
        int64_t n=paths[k].n, family=paths[k].family, option=paths[k].option, t=paths[k].tau;
        if (n<=0 || n>640 || (uint64_t)n>length-offset || t<1 || t>15 ||
            family<0 || family>2 || option<0 || option>2*H || (family==1 && !option)) return 0;
        State state[2];
        initial(state,7);
        initial(state+1,9);
        int64_t z=0,w=0,m=0;
        const int32_t first=inputs[offset];
        for (int64_t i=0;i<n;++i) {
            int32_t x=inputs[offset+i];
            if (x < -H || x > H) return 0;
            bool write=!i || !family || (family==1 && i%option==0);
            int64_t a=x,b=0;
            if (i && mode==1) {
                uint64_t radius=family==2 ? option : 2*H+write;
                uint64_t code=api->combined(x+H,m+H,z+H,w+H,t,radius);
                if (code>>59 || (int64_t)(code&MASK)>2*H || (int64_t)((code>>29)&MASK)>2*H) return 0;
                a=(int64_t)(code&MASK)-H;
                b=(int64_t)((code>>29)&MASK)-H;
                write=(code>>58)!=0;
            } else if (i && family==2) {
                if (mode==0) {
                    uint64_t flag=api->gate(x+H,m+H,option);
                    if (flag>1) return 0;
                    write=flag;
                } else {
                    write=(x>=m ? x-m : m-x)>option;
                }
            }
            int32_t latest;
            if (!update(api->reg,state,i==0,write,x,first,&latest) || latest!=(write ? x : m)) return 0;
            if (i && mode==0) {
                uint64_t u=api->time(z+H,latest+H,t,1),v=api->time(w+H,z+H,t,1);
                if (u>(uint64_t)(2*H) || v>(uint64_t)(2*H)) return 0;
                a=(int64_t)u-H;
                b=(int64_t)v-H;
            } else if (i && mode==2) {
                a=(t*z+latest)/(t+1);
                b=(t*w+z)/(t+1);
            }
            m=latest;
            z=a;
            w=b;
            out[offset+i]=(Outcome){latest,(int32_t)a,(int32_t)b,write};
        }
        offset+=(size_t)n;
    }
    return offset==length ? offset : 0;
}
