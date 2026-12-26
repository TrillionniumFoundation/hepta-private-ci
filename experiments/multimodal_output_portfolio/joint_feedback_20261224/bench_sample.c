#include <stdint.h>
#include <stddef.h>

typedef uint32_t u32;
typedef u32 (*draw_t)(u32,u32,u32,u32,u32,u32);

u32 direct(u32 left,u32 right,u32 best,u32 next,u32 third,u32 rank) {
    if (rank > 15) return 13;
    if (rank < 5) return rank;
    if (rank < 13) return best;
    if (rank == 14 || right > left) return next;
    return rank == 13 ? best : third;
}

static inline u32 select_word(int flag,u32 a,u32 b) {
    u32 mask = 0u - (u32)(flag != 0);
    return (mask & a) | (~mask & b);
}

u32 bits(u32 left,u32 right,u32 best,u32 next,u32 third,u32 rank) {
    u32 tail = select_word(rank == 13, best, third);
    u32 extra = select_word((rank == 14) | (right > left),next,tail);
    u32 chosen = select_word(rank < 13,best,extra);
    return select_word(rank > 15,13,select_word(rank < 5,rank,chosen));
}

static inline u32 from_costs(draw_t draw,const u32 *x) {
    u32 idx[] = {0,1,2,3,4};
    for (int k=0;k<3;k++) {
        for (int j=4;j>k;j--) {
            u32 a=idx[j-1],b=idx[j];
            int flip=x[a]>x[b];
            idx[j-1]=flip?b:a;
            idx[j]=flip?a:b;
        }
    }
    u32 i=idx[0],j=idx[1],k=idx[2];
    return draw(x[j]-x[i],x[k]-x[j],i,j,k,x[5]);
}

uint64_t sweep(draw_t draw,const u32 *data,u32 *out,size_t size,size_t repeats,int sort) {
    uint64_t total=0;
    for (size_t n=0;n<repeats;n++) {
        for (size_t i=0;i<size;i++) {
            const u32 *x=data+6*i;
            u32 y=sort?from_costs(draw,x):draw(x[0],x[1],x[2],x[3],x[4],x[5]);
            out[i]=y;
            total+=y;
        }
    }
    return total;
}
