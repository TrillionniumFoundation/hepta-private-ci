package android.net;
import java.io.*;
/** HOST-only original retained-server flow fixture, one accepted peer. */
public final class LocalServerSocket implements Closeable {
 public static LocalSocket next;public static int accepts,closes;
 public LocalServerSocket(String name)throws IOException{if(name==null||name.isEmpty())throw new IOException("HOST_EMPTY_SOCKET_NAME");}
 public LocalSocket accept()throws IOException{accepts++;if(next==null)throw new IOException("HOST_NO_SECOND_PEER");LocalSocket result=next;next=null;return result;}
 public void close(){closes++;}
}
