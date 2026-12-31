package org.hepta.chromaread;
import java.io.*;
import java.nio.file.*;
import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.util.concurrent.TimeUnit;

public class GridDesktop implements Grid.Backend {
  int decoded=0,frames=0,geometry=0,timing=0,n=0;
  public int[] still(byte[] bytes)throws IOException{
    BufferedImage x=ImageIO.read(new ByteArrayInputStream(bytes));
    Grid.need(x!=null&&x.getWidth()==320&&x.getHeight()==192);
    return x.getRGB(0,0,320,192,null,0,320);
  }
  static byte[] pipe(byte[] input,String... cmd)throws Exception{
    Process p=new ProcessBuilder(cmd).redirectError(ProcessBuilder.Redirect.DISCARD).start();
    try{
      try(OutputStream out=p.getOutputStream()){out.write(input);}
      byte[] data=p.getInputStream().readAllBytes();
      Grid.need(p.waitFor(15,TimeUnit.SECONDS)&&p.exitValue()==0);
      return data;
    }finally{p.destroyForcibly();}
  }
  public int film(byte[] x)throws Exception{
    n++;
    String stamp=new String(pipe(x,"ffprobe","-loglevel","error","-protocol_whitelist","pipe","-f","mov","-show_entries",
        "frame=best_effort_timestamp_time","-of","default=nw=1:nk=1","-i","pipe:0"),java.nio.charset.StandardCharsets.US_ASCII);
    String[] stamps=stamp.trim().split("\\s+");
    if(stamps.length!=16){timing++;return -1;}
    long[] times=new long[16];
    for(int i=0;i<16;i++){
      times[i]=Math.round(Double.parseDouble(stamps[i])*1.e6);
      if(Math.abs(times[i]-i*50000L)>=100){timing++;return -1;}
    }
    byte[] raw=pipe(x,"ffmpeg","-nostdin","-loglevel","error","-protocol_whitelist","pipe","-f","mov","-i","pipe:0",
                    "-an","-sn","-dn","-frames:v","17","-fps_mode","passthrough","-pix_fmt","yuv420p",
                    "-threads","1","-f","rawvideo","pipe:1");
    int count=Grid.W*Grid.H;Grid.need(raw.length==16*count*3/2);
    Grid.Path motion=new Grid.Path();int[] rgb=new int[count];
    for(int i=0;i<16;i++){
      int pos=i*count*3/2;
      for(int j=0;j<count;j++){
        int c=pos+count+(j/Grid.W/2)*(Grid.W/2)+(j%Grid.W/2);
        rgb[j]=Grid.rgb(raw[pos+j]&255,raw[c]&255,raw[c+count/4]&255);
      }
      frames++;
      try{motion.next(times[i],rgb);}catch(IllegalArgumentException bad){geometry++;return -1;}
    }
    int code=motion.result();if(code>=0)decoded++;
    return code;
  }
  public static void main(String[] args)throws Exception{
    GridDesktop consumer=new GridDesktop();
    ImageIO.setUseCache(false);
    byte[] bytes=Files.readAllBytes(Path.of(args[0]));
    Grid.Report report=Grid.consume(new ByteArrayInputStream(bytes),consumer);
    System.out.println(report.decoded);
    System.out.println(report.stats());
    System.out.println(consumer.n+"_"+consumer.frames+"_"+consumer.decoded+"_"+consumer.timing+"_"+consumer.geometry);
    try(DataInputStream in=new DataInputStream(new ByteArrayInputStream(bytes));
        DataOutputStream file=new DataOutputStream(new FileOutputStream(args[1]))){
      float[][] w=Grid.weights(in);
      int count=in.readInt();
      for(int i=0;i<count;i++){
        int role=in.readUnsignedByte();
        byte[] raw=new byte[in.readInt()];in.readFully(raw);
        if(role!=3)continue;
        try{
          double[] v=Grid.represent(Grid.wav(raw));double[] s=Grid.responses(w,v);
          for(double d:v)file.writeDouble(d);
          for(double d:s)file.writeDouble(d);
        }catch(IllegalArgumentException bad){}
      }
    }
  }
}
