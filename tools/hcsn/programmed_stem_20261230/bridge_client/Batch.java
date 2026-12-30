import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
// Test driver only. Not included in the device build.
public class Batch {
    public static void main(String[] args) throws Exception {
        DataInputStream in=new DataInputStream(System.in);
        int n=in.readInt();
        if (n<0 || n>4096) throw new IllegalArgumentException();
        for (int i=0;i<n;i++) {
            int size=in.readInt();
            if (size<0 || size>1500) throw new IllegalArgumentException();
            byte[] b=new byte[size];
            in.readFully(b);
            try {
                System.out.println(HeptaRows.evaluate(new ByteArrayInputStream(b)));
            } catch (java.io.EOFException | IllegalArgumentException expected) {
                System.out.println(HeptaRows.PRE+"false}");
            }
        }
        if (in.read()!=-1) throw new IllegalArgumentException();
    }
}
