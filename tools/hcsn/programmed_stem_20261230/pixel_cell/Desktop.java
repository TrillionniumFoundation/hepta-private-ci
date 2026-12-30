package lab.hepta.eye;
import java.awt.Color;
import java.awt.Component;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.image.BufferedImage;
import java.awt.event.MouseEvent;
import javax.swing.JButton;
import javax.swing.JPanel;
import javax.swing.SwingUtilities;
import java.awt.event.ActionEvent;
import java.awt.event.ActionListener;

/** Only in-memory Swing events. No external windows or global input. */
public final class Desktop extends JPanel implements Lab.Surface {
    private static final long serialVersionUID=1L;
    private Lab lab;
    private final BufferedImage image=new BufferedImage(160,200,BufferedImage.TYPE_INT_ARGB);
    private final class Tile extends JButton implements ActionListener {
        private static final long serialVersionUID=1L;
        final int cell;
        Tile(int pos) {
            cell=pos;
            setBounds((pos%4)*40,80+(pos/4)*40,40,40);
            setFocusable(false);
            setBorderPainted(false);
            setContentAreaFilled(false);
            addActionListener(this);
        }
        public void actionPerformed(ActionEvent e){lab.hit(cell);}
        @Override protected void paintComponent(Graphics g){display(g,lab.glyph(cell+5),0,0);}
    }
    private Desktop() {
        setLayout(null);
        setSize(160,200);
        for (int k=0;k<12;k++) add(new Tile(k));
    }
    static void display(Graphics g,long mask,int x,int y) {
        g.setColor(new Color(0x203245));
        g.fillRect(x+1,y+1,38,38);
        g.setColor(new Color(0xd9f1ff));
        for(int i=0;i<35;i++) if ((mask>>(34-i)&1)!=0)
            g.fillRect(x+10+4*(i%5),y+6+4*(i/5),4,4);
    }
    @Override protected void paintComponent(Graphics g) {
        g.setColor(Color.BLACK); g.fillRect(0,0,160,200);
        display(g,lab.glyph(0),40,0);
        for(int k=0;k<4;k++) display(g,lab.glyph(1+k),40*k,40);
    }
    public void show(Lab t){this.lab=t;}
    public void capture(int[] out){
        Graphics2D g=image.createGraphics();
        try {paint(g);} finally {g.dispose();}
        image.getRGB(0,0,160,200,out,0,160);
    }
    public void press(int x,int y) {
        Lab.need(!isDisplayable() && getParent()==null && SwingUtilities.isEventDispatchThread());
        Component c=getComponentAt(x,y);
        Lab.need(c instanceof Tile);
        for (int id:new int[]{MouseEvent.MOUSE_PRESSED,MouseEvent.MOUSE_RELEASED}) {
            c.dispatchEvent(new MouseEvent(c,id,10L,0,x-c.getX(),y-c.getY(),1,false,MouseEvent.BUTTON1));
        }
    }
    public static void main(String[] args) throws Exception {
        if (!"true".equals(System.getProperty("java.awt.headless")) || args.length!=2)
            throw new IllegalArgumentException();
        long seed=Long.parseLong(args[0]);
        boolean compact="small".equals(args[1]);
        SwingUtilities.invokeAndWait(()->System.out.println(Lab.suite(new Desktop(),seed,compact)));
    }
}
