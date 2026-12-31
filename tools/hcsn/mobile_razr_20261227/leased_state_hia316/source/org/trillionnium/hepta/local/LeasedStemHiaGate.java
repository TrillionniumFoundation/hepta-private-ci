package org.trillionnium.hepta.local;

import java.io.File;
import java.io.FileInputStream;
import java.io.ByteArrayOutputStream;
import java.security.MessageDigest;

/** Exact new HIA binary64 boundary. It has no model math, state commit or input API. */
final class LeasedStemHiaGate implements GeneralAppLeasedStemState.TensorFence {
    static final String ABI="hepta.hia.leased316-binary64-boundary.v1";
    static final String CORE_SHA="8c4440202770c65f3bfa38f2eeb2054a5eefd6a40cbdb4bf3cb4cccdcae21b6e";
    static final String CODE_SHA="cb5c756fca80149844093de0ffaa65fb1c8e706c2d15bcb9ecedb3e65db884ad";
    static final String LIBRARY_SHA="3bd6d71f607ff5fa3a66b1332ef7c2675a9ba6fcec299062ab1a8e959ac9fa96";
    static final int CODE_BYTES=5872,MAX_BYTES=2528;
    private static volatile boolean loaded;
    private final Thread owner=Thread.currentThread();
    private final long[] calls=new long[6];
    private LeasedStemHiaGate(){}
    private static native long checkNative(byte[] bytes,int kind);
    private static native byte[] loadedCodeNative();
    static synchronized LeasedStemHiaGate open(File library)throws Exception {
        if(library==null||!library.isFile()||!library.getAbsoluteFile().equals(library.getCanonicalFile()))
            throw new IllegalArgumentException("ordinary signed-App HIA316 library required");
        if(!hash(read(library,2*1024*1024)).equals(LIBRARY_SHA))
            throw new IllegalStateException("HIA316 library bytes changed");
        if(!loaded){
            try{System.load(library.getAbsolutePath());}
            catch(LinkageError e){throw new IllegalStateException("HIA316 native linkage failed",e);}
            requireCode();loaded=true;
        } else requireCode();
        return new LeasedStemHiaGate();
    }
    void requireIdentity(){
        if(!loaded||Thread.currentThread()!=owner)throw new IllegalStateException("HIA316 original worker required");
        requireCode();
    }
    @Override public void require(double[] values,int kind){
        requireIdentity();
        if(values==null||values.length>316||kind<0||kind>=6)
            throw new IllegalArgumentException("bounded HIA316 binary64 tensor kind required");
        byte[] raw=new byte[values.length*8];
        for(int i=0;i<values.length;i++){
            long bits=Double.doubleToRawLongBits(values[i]);
            for(int j=0;j<8;j++)raw[i*8+j]=(byte)(bits>>>(j*8));
        }
        calls[kind]++;
        long status=checkNative(raw,kind);
        if(status!=0)throw new IllegalStateException("HIA316_TENSOR_REFUSED_KIND_"+kind+"_STATUS_"+status);
    }
    long[] calls(){requireIdentity();return calls.clone();}
    private static void requireCode(){
        byte[] code;
        try{code=loadedCodeNative();}
        catch(LinkageError e){throw new IllegalStateException("HIA316 code identity entry unavailable",e);}
        if(code==null||code.length!=CODE_BYTES||!hash(code).equals(CODE_SHA))
            throw new IllegalStateException("HIA316 loaded program bytes differ");
    }
    private static byte[] read(File file,int limit)throws Exception {
        if(file.length()<1||file.length()>limit)throw new IllegalArgumentException("HIA316 file size");
        try(FileInputStream input=new FileInputStream(file);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buffer=new byte[8192];int count;
            while((count=input.read(buffer))!=-1){if(out.size()+count>limit)throw new IllegalArgumentException("HIA316 file bound");out.write(buffer,0,count);}
            return out.toByteArray();
        }
    }
    private static String hash(byte[] input){
        try{
            byte[] digest=MessageDigest.getInstance("SHA-256").digest(input);StringBuilder out=new StringBuilder(64);
            for(byte value:digest){out.append(Character.forDigit((value>>>4)&15,16));out.append(Character.forDigit(value&15,16));}
            return out.toString();
        }catch(java.security.NoSuchAlgorithmException impossible){throw new IllegalStateException(impossible);}
    }
}
