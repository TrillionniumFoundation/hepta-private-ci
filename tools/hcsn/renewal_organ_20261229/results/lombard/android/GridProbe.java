package org.hepta.chromaread;

import android.app.Activity;
import android.app.Instrumentation;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.ImageFormat;
import android.graphics.Rect;
import android.media.Image;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaDataSource;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMetadataRetriever;
import android.os.Bundle;
import android.os.SystemClock;
import java.io.*;
import java.nio.ByteBuffer;
import java.security.DigestInputStream;
import java.security.MessageDigest;

/** All media is generated, private, in memory, and test-only. No external URL or file paths. */
public final class GridProbe extends Instrumentation {
  static void require(boolean ok){if(!ok)throw new IllegalArgumentException("media");}
  static final class Bytes extends MediaDataSource {
    private final byte[] data;
    Bytes(byte[] x){data=x;}
    @Override public int readAt(long where,byte[] out,int offset,int len){
      if(where<0||where>=data.length)return -1;
      int n=Math.min(len,data.length-(int)where);
      if(n>0)System.arraycopy(data,(int)where,out,offset,n);
      return n;
    }
    @Override public long getSize(){return data.length;}
    @Override public void close(){}
  }
  static int[] pixels(Bitmap b){
    require(b!=null);
    try{
      require(b.getWidth()==Grid.W&&b.getHeight()==Grid.H);
      int[] argb=new int[Grid.W*Grid.H];b.getPixels(argb,0,Grid.W,0,0,Grid.W,Grid.H);
      return argb;
    }finally{b.recycle();}
  }
  static int[] yuv(Image image){
    require(image.getFormat()==ImageFormat.YUV_420_888);
    Rect box=image.getCropRect();
    require(box.width()==Grid.W&&box.height()==Grid.H);
    Image.Plane[] p=image.getPlanes();
    require(p.length==3);
    ByteBuffer y=p[0].getBuffer(),u=p[1].getBuffer(),v=p[2].getBuffer();
    int yr=p[0].getRowStride(),ur=p[1].getRowStride(),vr=p[2].getRowStride();
    int yp=p[0].getPixelStride(),up=p[1].getPixelStride(),vp=p[2].getPixelStride();
    int[] argb=new int[Grid.W*Grid.H];
    for(int i=0;i<Grid.H;i++){
      int iy=box.top+i;
      int dy=y.position()+iy*yr,du=u.position()+(iy>>1)*ur,dv=v.position()+(iy>>1)*vr;
      for(int j=0;j<Grid.W;j++){
        int ix=box.left+j;
        argb[i*Grid.W+j]=Grid.rgb(y.get(dy+ix*yp)&255,u.get(du+(ix>>1)*up)&255,v.get(dv+(ix>>1)*vp)&255);
      }
    }
    return argb;
  }
  static String software(){
    String name=null;
    for(MediaCodecInfo info:new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()){
      if(info.isEncoder()||!info.isSoftwareOnly())continue;
      for(String type:info.getSupportedTypes())if(type.equalsIgnoreCase("video/avc")){
        if(info.getName().equals("c2.android.avc.decoder"))return info.getName();
        if(name==null)name=info.getName();
      }
    }
    return name;
  }
  static final class Reader implements Grid.Backend {
    final boolean hardwareIndependent;
    final String codec;
    int pngCount,streams,decoded,prefixRejected,full,failures,geometry,timing;
    String stage="none";
    Reader(boolean main,String name){hardwareIndependent=main;codec=name;}
    public int[] still(byte[] bytes){
      BitmapFactory.Options opts=new BitmapFactory.Options();
      opts.inPreferredConfig=Bitmap.Config.ARGB_8888;opts.inScaled=false;
      int[] p=pixels(BitmapFactory.decodeByteArray(bytes,0,bytes.length,opts));pngCount++;
      return p;
    }
    public int film(byte[] bytes)throws Exception{
      streams++;
      stage="container";
      try(Bytes src=new Bytes(bytes)){
        MediaExtractor reader=new MediaExtractor();
        try{
          reader.setDataSource(src);require(reader.getTrackCount()==1);
          MediaFormat f=reader.getTrackFormat(0);
          require("video/avc".equals(f.getString(MediaFormat.KEY_MIME)));
          require(f.getInteger(MediaFormat.KEY_WIDTH)==Grid.W&&f.getInteger(MediaFormat.KEY_HEIGHT)==Grid.H);
          reader.selectTrack(0);
          if(hardwareIndependent)return codecPath(f,reader);
          int count=0;
          while(reader.getSampleTime()>=0){
            stage="timing";
            require(count<16&&Math.abs(reader.getSampleTime()-count*50000L)<100);
            count++;
            if(!reader.advance())break;
          }
          require(count==16);
          return retriever(bytes);
        }finally{reader.release();}
      }catch(Exception e){
        if("timing".equals(stage))timing++;
        else if("geometry".equals(stage))geometry++;
        else if("container".equals(stage))prefixRejected++;
        else failures++;
        return -1;
      }
    }
    int codecPath(MediaFormat f,MediaExtractor input)throws Exception{
      stage="codec";require(codec!=null);
      f.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
      MediaCodec c=MediaCodec.createByCodecName(codec);
      try{
        c.configure(f,null,null,0);c.start();
        try{
          boolean eof=false,done=false;
          final MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
          Grid.Path clock=new Grid.Path();
          long start=SystemClock.elapsedRealtime();
          int written=0;
          while(!done){
            stage="codec";require(SystemClock.elapsedRealtime()-start<4000);
            if(!eof){
              int key=c.dequeueInputBuffer(5000);
              if(key>=0){
                ByteBuffer b=c.getInputBuffer(key);require(b!=null);b.clear();
                int size=input.readSampleData(b,0);
                if(size<0){
                  c.queueInputBuffer(key,0,0,0,MediaCodec.BUFFER_FLAG_END_OF_STREAM);eof=true;
                }else{
                  long us=input.getSampleTime();
                  stage="timing";require(written<16&&Math.abs(us-written*50000L)<100);
                  stage="codec";c.queueInputBuffer(key,0,size,us,0);written++;input.advance();
                }
              }
            }
            int ix=c.dequeueOutputBuffer(info,5000);
            if(ix>=0){
              try{
                if(info.size>0&&(info.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){
                  Image frame=c.getOutputImage(ix);require(frame!=null);
                  try{
                    int[] argb=yuv(frame);decoded++;
                    stage="timing";require(Math.abs(info.presentationTimeUs-clock.frames*50000L)<100);
                    stage="geometry";clock.next(info.presentationTimeUs,argb);
                  }finally{frame.close();}
                }
                done=(info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0;
              }finally{c.releaseOutputBuffer(ix,false);}
            }
          }
          stage="timing";require(written==16&&clock.frames==16);
          stage="geometry";int res=clock.result();require(res>=0);full++;
          return res;
        }finally{c.stop();}
      }finally{c.release();}
    }
    int retriever(byte[] bytes)throws Exception{
      stage="retriever";
      try(Bytes data=new Bytes(bytes)){
        MediaMetadataRetriever mm=new MediaMetadataRetriever();
        try{
          mm.setDataSource(data);
          Grid.Path clock=new Grid.Path();
          for(int i=0;i<16;i++){
            stage="retriever";
            Bitmap b=mm.getFrameAtTime(i*50000L,MediaMetadataRetriever.OPTION_CLOSEST);
            int[] argb=pixels(b);decoded++;
            stage="geometry";clock.next(i*50000L,argb);
          }
          int res=clock.result();require(res>=0);full++;
          return res;
        }finally{mm.release();}
      }
    }
    String stats(){return pngCount+"_"+streams+"_"+decoded+"_"+full+"_"+prefixRejected+"_"+timing+"_"+geometry+"_"+failures;}
  }
  static String hex(byte[] value){
    StringBuilder out=new StringBuilder();
    for(byte x:value)out.append(Integer.toHexString((x&255)|256).substring(1));
    return out.toString();
  }
  void runRoute(boolean direct,String codec,Bundle out)throws Exception{
    String p=direct?"":"alt_";
    Reader r=new Reader(direct,codec);
    MessageDigest dg=MessageDigest.getInstance("SHA-256");
    long t=SystemClock.elapsedRealtime();
    try(InputStream src=getTargetContext().getAssets().open("packet.bin");
        DigestInputStream stream=new DigestInputStream(src,dg)){
      Grid.Report report=Grid.consume(stream,r);
      out.putString(p+"packet",hex(dg.digest()));
      out.putString(p+"decoded",report.decoded);
      out.putString(p+"stats",report.stats());
      out.putString(p+"media",r.stats());
      out.putString(p+"ms",Long.toString(SystemClock.elapsedRealtime()-t));
    }
  }
  @Override public void onCreate(Bundle args){super.onCreate(args);start();}
  @Override public void onStart(){
    Bundle out=new Bundle();int result=Activity.RESULT_CANCELED;
    try{
      String name=software();
      out.putString("software",name==null?"0":"1");
      runRoute(true,name,out);
      runRoute(false,null,out);
      out.putString("status","VERIFIED");
      result=Activity.RESULT_OK;
    }catch(Exception e){out.putString("failure",e.getClass().getSimpleName());}
    finish(result,out);
  }
}
