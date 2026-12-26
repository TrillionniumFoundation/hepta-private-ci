// A closed single-host emulator. Each worker sees one bit per panel and the
// subtree or complement counts on its own edges. No network or remote actions.
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <sys/socket.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

constexpr int n = 48;
constexpr int root = 0;
using Byte = std::uint8_t;
struct Pair { int ends[2]; };
static Pair host[n], edge[n];
static int size[n];

static int parent(int i) { return (i-1)/2; }
static int child(int i,int j) { return 2*i+1+j; }
static bool send_byte(int fd,int value) {
    if (value<0 || value>n) return false;
    Byte raw=Byte(value);
    for (;;) {
        const ssize_t sent=send(fd,&raw,1,MSG_NOSIGNAL);
        if (sent<0 && errno==EINTR) continue;
        return sent==1;
    }
}
static int receive(int fd,int limit) {
    Byte value=0;
    for (;;) {
        const ssize_t got=read(fd,&value,1);
        if (got<0 && errno==EINTR) continue;
        return got==1 && value<=limit?int(value):-1;
    }
}

static int node(int id,int batches) {
    const int control=host[id].ends[1];
    for (int i=0;i<n;i++) {
        close(host[i].ends[0]);
        if (id!=i) close(host[i].ends[1]);
        if (i!=root) {
            if (id!=parent(i)) close(edge[i].ends[0]);
            if (id!=i) close(edge[i].ends[1]);
        }
    }
    for (int k=0;k<batches;k++) {
        const int own=receive(control,1);
        if (own<0) return 10;
        int partial=own,counts[2]={0,0};
        for (int j=0;j<2;j++) {
            const int h=child(id,j);
            if (h>=n) continue;
            counts[j]=receive(edge[h].ends[0],size[h]);
            if (counts[j]<0) return 11;
            partial+=counts[j];
        }
        int total=partial;
        if (id!=root) {
            const int up=edge[id].ends[1];
            if (!send_byte(up,partial)) return 12;
            const int outside=receive(up,n-size[id]);
            if (outside<0) return 13;
            total+=outside;
        }
        for (int j=0;j<2;j++) {
            const int h=child(id,j);
            if (h<n && !send_byte(edge[h].ends[0],total-counts[j])) return 14;
        }
        if (!send_byte(control,total-own)) return 15;
    }
    return 0;
}

int main(int argc,char** argv) {
    if (argc!=2) return 1;
    const int batches=std::atoi(argv[1]);
    if (batches<1 || batches>10000) return 2;
    for (int i=n-1;i>=0;i--) {
        size[i]++;
        if (i!=root) size[parent(i)]+=size[i];
        if (socketpair(AF_UNIX,SOCK_STREAM,0,host[i].ends)!=0) return 3;
        if (i!=root && socketpair(AF_UNIX,SOCK_STREAM,0,edge[i].ends)!=0) return 4;
    }
    pid_t workers[n];
    for (int i=0;i<n;i++) {
        pid_t id=fork();
        if (id<0) return 5;
        if (id==0) _exit(node(i,batches));
        workers[i]=id;
    }
    for (int i=0;i<n;i++) {
        close(host[i].ends[1]);
        if (i!=root) {
            close(edge[i].ends[0]);
            close(edge[i].ends[1]);
        }
    }
    bool ok=true;
    for (int k=0;k<batches && ok;k++) {
        Byte frame[n];
        if (std::fread(frame,1,n,stdin)!=n) {ok=false;break;}
        int total=0;
        for (int i=0;i<n;i++) {
            if (frame[i]>1 || !send_byte(host[i].ends[0],frame[i])) {ok=false;break;}
            total+=frame[i];
        }
        for (int i=0;i<n && ok;i++) {
            const int count=receive(host[i].ends[0],n-1);
            if (count<0 || count!=total-frame[i]) {ok=false;break;}
            frame[i]=Byte(count);
        }
        if (ok && std::fwrite(frame,1,n,stdout)!=n) ok=false;
    }
    for (int i=0;i<n;i++) close(host[i].ends[0]);
    for (int i=0;i<n;i++) {
        int status=0;
        if (waitpid(workers[i],&status,0)!=workers[i] || !WIFEXITED(status) || WEXITSTATUS(status)!=0)
            ok=false;
    }
    if (!ok || std::fgetc(stdin)!=EOF || std::fflush(stdout)!=0) return 6;
    return 0;
}
