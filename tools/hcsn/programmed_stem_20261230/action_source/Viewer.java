import java.io.*;
import java.nio.charset.StandardCharsets;
import javax.swing.*;

/** Headless, self-contained recipient. No OS input, network, external windows or files. */
final class Viewer {
    public static void main(String[] args) throws Exception {
        if(!java.awt.GraphicsEnvironment.isHeadless())throw new IllegalStateException();
        final JLabel[] view=new JLabel[1];
        SwingUtilities.invokeAndWait(()->view[0]=new JLabel());
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
        int count=0;
        for(String line;(line=in.readLine())!=null;){
            if(!line.matches("[0-9]{1,4}( [0-9]{1,4}){5}")||++count>5000)throw new IllegalStateException();
            String[] fields=line.split(" ");
            int slot=Integer.parseInt(fields[0]),q=Integer.parseInt(fields[1]),id=Integer.parseInt(fields[2]),
                secs=Integer.parseInt(fields[3]),fault=Integer.parseInt(fields[4]),preview=Integer.parseInt(fields[5]);
            if(slot<1||q<100||id<101||id>108||secs>128||fault>2||preview>1)throw new IllegalArgumentException();
            SwingUtilities.invokeAndWait(()->{
                JLabel target=view[0];
                String label=secs==0?"":q+" "+id+" "+secs;
                target.setVisible(preview==0);
                target.setText(fault==1?q+" "+id+" "+(secs+1):label);
                if(preview==1 && label.equals(target.getText()))target.setVisible(true);
                if(fault==2)target.setText(q+" "+id+" "+(secs+1));
                String actual=target.isVisible()?target.getText():"";
                System.out.println(slot+" "+(actual.isEmpty()?"0 0 0":actual));
            });
        }
    }
}
