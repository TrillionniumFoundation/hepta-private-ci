// Linux/x86-64 measurement harness for fixed, public, local read partitions.
// Each scalar function is the externally built, digest-pinned HIA implementation.
#define _POSIX_C_SOURCE 200809L
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

enum { STATIONS=12, N=10199, COUNT=N*STATIONS, NA=10000001, P=1048576, ARMS=6 };
extern uint64_t niche_word(uint64_t, uint64_t);
extern uint64_t lag_shrink(uint64_t, uint64_t);
extern uint64_t lag_code(uint64_t, uint64_t);
typedef struct {
    uint32_t parent;
    uint8_t level[14];
    uint8_t lag[14];
    uint32_t words[140];
    uint32_t x[N+1];
} Station;
typedef struct { uint32_t index, side, present, value; } Row;
typedef struct { uint64_t reads, verified, positives, calls, high; } Tally;
static Station stations[STATIONS];
static uint8_t chosen[COUNT], frozen[ARMS][COUNT];
static Tally reference[ARMS];
static int fd[2];
static const uint32_t cuts[]={0,5000,10000,15000,25000,32000,38000,44000,50000,56000,
    62000,69000,75000,81000,87000,94000,100000,110000,122000,136000,150000,170000,
    195000,225000,260000,310000,400000,600000};

static void require(int ok) {
    if (!ok) {
        fputs("lookup, identity or numerical failure\n",stderr);
        exit(1);
    }
}

static uint64_t ns(void) {
    struct timespec t;
    require(clock_gettime(CLOCK_MONOTONIC,&t)==0);
    return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;
}

static unsigned locate(uint32_t x) {
    if(x==NA) return 27;
    unsigned lo=0,hi=27;
    while(lo+1<hi) {
        unsigned mid=(lo+hi)/2;
        if(cuts[mid]<=x) lo=mid;
        else hi=mid;
    }
    return lo;
}

static uint32_t resolve(unsigned bin,uint32_t x) {
    if(bin==27) return 0;
    uint32_t z=4*(x-cuts[bin])/(cuts[bin+1]-cuts[bin]);
    return z>3?3:z;
}

static uint32_t change(uint32_t a,uint32_t b) {
    if(a==NA||b==NA) return 3;
    if(a>=b+5000) return 0;
    return b>=a+5000?2:1;
}

static unsigned decide(const Station *s,unsigned arm,unsigned i,Tally *sum) {
    uint32_t x=s->x[i+1];
    unsigned bin=locate(x);
    if(arm==0) return (s->parent>>bin)&1u;
    if(arm==5) {
        uint64_t parent=niche_word(s->words[bin],0);
        uint64_t code=lag_code(s->x[i],x);
        require(parent!=UINT64_MAX&&code<=3);
        uint64_t answer=lag_shrink(s->words[28+4*bin+code],parent>>32);
        require(answer<=P);
        sum->calls+=3;
        return answer>=P/2;
    }
    const uint8_t *table=arm==1?s->level:s->lag;
    uint32_t mask=(table[bin/2]>>(4*(bin%2)))&15u;
    if(arm!=2&&(mask==0||mask==15)) return mask&1u;
    uint64_t code;
    if(arm==1) code=resolve(bin,x);
    else if(arm==4) code=change(s->x[i],x);
    else {
        code=lag_code(s->x[i],x);
        require(code<=3);
        sum->calls++;
    }
    return (mask>>code)&1u;
}

static void lookup(unsigned i,unsigned first,Tally *sum) {
    for(unsigned j=0;j<2;++j) {
        unsigned a=first^j;
        Row rec;
        ssize_t k=pread(fd[a],&rec,sizeof(rec),(off_t)i*sizeof(rec));
        require(k==(ssize_t)sizeof(rec)&&rec.index==i&&rec.side==a&&rec.present<=1);
        sum->reads++;
        if(rec.present) {
            require(rec.value<NA&&((rec.value>=75000)==a));
            sum->verified++;
            sum->positives+=a;
            return;
        }
        require(rec.value==NA);
    }
}

__attribute__((noinline)) static Tally sweep(unsigned arm,int io) {
    Tally t={0};
    for(unsigned a=0;a<STATIONS;++a) {
        const Station *s=&stations[a];
        for(unsigned j=0;j<N;++j) {
            unsigned k=N*a+j;
            unsigned choice=decide(s,arm,j,&t);
            chosen[k]=(uint8_t)choice;
            t.high+=choice;
            if(io) lookup(k,choice,&t);
        }
    }
    return t;
}

static void measure(unsigned arm,int io,int round) {
    unsigned reps=io?1:16;
    Tally t={0};
    uint64_t start=ns();
    for(unsigned j=0;j<reps;++j) {
        t=sweep(arm,io);
        __asm__ volatile ("" : : "m"(t), "m"(chosen) : "memory");
    }
    uint64_t elapsed=ns()-start;
    if(round<0) {
        if(!io) memcpy(frozen[arm],chosen,COUNT);
        else require(memcmp(frozen[arm],chosen,COUNT)==0);
        reference[arm]=t;
    } else {
        Tally r=reference[arm];
        require(memcmp(frozen[arm],chosen,COUNT)==0&&t.reads==r.reads&&t.verified==r.verified&&
                t.positives==r.positives&&t.high==r.high&&t.calls==r.calls);
    }
    printf("%d %d %u %u %lu %lu %lu %lu %lu %lu\n",io,round,arm,reps,
           elapsed,t.reads,t.verified,t.positives,t.calls,t.high);
}

int main(void) {
    _Static_assert(sizeof(Row)==16&&sizeof(Station)==32+4*140+4*(N+1),"layout");
    FILE *input=fopen("station.bin","rb");
    require(input&&fread(stations,sizeof(Station),STATIONS,input)==STATIONS);
    require(fgetc(input)==EOF&&ferror(input)==0&&fclose(input)==0);
    for(int a=0;a<STATIONS;++a)
        for(unsigned j=0;j<=N;++j) require(stations[a].x[j]<=NA);
    fd[0]=open("low.bin",O_RDONLY);
    fd[1]=open("high.bin",O_RDONLY);
    require(fd[0]>=0&&fd[1]>=0);
    for(int io=0;io<2;++io) {
        for(unsigned a=0;a<ARMS;++a) measure(a,io,-1);
        for(int round=0;round<36;++round) {
            for(unsigned j=0;j<ARMS;++j) {
                unsigned a=((unsigned)round+(round/6%2?5-j:j))%ARMS;
                measure(a,io,round);
            }
        }
    }
    require(close(fd[0])==0&&close(fd[1])==0);
    FILE *out=fopen("actions.bin","wbx");
    require(out&&fwrite(frozen,COUNT,ARMS,out)==ARMS&&fclose(out)==0);
    return 0;
}
