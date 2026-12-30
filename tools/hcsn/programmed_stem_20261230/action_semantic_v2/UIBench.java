import javax.swing.*;
import java.awt.*;
import java.awt.event.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.charset.StandardCharsets;

/** Closed, headless instrument. It accepts only -1 or the index of a returned button.
 *  The observed tree and the application listener are deliberately distinct. */
public final class UIBench {
    static final String[][] SCENES = {
        {"Clock","Stopwatch","Timer"},
        {"Clock","Stopwatch","Timer"},
        {"Dismiss","Complete","Edit"},
        {"Clock","Timer","Timer","Stopwatch"},
        {"Clock","Timer"},
        {"Clock","Stopwatch","Timer"},
        {"Dismiss","Complete","Edit"},
        {"No","Yes"},
        {"Cancel","Delete"}
    };
    final JPanel surface = new JPanel(null);
    final JLabel page = new JLabel("home");
    final JButton reset = new JButton("Back");
    final BufferedImage picture = new BufferedImage(480,400,BufferedImage.TYPE_INT_RGB);
    final BufferedReader reader = new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
    int events;
    UIBench() {
        surface.setSize(480,400);
        page.setBounds(16,332,130,46);
        reset.setBounds(310,332,148,46);
        reset.addActionListener(e -> page.setText("home"));
    }
    static void need(boolean yes) {if (!yes) throw new IllegalArgumentException("invalid UI state");}
    static void tap(JButton b,int x,int y) {
        for (int id : new int[]{MouseEvent.MOUSE_PRESSED,MouseEvent.MOUSE_RELEASED})
            b.dispatchEvent(new MouseEvent(b,id,1L,0,x,y,1,false,MouseEvent.BUTTON1));
    }
    String render(int scene,int shift,boolean hidden) {
        String[] labels=SCENES[scene];
        surface.removeAll();
        surface.add(page);surface.add(reset);
        StringBuilder out=new StringBuilder();
        for (int j=0;j<labels.length;j++) {
            int k=(j+shift)%labels.length;
            String title=labels[k];
            String listener=labels[(k+(hidden?1:0))%labels.length];
            JButton b=new JButton(title);
            b.setBounds(16,16+74*j,442,56);
            b.addActionListener(e->{events++;page.setText(listener);});
            surface.add(b);
            Rectangle r=b.getBounds();
            if (j>0) out.append("|");
            out.append(b.getText()).append(",").append(r.x).append(",").append(r.y)
                .append(",").append(r.x+r.width).append(",").append(r.y+r.height);
        }
        Graphics2D g=picture.createGraphics();surface.printAll(g);g.dispose();
        return out.toString();
    }
    void study() throws IOException {
        for (int scene=0;scene<SCENES.length;scene++) for (int shift=0;shift<3;shift++)
        for (int mode=0;mode<4;mode++) {
            need(page.getText().equals("home"));
            System.out.println(render(scene,shift,false));
            System.out.println(render(scene,shift+((mode==1 || mode==2)?1:0),mode==3));
            System.out.flush();
            String s=reader.readLine();
            need(s!=null && s.matches("-1|[0-3]"));
            int i=Integer.parseInt(s),before=events;
            if (i>=0) {
                need(scene<3 && i<SCENES[scene].length);
                int x=237,y=44+74*i;
                Component b=SwingUtilities.getDeepestComponentAt(surface,x,y);
                need(b instanceof JButton && b!=reset);
                tap((JButton)b,x-b.getX(),y-b.getY());
            }
            String actual=page.getText();
            need(events-before==(i<0?0:1));
            if(i>=0) tap(reset,20,20);
            need(page.getText().equals("home"));
            System.out.println(actual+","+page.getText());
            System.out.flush();
        }
    }
    public static void main(String[] args) throws Exception {
        need(args.length==0 && GraphicsEnvironment.isHeadless());
        SwingUtilities.invokeAndWait(()->{try{new UIBench().study();}catch(IOException ex){throw new UncheckedIOException(ex);}});
    }
}
