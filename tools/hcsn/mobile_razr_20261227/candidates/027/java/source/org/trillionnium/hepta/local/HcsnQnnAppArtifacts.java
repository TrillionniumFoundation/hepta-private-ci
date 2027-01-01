package org.trillionnium.hepta.local;

import android.app.Application;
import android.content.Context;
import android.os.Process;
import android.os.SystemClock;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnQnnReceipts;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedNpuProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuBusinessProvider;

/** Six exact same-version artifacts, plus a JNI identity embedded in this signed APK.
 * No external paths, downloads, vendor QNN substitution or linker-namespace changes. */
final class HcsnQnnAppArtifacts {
    static final String MANIFEST_ASSET="assets/hcsn/qnn-app-artifacts.v1.json";
    static final String JNI_NAME="libhepta_qnn_app.so";
    private static final String[][] SDK={
        {"arm64","libQnnHtp.so","2465168","976c165553748118106773ac3db94f896806c39f49577eb8c95d70c2352bdcb7"},
        {"arm64","libQnnHtpPrepare.so","69147960","c4535509766ec0e47969a41541d8301907de734529b620381a7d49fa562383db"},
        {"arm64","libQnnHtpV79Stub.so","713912","e1f604549d645b3c71280a8bed83a71796bc5928013839a837023ddd695c83ce"},
        {"arm64","libQnnSystem.so","2549880","57ee2bb5c0042a5bb212e79ab185915b3eba07d469ab09725529210b4a11b84b"},
        {"dsp","libQnnHtpV79.so","12455388","df08dd31e5cb9d257d8afcf9ff3b542cf93bf0e05a16262f37e893bbb110a9d8"},
        {"dsp","libQnnHtpV79Skel.so","9452344","73ef9a1740e89e6abb858bee54b19f0d6c2a1f26a64399a14d51609d94ed8bc1"}};
    final File nativeDirectory,dspDirectory,jniFile;
    final HiaCheckedNpuProvider.Identity identity;
    final String apkSha256,manifestSha256,processName;
    final int uid,pid;
    private final File[] pinnedFiles;
    private final StructStat[] pinnedStats;
    private static volatile String loadedJniSha;
    private static boolean legacyJniLoadAttempted,htpJniLoadAttempted;
    private static String loadedHtpJniSha;
    private static LeasedHtpProcessLease activeHtpLease;

    /** In-process capability backed by the original process-global model slot. */
    static final class LeasedHtpProcessLease {
        private final LocalModelEngine.TaskExternalLease original;
        private final Thread owner=Thread.currentThread();
        private org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpDense holder;
        private boolean released;
        private LeasedHtpProcessLease(LocalModelEngine.TaskExternalLease original){this.original=original;}
        private void owner(){
            need(owner==Thread.currentThread(),"HTP process lease requires original worker");
        }
        void requireActive(LocalModelEngine.TaskExternalLease expected){
            synchronized(HcsnQnnAppArtifacts.class){
                owner();need(!released&&activeHtpLease==this&&original==expected&&original.current()
                        &&!original.isCancellationRequested(),"original HTP process/model lease is not current");
            }
        }
        void attach(LocalModelEngine.TaskExternalLease expected,
                org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpDense exact){
            synchronized(HcsnQnnAppArtifacts.class){
                requireActive(expected);need(exact!=null&&holder==null,"one original retained HTP holder");
                holder=exact;
            }
        }
        void releaseAfterKnownCleanup(LocalModelEngine.TaskExternalLease expected){
            synchronized(HcsnQnnAppArtifacts.class){
                owner();need(original==expected,"foreign HTP process cleanup owner");
                if(released)return;
                need(activeHtpLease==this&&original.current()&&(holder==null||holder.cleanupKnown()),
                        "retain process/model lease while native cleanup is unknown");
                activeHtpLease=null;released=true;
            }
        }
    }
    static synchronized LeasedHtpProcessLease claimLeasedHtp(LocalModelEngine.TaskExternalLease original){
        need(original!=null&&original.current()&&!original.isCancellationRequested(),
                "live original process-global model slot required");
        need(!legacyJniLoadAttempted&&loadedJniSha==null&&activeHtpLease==null,
                "legacy JNI or another HTP task owns the process");
        need(!htpJniLoadAttempted||loadedHtpJniSha!=null,
                "previous HTP linker outcome unknown; restart original App process");
        LeasedHtpProcessLease result=new LeasedHtpProcessLease(original);
        activeHtpLease=result;return result;
    }
    static synchronized void loadLeasedHtpJni(LeasedHtpProcessLease lease,
            LocalModelEngine.TaskExternalLease original,LeasedStemHtpArtifacts artifacts)throws Exception{
        need(lease!=null&&artifacts!=null,"actual HTP process lease and artifact bundle required");
        lease.requireActive(original);artifacts.unchanged();
        need(!legacyJniLoadAttempted&&loadedJniSha==null,"legacy JNI load is excluded from this process");
        if(loadedHtpJniSha!=null){
            need(loadedHtpJniSha.equals(artifacts.jniSha256),"different HTP JNI already loaded");return;
        }
        need(!htpJniLoadAttempted,"previous HTP linker outcome unknown");
        htpJniLoadAttempted=true;
        try{System.load(artifacts.jniFile.getAbsolutePath());}
        catch(LinkageError failure){throw new IllegalStateException("HTP316 JNI linkage failed before allocation",failure);}
        loadedHtpJniSha=artifacts.jniSha256;artifacts.unchanged();lease.requireActive(original);
    }

    private HcsnQnnAppArtifacts(File nativeDir,File dspDir,File jni,HiaCheckedNpuProvider.Identity identity,
            String apkSha,String manifestSha,String processName,File[] files,StructStat[] stats) {
        nativeDirectory=nativeDir;dspDirectory=dspDir;jniFile=jni;this.identity=identity;
        apkSha256=apkSha;manifestSha256=manifestSha;this.processName=processName;
        uid=Process.myUid();pid=Process.myPid();pinnedFiles=files;pinnedStats=stats;
    }
    private static void need(boolean value,String why){if(!value)throw new IllegalStateException("NPU artifacts: "+why);}
    private static void time(long deadline){need(SystemClock.elapsedRealtime()<deadline,"original deadline expired");}
    private static StructStat ordinary(File f,long expected,boolean privateData)throws Exception {
        need(f.getAbsoluteFile().equals(f.getCanonicalFile()),"canonical exact artifact required");
        StructStat st=Os.lstat(f.getAbsolutePath());
        need(OsConstants.S_ISREG(st.st_mode)&&st.st_nlink==1&&st.st_size==expected,"ordinary exact artifact required");
        if(privateData)need(st.st_uid==Process.myUid()&&(st.st_mode&0222)==0,"private DSP artifact is writable or foreign");
        else need(!f.canWrite(),"installed APK/native artifact is writable by the App");
        return st;
    }
    private static String hash(File f,long expected,long deadline)throws Exception {
        MessageDigest digest=MessageDigest.getInstance("SHA-256");long count=0;
        try(InputStream in=new FileInputStream(f)){byte[] block=new byte[65536];int n;
            while((n=in.read(block))!=-1){time(deadline);count+=n;need(count<=expected,"artifact grew");digest.update(block,0,n);}}
        need(count==expected,"artifact extent changed");
        StringBuilder out=new StringBuilder(64);for(byte b:digest.digest()){
            out.append(Character.forDigit((b>>>4)&15,16));out.append(Character.forDigit(b&15,16));}return out.toString();
    }
    private static byte[] zipBytes(ZipFile zip,String name,int expected,long deadline)throws Exception {
        ZipEntry entry=zip.getEntry(name);need(entry!=null&&!entry.isDirectory()&&entry.getSize()==expected,"signed APK entry absent/changed: "+name);
        try(InputStream in=zip.getInputStream(entry);ByteArrayOutputStream out=new ByteArrayOutputStream(expected)){
            byte[] block=new byte[65536];int n;while((n=in.read(block))!=-1){time(deadline);
                need(out.size()+n<=expected,"APK entry grew");out.write(block,0,n);}
            need(out.size()==expected,"APK entry truncated");return out.toByteArray();}
    }
    void unchanged()throws Exception {
        for(int i=0;i<pinnedFiles.length;i++){
            StructStat now=Os.lstat(pinnedFiles[i].getAbsolutePath()),old=pinnedStats[i];
            need(now.st_dev==old.st_dev&&now.st_ino==old.st_ino&&now.st_size==old.st_size
                    &&now.st_mode==old.st_mode&&now.st_uid==old.st_uid&&now.st_nlink==old.st_nlink
                    &&now.st_mtime==old.st_mtime&&now.st_ctime==old.st_ctime,"pinned artifact metadata changed");
        }
    }
    synchronized static void loadJni(HcsnQnnAppArtifacts artifacts)throws Exception {
        need(activeHtpLease==null&&!htpJniLoadAttempted,"HTP316 process family excludes legacy QNN JNI");
        artifacts.unchanged();
        if(loadedJniSha!=null){need(loadedJniSha.equals(artifacts.identity.nativeLibrarySha256),"different JNI already loaded");return;}
        legacyJniLoadAttempted=true;
        try{System.load(artifacts.jniFile.getAbsolutePath());}
        catch(LinkageError failure){throw new IllegalStateException("App QNN JNI linkage failed before native allocation",failure);}
        loadedJniSha=artifacts.identity.nativeLibrarySha256;artifacts.unchanged();
    }

    static HcsnQnnAppArtifacts prepare(Context context,HiaCheckedNpuProvider.CurrentTask current,long deadline)throws Exception {
        current.requireCurrent(deadline);Context app=context.getApplicationContext();
        need(app instanceof LocalProbeApplication&&"org.trillionnium.hepta.local".equals(app.getPackageName()),
                "actual original Application required");
        String processName=Application.getProcessName();
        need(app.getPackageName().equals(processName)&&Process.myUid()>=10000
                &&app.getApplicationInfo().uid==Process.myUid(),"actual installed App process required");
        File apk=new File(app.getApplicationInfo().sourceDir).getAbsoluteFile();
        File nativeDir=new File(app.getApplicationInfo().nativeLibraryDir).getAbsoluteFile();
        need(nativeDir.equals(nativeDir.getCanonicalFile())&&nativeDir.isDirectory(),"installed native directory changed");
        long apkBytes=apk.length();need(apkBytes>0,"installed APK absent");
        File[] pinned=new File[8];StructStat[] stats=new StructStat[8];
        pinned[0]=apk;stats[0]=ordinary(apk,apkBytes,false);
        String apkSha=hash(apk,apkBytes,deadline);
        File dspDir=MobiMindPrivateFiles.directory(new File(RuntimeConfigTransaction.contextFiles(app),
                "hcsn-qnn237-dsp-v1"),false);
        String manifestSha,jniSha;File jni=new File(nativeDir,JNI_NAME);
        try(ZipFile zip=new ZipFile(apk)){
            ZipEntry manifestEntry=zip.getEntry(MANIFEST_ASSET);
            need(manifestEntry!=null&&manifestEntry.getSize()>0&&manifestEntry.getSize()<=16384,"signed artifact manifest absent");
            byte[] manifestBytes=zipBytes(zip,MANIFEST_ASSET,(int)manifestEntry.getSize(),deadline);
            manifestSha=HcsnModel.hash(manifestBytes);
            JSONObject manifest=new JSONObject(new String(manifestBytes,StandardCharsets.UTF_8));
            need("hepta.hcsn-qnn-app-artifacts.v1".equals(manifest.getString("schema"))
                    &&"2.37.0.250724".equals(manifest.getString("qnn_version")),"signed artifact schema/version differs");
            JSONObject j=manifest.getJSONObject("jni");
            need(JNI_NAME.equals(j.getString("name")),"unexpected JNI name");
            long jniBytes=HcsnQnnReceipts.integer(j,"bytes");
            need(jniBytes>0&&jniBytes<=8*1024*1024,"bounded native JNI required");
            jniSha=j.getString("sha256");
            need(jniSha.matches("[0-9a-f]{64}")&&j.getString("source_manifest_sha256").matches("[0-9a-f]{64}"),
                    "native source/artifact pins absent");
            byte[] packagedJni=zipBytes(zip,"lib/arm64-v8a/"+JNI_NAME,(int)jniBytes,deadline);
            need(HcsnModel.hash(packagedJni).equals(jniSha),"signed APK JNI differs from its exact manifest");
            pinned[1]=jni;stats[1]=ordinary(jni,jniBytes,false);
            need(hash(jni,jniBytes,deadline).equals(jniSha),"extracted JNI differs from signed APK");
            JSONArray sdk=manifest.getJSONArray("sdk");need(sdk.length()==SDK.length,"exact six-library SDK inventory required");
            for(int i=0;i<SDK.length;i++){
                String[] pin=SDK[i];JSONObject row=sdk.getJSONObject(i);long bytes=Long.parseLong(pin[2]);
                need(pin[0].equals(row.getString("domain"))&&pin[1].equals(row.getString("name"))
                        &&HcsnQnnReceipts.integer(row,"bytes")==bytes&&pin[3].equals(row.getString("sha256")),
                        "same-version SDK pin differs");
                boolean dsp="dsp".equals(pin[0]);File file=new File(dsp?dspDir:nativeDir,pin[1]);
                if(dsp&&!MobiMindPrivateFiles.exists(file)){
                    current.requireCurrent(deadline);
                    byte[] data=zipBytes(zip,"assets/hcsn/qnn237/dsp/"+pin[1],(int)bytes,deadline);
                    need(HcsnModel.hash(data).equals(pin[3]),"packaged DSP bytes differ");
                    MobiMindPrivateFiles.writeNew(file,data);Os.chmod(file.getAbsolutePath(),0400);
                }
                pinned[i+2]=file;stats[i+2]=ordinary(file,bytes,dsp);
                need(hash(file,bytes,deadline).equals(pin[3]),"actual SDK bytes differ");
                current.requireCurrent(deadline);
            }
        }
        HcsnQnnAppArtifacts result=new HcsnQnnAppArtifacts(nativeDir,dspDir,jni,
                new HiaCheckedNpuProvider.Identity(jniSha,manifestSha),apkSha,manifestSha,processName,pinned,stats);
        result.unchanged();current.requireCurrent(deadline);return result;
    }

    /** Independent business witness; original diagnostic overload stays intact. */
    static HcsnQnnAppArtifacts prepareBusiness(Context context,HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask current,long deadline)throws Exception {
        current.requireCurrent(deadline);Context app=context.getApplicationContext();
        need(app instanceof LocalProbeApplication&&"org.trillionnium.hepta.local".equals(app.getPackageName()),
                "actual original Application required");
        String processName=Application.getProcessName();
        need(app.getPackageName().equals(processName)&&Process.myUid()>=10000
                &&app.getApplicationInfo().uid==Process.myUid(),"actual installed App process required");
        File apk=new File(app.getApplicationInfo().sourceDir).getAbsoluteFile();
        File nativeDir=new File(app.getApplicationInfo().nativeLibraryDir).getAbsoluteFile();
        need(nativeDir.equals(nativeDir.getCanonicalFile())&&nativeDir.isDirectory(),"installed native directory changed");
        long apkBytes=apk.length();need(apkBytes>0,"installed APK absent");
        File[] pinned=new File[8];StructStat[] stats=new StructStat[8];
        pinned[0]=apk;stats[0]=ordinary(apk,apkBytes,false);
        String apkSha=hash(apk,apkBytes,deadline);
        File dspDir=MobiMindPrivateFiles.directory(new File(RuntimeConfigTransaction.contextFiles(app),
                "hcsn-qnn237-dsp-v1"),false);
        String manifestSha,jniSha;File jni=new File(nativeDir,JNI_NAME);
        try(ZipFile zip=new ZipFile(apk)){
            ZipEntry manifestEntry=zip.getEntry(MANIFEST_ASSET);
            need(manifestEntry!=null&&manifestEntry.getSize()>0&&manifestEntry.getSize()<=16384,"signed artifact manifest absent");
            byte[] manifestBytes=zipBytes(zip,MANIFEST_ASSET,(int)manifestEntry.getSize(),deadline);
            manifestSha=HcsnModel.hash(manifestBytes);
            JSONObject manifest=new JSONObject(new String(manifestBytes,StandardCharsets.UTF_8));
            need("hepta.hcsn-qnn-app-artifacts.v1".equals(manifest.getString("schema"))
                    &&"2.37.0.250724".equals(manifest.getString("qnn_version")),"signed artifact schema/version differs");
            JSONObject j=manifest.getJSONObject("jni");
            need(JNI_NAME.equals(j.getString("name")),"unexpected JNI name");
            long jniBytes=HcsnQnnReceipts.integer(j,"bytes");
            need(jniBytes>0&&jniBytes<=8*1024*1024,"bounded native JNI required");
            jniSha=j.getString("sha256");
            need(jniSha.matches("[0-9a-f]{64}")&&j.getString("source_manifest_sha256").matches("[0-9a-f]{64}"),
                    "native source/artifact pins absent");
            byte[] packagedJni=zipBytes(zip,"lib/arm64-v8a/"+JNI_NAME,(int)jniBytes,deadline);
            need(HcsnModel.hash(packagedJni).equals(jniSha),"signed APK JNI differs from its exact manifest");
            pinned[1]=jni;stats[1]=ordinary(jni,jniBytes,false);
            need(hash(jni,jniBytes,deadline).equals(jniSha),"extracted JNI differs from signed APK");
            JSONArray sdk=manifest.getJSONArray("sdk");need(sdk.length()==SDK.length,"exact six-library SDK inventory required");
            for(int i=0;i<SDK.length;i++){
                String[] pin=SDK[i];JSONObject row=sdk.getJSONObject(i);long bytes=Long.parseLong(pin[2]);
                need(pin[0].equals(row.getString("domain"))&&pin[1].equals(row.getString("name"))
                        &&HcsnQnnReceipts.integer(row,"bytes")==bytes&&pin[3].equals(row.getString("sha256")),
                        "same-version SDK pin differs");
                boolean dsp="dsp".equals(pin[0]);File file=new File(dsp?dspDir:nativeDir,pin[1]);
                if(dsp&&!MobiMindPrivateFiles.exists(file)){
                    current.requireCurrent(deadline);
                    byte[] data=zipBytes(zip,"assets/hcsn/qnn237/dsp/"+pin[1],(int)bytes,deadline);
                    need(HcsnModel.hash(data).equals(pin[3]),"packaged DSP bytes differ");
                    MobiMindPrivateFiles.writeNew(file,data);Os.chmod(file.getAbsolutePath(),0400);
                }
                pinned[i+2]=file;stats[i+2]=ordinary(file,bytes,dsp);
                need(hash(file,bytes,deadline).equals(pin[3]),"actual SDK bytes differ");
                current.requireCurrent(deadline);
            }
        }
        HcsnQnnAppArtifacts result=new HcsnQnnAppArtifacts(nativeDir,dspDir,jni,
                new HiaCheckedNpuProvider.Identity(jniSha,manifestSha),apkSha,manifestSha,processName,pinned,stats);
        result.unchanged();current.requireCurrent(deadline);return result;
    }
}
