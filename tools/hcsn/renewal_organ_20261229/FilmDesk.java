package org.hepta.cinema;
import java.io.*;
public final class FilmDesk {
    public static void main(String[] args) throws Exception {
        Film f=new Film(new FileInputStream(args[0]));
        final DataOutputStream w=new DataOutputStream(new BufferedOutputStream(new FileOutputStream(args[1])));
        try {
            System.out.println(f.execute(0,null));
            System.out.println(f.execute(1,null));
            System.out.println(f.execute(2,new Film.Receiver(){
                public void accept(int row,int p,int[] t) throws Exception {
                    w.writeInt(row);w.writeInt(p);w.writeInt(t.length);
                    for(int v:t)w.writeInt(v);
                }
            }));
            System.out.println(f.execute(0,null));
        } finally {w.close();}
    }
}
