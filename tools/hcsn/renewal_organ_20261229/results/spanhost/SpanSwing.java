package org.hepta.gate;
import javax.swing.*;
import java.awt.*;
import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import static org.hepta.gate.ProcessField.*;

/** Real Swing action, private canvas, never connects to a screen. */
public final class SpanSwing{
    static String run(String[] args)throws Exception{
        byte[] weights=Files.readAllBytes(Paths.get(args[0])),bank=Files.readAllBytes(Paths.get(args[1]));
        String[] output={"No click"};
        JPanel p=new JPanel(new BorderLayout());p.setBackground(Color.WHITE);
        JTextField input=new JTextField(new String(Files.readAllBytes(Paths.get(args[2])),UTF).trim());
        JLabel answer=new JLabel("Pending",SwingConstants.CENTER);answer.setFont(new Font("Dialog",Font.BOLD,24));
        JTextArea history=new JTextArea(input.getText().replace('|','\n'));
        history.setFont(new Font("Dialog",Font.PLAIN,15));history.setEditable(false);
        JButton go=new JButton(args[4]);
        p.add(history,BorderLayout.CENTER);
        p.add(answer,BorderLayout.NORTH);
        p.add(go,BorderLayout.SOUTH);
        go.addActionListener(event->{
            try{
                SpanHost.Result r=SpanHost.invoke(new File(args[3]),weights,bank,(history.getText().replace('\n','|')+"\n").getBytes(UTF),args[4]);
                answer.setText(r.label);
                need(answer.getText().equals(r.label));
                output[0]=r.receipt;
            }catch(IllegalArgumentException e){answer.setText("Request rejected");output[0]="REJECTED";}
            catch(Exception e){throw new RuntimeException(e);}
        });
        go.doClick(0);
        p.setSize(560,485);p.doLayout();
        BufferedImage canvas=new BufferedImage(560,485,BufferedImage.TYPE_INT_ARGB);
        Graphics2D g=canvas.createGraphics();p.printAll(g);g.dispose();
        ByteBuffer raw=ByteBuffer.allocate(560*485*4);int nonwhite=0;
        for(int y=0;y<485;y++)for(int x=0;x<560;x++){
            int pixel=canvas.getRGB(x,y);raw.putInt(pixel);if(pixel!=-1)nonwhite++;
        }
        need(nonwhite>100&&answer.getWidth()>0&&answer.getHeight()>0);
        if(args.length==6)try(OutputStream out=Files.newOutputStream(Paths.get(args[5]),StandardOpenOption.CREATE_NEW)){
            need(javax.imageio.ImageIO.write(canvas,"png",out));
        }
        return output[0]+","+hash(answer.getText())+","+hash(raw.array());
    }
    public static void main(String[] args)throws Exception{
        if(!GraphicsEnvironment.isHeadless())throw new IllegalStateException();
        SwingUtilities.invokeAndWait(()->{try{System.out.println(run(args));}
             catch(Exception ex){throw new RuntimeException(ex);}});
        System.exit(0);
    }
}
