package org.hepta.sixpanel;

import java.awt.*;
import java.awt.event.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

/** Local headless AWT test only. SQLite uses a dedicated private Python child. */
public final class SixDesktop extends Canvas implements SixBoard.Ink,SixFlow.Surface,SixBoard.Store {
  final SixBoard app=new SixBoard(this);
  BufferedReader in;PrintWriter out;
  Graphics2D canvas;
  int presses,releases,reads;
  Throwable fault;
  SixDesktop(Process p){
    in=new BufferedReader(new InputStreamReader(p.getInputStream(),StandardCharsets.US_ASCII));
    out=new PrintWriter(new OutputStreamWriter(p.getOutputStream(),StandardCharsets.US_ASCII),true);
    setSize(432,620);
    addMouseListener(new MouseAdapter(){
      public void mousePressed(MouseEvent e){presses++;app.press(e.getX(),e.getY());}
      public void mouseReleased(MouseEvent e){
        releases++;
        try{app.release(e.getX(),e.getY());}catch(Exception x){fault=x;}
      }
    });
  }
  String request(String line)throws IOException{
    out.println(line);
    String r=in.readLine();SixFlow.need(r!=null&&r.startsWith("OK"));return r.substring(2);
  }
  public String get(int row)throws Exception{return request("GET "+row);}
  public void change(int row,String value,int version,boolean rollback)throws Exception{
    request((rollback?"ROLL ":"NEXT ")+row+" "+version+" "+value);
  }
  public void open(int row,int claim)throws Exception{app.open(row,claim);}
  public void cover(boolean yes){app.cover(yes);}
  public void roll(){app.roll();}
  public void drop(){app.drop();}
  public void box(int x,int y,int w,int h,int r,int rgb){
    canvas.setColor(new Color(rgb));canvas.fillRoundRect(x,y,w,h,2*r,2*r);
  }
  public void text(String s,int x,int y,int size,int rgb){
    canvas.setFont(new Font("SansSerif",Font.PLAIN,size));canvas.setColor(new Color(rgb));
    canvas.drawString(s,x-canvas.getFontMetrics().stringWidth(s)/2,y);
  }
  public void paint(Graphics g){canvas=(Graphics2D)g;app.draw(this);canvas=null;}
  final BufferedImage frame=new BufferedImage(432,620,BufferedImage.TYPE_INT_ARGB);
  final int[] colors=new int[432*620];
  public int[] capture(){
    Graphics2D g=frame.createGraphics();
    try{
      g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
      paint(g);reads++;
    }finally{g.dispose();}
    return frame.getRGB(0,0,432,620,colors,0,432);
  }
  public void tap(int x,int y){
    long time=System.currentTimeMillis();
    for(int event:new int[]{MouseEvent.MOUSE_PRESSED,MouseEvent.MOUSE_RELEASED}){
      dispatchEvent(new MouseEvent(this,event,time,0,x,y,0,0,1,false,MouseEvent.BUTTON1));
      if(fault!=null)throw new IllegalStateException("private transaction",fault);
    }
  }
  public static void main(String[] args)throws Exception{
    ImageIO.setUseCache(false);
    byte[] source=Files.readAllBytes(Path.of(args[1])),ledger=Files.readAllBytes(Path.of(args[2]));
    SixFlow.Job[] jobs=SixFlow.decode(new ByteArrayInputStream(source),new ByteArrayInputStream(ledger));
    Process p=new ProcessBuilder(args[3],"-I","-B",args[4],"sqlite").redirectError(ProcessBuilder.Redirect.INHERIT).start();
    try{
      SixDesktop win=new SixDesktop(p);
      SixFlow flow=new SixFlow(win);
      flow.run(args[0],jobs);
      SixFlow.need(win.presses==flow.touches&&win.releases==win.presses&&win.reads==flow.shots);
      String digest=win.request("FINISH");
      SixFlow.need(p.waitFor(8,TimeUnit.SECONDS)&&p.exitValue()==0);
      System.out.println("state="+digest);
      System.out.println("phase="+args[0]);
      System.out.println("private_read="+flow.seen);
      System.out.println("counts="+flow.stats());
      System.out.println("packet="+SixFlow.hash(source));
      System.out.println("order="+SixFlow.hash(ledger));
      System.out.println("status=DESKTOP_AWT");
    }finally{p.destroyForcibly();}
  }
}
