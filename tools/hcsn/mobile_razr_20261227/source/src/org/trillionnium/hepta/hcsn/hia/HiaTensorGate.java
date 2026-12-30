package org.trillionnium.hepta.hcsn.hia;
import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.security.MessageDigest;
import java.util.concurrent.atomic.AtomicLong;

/** Explicit JNI entry to one pinned compiled HIA program; no tool authority. */
public final class HiaTensorGate {
    public static final int FEATURES=0, STATE=1, HEADS=2;
    public static final String CORE_SHA256="c70f2f382bfb773e1e20966c85cfda3415303a6f57f4bf0be1959957f022b9ad";
    public static final String LIBRARY_SHA256="5b49f47f64354641ab18527358d4c5f82b3f69a345a6253bf8c25b4cc4ad415a";
    public static final String CODE_SHA256="a7577f606a6b2dff04a95147f583586dbbf1f9002c3ae997c9def92114cd0adc";
    private static volatile String librarySha,codeSha;
    private static final AtomicLong calls=new AtomicLong();
    private HiaTensorGate() {}
    private static native long checkNative(byte[] input,int kind);
    private static native byte[] loadedCodeNative();
    public static synchronized void load(File library,String expectedLibrary,String expectedCode) throws Exception {
        requireSha(expectedLibrary);requireSha(expectedCode);
        if(librarySha!=null) {
            if(!librarySha.equals(expectedLibrary)||!codeSha.equals(expectedCode))throw new IllegalStateException("HIA artifact already bound");
            verifyLoadedCode();return;
        }
        if(!library.isFile()||!library.getAbsoluteFile().equals(library.getCanonicalFile())||library.length()<1||library.length()>2*1024*1024)
            throw new IllegalArgumentException("bounded ordinary HIA library required");
        if(!hash(read(library,2*1024*1024)).equals(expectedLibrary))throw new IllegalArgumentException("HIA library SHA differs");
        System.load(library.getAbsolutePath());
        byte[] code=loadedCodeNative();
        if(code==null||code.length!=4148||!hash(code).equals(expectedCode))throw new IllegalStateException("loaded HIA code differs");
        codeSha=expectedCode;librarySha=expectedLibrary;
    }
    public static void verifyLoadedCode() throws Exception {
        if(librarySha==null)throw new IllegalStateException("HIA artifact not loaded");
        byte[] code=loadedCodeNative();
        if(code==null||code.length!=4148||!hash(code).equals(codeSha))throw new IllegalStateException("loaded HIA code changed");
    }
    public static long calls(){return calls.get();}
    public static long checkRaw(byte[] bytes,int kind) {
        if(librarySha==null)throw new IllegalStateException("HIA artifact not loaded");
        calls.incrementAndGet();return checkNative(bytes,kind);
    }
    public static void require(float[] values,int kind) {
        if(values==null)throw new IllegalArgumentException("null tensor");
        if(values.length>64)throw new IllegalArgumentException("tensor exceeds original extent");
        byte[] bytes=new byte[values.length*4];
        for(int i=0;i<values.length;i++){int bits=Float.floatToRawIntBits(values[i]);for(int j=0;j<4;j++)bytes[i*4+j]=(byte)(bits>>>(j*8));}
        long status=checkRaw(bytes,kind);
        if(status!=0)throw new IllegalArgumentException("HIA tensor refused kind="+kind+" status="+status);
    }
    public static String hash(byte[] bytes) throws Exception {
        byte[] h=MessageDigest.getInstance("SHA-256").digest(bytes);StringBuilder text=new StringBuilder(64);
        for(byte b:h){text.append(Character.forDigit((b>>>4)&15,16));text.append(Character.forDigit(b&15,16));}return text.toString();
    }
    public static byte[] read(File file,int maximum) throws Exception {
        try(FileInputStream input=new FileInputStream(file);ByteArrayOutputStream output=new ByteArrayOutputStream()) {
            byte[] buffer=new byte[8192];int n;while((n=input.read(buffer))!=-1){if(output.size()+n>maximum)throw new IllegalArgumentException("file bound");output.write(buffer,0,n);}return output.toByteArray();
        }
    }
    private static void requireSha(String s){if(s==null||!s.matches("[0-9a-f]{64}"))throw new IllegalArgumentException("artifact SHA required");}
}
