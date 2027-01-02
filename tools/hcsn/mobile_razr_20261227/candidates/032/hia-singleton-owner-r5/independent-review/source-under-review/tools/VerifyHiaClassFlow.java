import java.io.PrintWriter;
import java.io.StringWriter;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;
import jdk.internal.org.objectweb.asm.ClassReader;
import jdk.internal.org.objectweb.asm.util.CheckClassAdapter;

public final class VerifyHiaClassFlow {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("class candidate.jar android.jar required");
        URL[] urls = {Path.of(args[1]).toUri().toURL(), Path.of(args[2]).toUri().toURL()};
        try (URLClassLoader types = new URLClassLoader(urls, ClassLoader.getPlatformClassLoader())) {
            StringWriter errors = new StringWriter();
            CheckClassAdapter.verify(new ClassReader(Files.readAllBytes(Path.of(args[0]))), types, false, new PrintWriter(errors));
            if (!errors.toString().isEmpty()) throw new IllegalArgumentException(errors.toString());
            System.out.println("{\"asm_dataflow_passed\":true,\"android_execution\":false,\"phone_calls\":0}");
        }
    }
}
