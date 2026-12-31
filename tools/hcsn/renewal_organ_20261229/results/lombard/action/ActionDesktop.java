package org.hepta.chromaread;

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
public final class ActionDesktop extends Canvas implements PaletteBoard.Ink,PanelFlow.Surface,PaletteBoard.Store {
  final PaletteBoard app=new PaletteBoard(this);
  BufferedReader in;PrintWriter out;
  Graphics2D canvas;
  int presses,releases,reads;
  Throwable fault;
  ActionDesktop(Process p){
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
    String r=in.readLine();Grid.need(r!=null&&r.startsWith("OK"));return r.substring(2);
  }
  public String get(int row)throws Exception{return request("GET "+row);}
  public void commit(int row,String value)throws Exception{request("SAVE "+row+" "+value);}
  public void undo(int row,String value,boolean rollback)throws Exception{request((rollback?"ROLL ":"UNDO ")+row+" "+value);}
  public void open(int row,int length,int claim)throws Exception{app.open(row,length,claim);}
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
  public int[] capture(){
    BufferedImage frame=new BufferedImage(432,620,BufferedImage.TYPE_INT_ARGB);
    Graphics2D g=frame.createGraphics();
    try{
      g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,RenderingHints.VALUE_ANTIALIAS_ON);
      paint(g);reads++;
    }finally{g.dispose();}
    return frame.getRGB(0,0,432,620,null,0,432);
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
    GridDesktop media=new GridDesktop();
    byte[] source=Files.readAllBytes(Path.of(args[1])),ledger=Files.readAllBytes(Path.of(args[2]));
    Grid.Report report=Grid.consume(new ByteArrayInputStream(source),media);
    Grid.need(media.decoded==4&&media.frames==64&&media.n==4);
    PanelFlow.Job[] jobs=PanelFlow.propose(report.decoded,new ByteArrayInputStream(ledger));
    Process p=new ProcessBuilder(args[3],"-I","-B",args[4],"sqlite").redirectError(ProcessBuilder.Redirect.INHERIT).start();
    try{
      ActionDesktop win=new ActionDesktop(p);
      PanelFlow flow=new PanelFlow(win);
      String decision=flow.run(args[0],jobs);
      Grid.need(win.presses==flow.touches&&win.releases==win.presses&&win.reads==flow.shots);
      String digest=win.request("FINISH");
      Grid.need(p.waitFor(8,TimeUnit.SECONDS)&&p.exitValue()==0);
      System.out.println("state="+digest);
      System.out.println("phase="+args[0]);
      System.out.println("verdicts="+decision);
      System.out.println("counts="+flow.stats());
      System.out.println("decoded="+PanelFlow.hash(report.decoded.getBytes(StandardCharsets.US_ASCII)));
      System.out.println("packet="+PanelFlow.hash(source));
      System.out.println("order="+PanelFlow.hash(ledger));
      System.out.println("video="+media.n+"_"+media.frames+"_"+media.decoded);
      System.out.println("status=DESKTOP_AWT");
    }finally{p.destroyForcibly();}
  }
}
