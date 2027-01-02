package android.net;
public final class Credentials {private final int pid,uid,gid;public Credentials(int p,int u,int g){pid=p;uid=u;gid=g;}public int getPid(){return pid;}public int getUid(){return uid;}public int getGid(){return gid;}}
