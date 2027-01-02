package android.net;
import java.io.*;
/** HOST-only bounded in-memory peer; no OS socket is opened. */
public class LocalSocket implements Closeable {
 public final ByteArrayInputStream input;public final ByteArrayOutputStream written=new ByteArrayOutputStream();
 public final boolean failWrite;public volatile boolean closed,writeFailureObserved;public int closes,writeCalls;
 public LocalSocket(byte[] frame,boolean fail){input=new ByteArrayInputStream(frame);failWrite=fail;}
 public Credentials getPeerCredentials(){return new Credentials(27566,10481,10481);}
 public void setSoTimeout(int ms)throws IOException{if(ms<=0)throw new IOException("HOST_INVALID_TIMEOUT");}
 public InputStream getInputStream(){return input;}
 public OutputStream getOutputStream(){return new OutputStream(){public void write(int value)throws IOException{writeCalls++;if(failWrite){writeFailureObserved=true;throw new IOException("HOST_FRAME_WRITE_FAILURE");}written.write(value);}};}
 public void close()throws IOException{closed=true;closes++;}
}
