package lab.hepta.stem.fbx8d37;

import java.io.FileInputStream;

/** Desktop-only fixture check. This class is excluded from the APK. */
public final class Oracle {
    public static void main(String[] args) throws Exception {
        try (FileInputStream f=new FileInputStream(args[0])) {
            LabDigits d=new LabDigits(f);
            System.out.println("{"+d.readout+"}");
        }
    }
}
