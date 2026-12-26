// Exact histograms on the 48-node binary tree. Each direction has known population and width.
#include <algorithm>
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include "rank.hpp"

using namespace alphabet;
constexpr int users=48;
using Byte=std::uint8_t;
using Packet=std::array<Row,128>;
using Buffer=std::array<Byte,256>;
struct Pair { int fd[2]; };
static Pair host[users],edge[users];
static int population[users],d,batch;
static std::array<std::vector<Row>,users+1> dictionary;
static int parent(int id) { return (id-1)/2; }
static int child(int id,int k) { return 2*id+1+k; }
static int width(int n) { return dictionary[n].size()>256 ? 2:1; }

static bool put(int fd,const Packet& counts,int n) {
    Buffer frame;
    const int bytes=width(n);
    for (int i=0;i<batch;i++) {
        const int code=rank(counts[i],d);
        if (code<0 || code>=int(dictionary[n].size()) || dictionary[n][code]!=counts[i]) return false;
        frame[i*bytes]=Byte(code);
        if (bytes==2) frame[i*bytes+1]=Byte(code>>8);
    }
    int sent=0;
    while (sent<bytes*batch) {
        const int r=send(fd,frame.data()+sent,bytes*batch-sent,MSG_NOSIGNAL);
        if (r<0 && errno==EINTR) continue;
        if (r<=0) return false;
        sent+=r;
    }
    return true;
}

static bool read_all(int fd,Buffer& frame,int n) {
    int consumed=0;
    while (consumed<n) {
        const int r=read(fd,frame.data()+consumed,n-consumed);
        if (r<0 && errno==EINTR) continue;
        if (r<=0) return false;
        consumed+=r;
    }
    return true;
}

static bool get(int fd,Packet& counts,int n) {
    Buffer frame;
    const int bytes=width(n);
    if (!read_all(fd,frame,batch*bytes)) return false;
    for (int i=0;i<batch;i++) {
        const int code=int(frame[i*bytes])+(bytes==2 ? int(frame[i*bytes+1])*256:0);
        if (code>=int(dictionary[n].size())) return false;
        counts[i]=dictionary[n][code];
    }
    return true;
}

static void combine(Packet& dest,const Packet& extra) {
    for (int j=0;j<batch;j++)
        for (int k=0;k<d;k++) dest[j][k]+=extra[j][k];
}

static int run(int id,int rounds) {
    for (int i=0;i<users;i++) {
        close(host[i].fd[0]);
        if (i!=id) close(host[i].fd[1]);
        if (i) {
            if (id!=parent(i)) close(edge[i].fd[0]);
            if (id!=i) close(edge[i].fd[1]);
        }
    }
    const int owner=host[id].fd[1];
    for (int r=0;r<rounds;r++) {
        Buffer own;
        if (!read_all(owner,own,batch)) return 10;
        Packet total{},outside{},sub[2];
        for (int j=0;j<batch;j++) {
            if (own[j]>=d) return 11;
            total[j][own[j]]=1;
        }
        for (int k=0;k<2;k++) {
            const int h=child(id,k);
            if (h>=users) continue;
            if (!get(edge[h].fd[0],sub[k],population[h])) return 12;
            combine(total,sub[k]);
        }
        if (id) {
            if (!put(edge[id].fd[1],total,population[id]) ||
                !get(edge[id].fd[1],outside,users-population[id])) return 13;
            combine(total,outside);
        }
        for (int k=0;k<2;k++) {
            const int h=child(id,k);
            if (h>=users) continue;
            for (int j=0;j<batch;j++)
                for (int v=0;v<d;v++) sub[k][j][v]=total[j][v]-sub[k][j][v];
            if (!put(edge[h].fd[0],sub[k],users-population[h])) return 14;
        }
        for (int j=0;j<batch;j++) total[j][own[j]]--;
        if (!put(owner,total,users-1)) return 15;
    }
    return 0;
}

int main(int argc,char** argv) {
    if (argc!=4) return 1;
    const int rounds=std::atoi(argv[1]);
    batch=std::atoi(argv[2]);
    d=std::atoi(argv[3]);
    if (rounds<1 || rounds>7168 || (batch!=1 && batch!=16 && batch!=128) || d<2 || d>4) return 2;
    for (int i=users-1;i>=0;i--) {
        population[i]++;
        if (i) population[parent(i)]+=population[i];
        if (socketpair(AF_UNIX,SOCK_STREAM,0,host[i].fd)!=0) return 3;
        if (i && socketpair(AF_UNIX,SOCK_STREAM,0,edge[i].fd)!=0) return 4;
    }
    for (int n=1;n<users;n++) dictionary[n]=rows(n,d);
    pid_t workers[users];
    for (int i=0;i<users;i++) {
        const pid_t id=fork();
        if (id<0) return 5;
        if (id==0) _exit(run(i,rounds));
        workers[i]=id;
    }
    for (int i=0;i<users;i++) {
        close(host[i].fd[1]);
        if (i) {
            close(edge[i].fd[0]);
            close(edge[i].fd[1]);
        }
    }
    bool ok=true;
    for (int r=0;r<rounds && ok;r++) {
        Buffer row;
        for (int i=0;i<users && ok;i++) {
            ok=std::fread(row.data(),1,batch,stdin)==std::size_t(batch) &&
                *std::max_element(row.begin(),row.begin()+batch)<d;
            int written=0;
            while (ok && written<batch) {
                const int count=send(host[i].fd[0],row.data()+written,batch-written,MSG_NOSIGNAL);
                if (count<0 && errno==EINTR) continue;
                if (count<=0) ok=false;
                else written+=count;
            }
        }
        const int needed=width(users-1)*batch;
        for (int i=0;i<users && ok;i++)
            ok=read_all(host[i].fd[0],row,needed) &&
                std::fwrite(row.data(),1,needed,stdout)==std::size_t(needed);
    }
    for (int i=0;i<users;i++) close(host[i].fd[0]);
    for (int i=0;i<users;i++) {
        int status=0;
        if (waitpid(workers[i],&status,0)!=workers[i] || !WIFEXITED(status) || WEXITSTATUS(status)!=0)
            ok=false;
    }
    if (!ok || std::fgetc(stdin)!=EOF || std::fflush(stdout)!=0) return 6;
    return 0;
}
