package org.trillionnium.hepta.background;

import android.app.ActivityOptions;
import android.app.KeyguardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
import android.util.DisplayMetrics;
import android.view.Display;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.WindowManager;
import java.io.IOException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONObject;

/**
 * One bounded display session, started only through an already-authorized shell/root app_process.
 * Included in the ordinary APK's DEX, but never instantiated inside the inference process.
 * No UiAutomation, network, executable tool, policy grant, secure capture, or default-screen input.
 */
public final class BackgroundDisplayBroker {
    private static final long STARTUP_MS = 8000, SOCKET_MS = 3000, CLEANUP_MS = 1500;
    private final BrokerProtocol.Config config;
    private final BrokerProtocol.Receipts receipts = new BrokerProtocol.Receipts();
    // Published before the watchdog starts; cancellation addresses only this owned read-only child.
    private final ProfileRecoveryBootCount publicBootCount=new ProfileRecoveryBootCount(SystemClock::elapsedRealtime);
    private volatile String bootReadRetirementFailure;
    private final PublicPersonalNotesReader.FailureAudit publicNotesReadFailures=new PublicPersonalNotesReader.FailureAudit();
    private volatile Throwable publicNotesCleanupFailure;
    private final PublicPolicyFailureAudit publicPolicyFailures=new PublicPolicyFailureAudit();
    private volatile java.util.Map<String,Object> ownedPermissionRecentReread=java.util.Collections.emptyMap();
    private final Object dispatchGate = new Object();
    private volatile WebHelperOwnedTask ownedWebTask;
    private final WebHelperOwnedTask.DisplayCustody webDisplayCustody=new WebHelperOwnedTask.DisplayCustody();
    private final ThreadLocal<Long> webCleanupReadDeadline=new ThreadLocal<Long>();
    private final AtomicBoolean webRetainedServerStarted=new AtomicBoolean(false);
    private volatile boolean webRetainedReplyPending;
    private volatile String webRetainedServerError;
    private volatile boolean webTaskLaunchAttempted;
    private volatile JSONObject webOwnedWindow;
    private volatile String webOwnedWindowRequest;
    private org.trillionnium.hepta.local.WebHelperIdentity.BrokerPeer webHelperPeer;
    private final PublicProfileReadGate publicProfileReadGate=new PublicProfileReadGate();
    private final GeneralAppWindowRpcTiming generalWindowRpcTiming=new GeneralAppWindowRpcTiming(SystemClock::elapsedRealtime);
    private volatile WindowInfosCapture calendarWindowCapture;
    private final GeneralAppBackRequest.Attempts generalBackAttempts;
    private final GeneralAppVisualPreparation.Registry generalVisualPreparations;
    private GeneralVisualRead generalVisualRead;
    private volatile JSONObject generalVisualEvidence;
    private volatile String generalVisualRequestId;
    private volatile JSONObject generalBackEvidence;
    private volatile JSONObject generalEditCommitEvidence;
    private volatile String generalEditCommitRequestId;
    private final java.util.Set<String> generalEditCommittedFields=new java.util.LinkedHashSet<String>();
    private volatile String generalBackRequestId;
    private volatile JSONObject calendarProbeEvidence;
    private volatile String calendarProbeRequest;
    // Dedicated date handler; this lease retains its one-use dispatch claim.
    private final AtomicBoolean calendarDateConsumed=new AtomicBoolean();
    private volatile JSONObject calendarDateEvidence;
    private volatile String calendarDateRequest;
    private final long started = SystemClock.elapsedRealtime();
    private final long expires;
    private final String displayName;
    private final AtomicBoolean closing = new AtomicBoolean();
    private final AtomicBoolean cleanupStarted = new AtomicBoolean();
    private final CountDownLatch cleanupDone = new CountDownLatch(1);
    private volatile String state = "INITIAL";
    private volatile String terminalReason = "";
    private volatile boolean serve = true;
    private volatile boolean frameworkReady;
    private volatile boolean createInFlight;
    private volatile boolean effectInFlight;
    private volatile long requestDeadline;
    private volatile long connectionDeadline;
    private volatile long lastUnlockedCheck;
    private volatile long cleanupAt;
    private volatile ProfileOwnedTask.CleanupPhase normalProfileCleanup;
    private final ProfileCleanupFailureAudit profileCleanupFailures=new ProfileCleanupFailureAudit();
    // Only short, in-memory normal-success/quarantine decisions share this gate.
    // Never acquire dispatchGate or a ProfileOwnedTask monitor while holding it.
    private final Object profileTerminalDecisionGate=new Object();
    private volatile String frozenRetainedProfileTerminal;
    private volatile int displayId = -1;
    private volatile int displayFlags;
    private volatile JSONObject displayPolicyReadback;
    private volatile PublicOwnGroupFramework publicOwnGroupFramework;
    private volatile boolean publicOwnGroupDisplayReady;
    private volatile PublicOwnGroupPolicy.Readback publicOwnGroupLastReadback;
    private final PublicOwnGroupScreenLease publicScreenLease;
    private volatile GeneralAppStartupTrace generalStartupDiagnostic;
    private volatile PowerManager publicPowerManager;
    private Method newDisplayWakeLock;
    private final AtomicBoolean publicActivationEntered=new AtomicBoolean();
    private volatile PublicOwnGroupActivationJournal publicActivationJournal;
    private volatile int publicActivationWakeCalls;
    private volatile boolean publicActivationAlreadyOn;
    private volatile PublicOwnGroupActivation.Census publicActivationLastCall;
    private final AtomicBoolean publicAdmissionRetired=new AtomicBoolean();
    private final PublicOwnGroupSurfaceRetirement publicSurfaceRetirement=new PublicOwnGroupSurfaceRetirement();
    // Only the object actually returned by this session's create API. Never reconstructed from an id or wire.
    private volatile VirtualDisplay publicCreateReturnedHandle;
    private volatile PublicOwnGroupTaskFence publicTaskFence;
    private volatile PublicPermissionControllerUi.Observation permissionControllerUi;
    private int activeRequestPeerPid=-1;
    private volatile PublicPersonalNotesCustody publicNotesCustody;
    private volatile PublicPersonalNotesReader publicNotesReader;
    private volatile DisplayGeometry displayGeometry;
    private volatile JSONObject displayGeometryReadback;
    private final java.util.Map<String,Integer> displayFlagConstants=new java.util.LinkedHashMap<String,Integer>();
    private volatile LocalSocket connection;
    // Only an authenticated, already admitted profile or personal Notes close RPC owns this peer.
    private volatile LocalSocket authenticatedProfileClosePeer;
    private volatile PublicPreparationErrorReply preparationErrorReply;
    private volatile LocalServerSocket server;
    private volatile Context shell;
    private volatile DisplayManager displays;
    private volatile KeyguardManager keyguard;
    private volatile VirtualDisplay virtual;
    private volatile ImageReader surfaceReader;
    private volatile HandlerThread displayThread;
    private Object activityTasks, windowManager, inputManager;
    private Method allRootTasks, startActivityAsUser, setImePolicy, getImePolicy, injectInput, keyDisplayId;
    private int virtualFlags, requiredDisplayFlags, forbiddenDisplayFlags, imeHide;
    private final Set<String> launched = new HashSet<String>();
    private volatile BackgroundOwnedSingleTask ownedSingleTask;
    private volatile ProfilePackages profilePackages;
    private volatile ProfilePackages.Readback profileReadback;
    private volatile ProfileOwnedTask profileOwnedTask;
    private volatile ContactsReadOnlyPlan contactsReadOnlyPlan;
    private volatile ContactsReadOnlyGroup contactsReadOnlyGroup;
    private volatile boolean profilePreparing;
    private GeneralAppPermissionRequest.Sequence generalPermissionSequence;
    private volatile String profilePreparationState="NOT_STARTED";
    private boolean profileConfirmationDeferred;
    private boolean profilePermissionWindowRequested;
    private String profileConfirmationSample="NOT_READ";
    private volatile java.util.Map<Integer,String> permissionPhysicalBaseline;
    private volatile java.util.Map<Integer,String> permissionPhysicalAudit;
    private volatile PermissionWindowObservation.PublicInitialization permissionProjectionBaseline,permissionProjectionCurrent;
    private volatile PermissionWindowObservation permissionWindow;
    private volatile String permissionWindowRequest;
    private volatile ProfileTaskPlatform profilePlatform;
    private volatile PublicProfileRecentHistory.Baseline publicProfileHistory;
    private volatile BrokerProtocol.Request activeProfileRequest;
    private volatile WindowOwnership profileWindow;
    private volatile String profileWindowRequest;
    private volatile String profileNotesRequest;
    private volatile ProfileNotesTarget profileNotesComponent;
    private volatile boolean profileRequestDispatched;
    private volatile java.util.Map<String,Object> profileCleanupReadback;
    private volatile java.util.Map<String,Object> profilePersonalAudit;
    private final ProfileDisplayCustody profileCustody=new ProfileDisplayCustody();
    private final AtomicBoolean retainedCleanupServerStarted=new AtomicBoolean();
    private final RetainedProfileCleanupAttempt retainedCleanupAttempt;
    private final RetainedEmptyDisplayAttempt retainedEmptyDisplayAttempt;
    private final GeneralAppRetainedAbsence generalRetainedAbsence;
    private final GeneralAppUnlaunchedDisplayCleanup generalUnlaunchedDisplayCleanup;
    // Monotonic: receiving a General launch can never qualify as never-launched.
    private volatile boolean generalProfileLaunchAttempted;
    private volatile ExplicitReadOnlyUnlaunchedDisplayCleanup explicitReadOnlyUnlaunchedCleanup032;
    private volatile boolean explicitReadOnlyProfileLaunchAttempted032;

    private final GeneralAppLaunchBudget.BrokerState generalLaunchBudget;
    private final Set<String> fixedToolsConsumed=new HashSet<String>();
    private final java.util.Map<String,JSONObject> fixedIntentProofs=new java.util.LinkedHashMap<String,JSONObject>();
    private final java.util.Map<String,JSONObject> taskLaunchPolicies=new java.util.LinkedHashMap<String,JSONObject>();

    private GeneralAppOwnerPreselectionBroker.Prepared ownerPreselection;
    private BackgroundDisplayBroker(BrokerProtocol.Config config) throws BrokerProtocol.Refusal {
        this.config = config;
        final GeneralAppBudget initialBudget=GeneralAppBudget.fromBroker(config);
        generalBackAttempts=new GeneralAppBackRequest.Attempts(initialBudget);
        generalVisualPreparations=new GeneralAppVisualPreparation.Registry(initialBudget);
        retainedCleanupAttempt=new RetainedProfileCleanupAttempt(config,SystemClock::elapsedRealtime);
        retainedEmptyDisplayAttempt=new RetainedEmptyDisplayAttempt(config,SystemClock::elapsedRealtime,retainedCleanupAttempt);
        generalRetainedAbsence=config.generalAppLease&&config.retainedCleanupTokenSha256!=null
                ?new GeneralAppRetainedAbsence(config,profileCustody,SystemClock::elapsedRealtime):null;
        generalUnlaunchedDisplayCleanup=generalRetainedAbsence==null?null:
                new GeneralAppUnlaunchedDisplayCleanup(config,profileCustody,SystemClock::elapsedRealtime);
        if (config.expiresElapsedMs <= started) throw new BrokerProtocol.Refusal("START_EXPIRED");
        if(config.publicOwnGroupScope!=null&&config.publicOwnGroupScope.createdElapsedMs>started)
            throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_CREATED_IN_FUTURE");
        expires = Math.min(started + config.ttlMs, config.expiresElapsedMs);
        generalLaunchBudget=new GeneralAppLaunchBudget.BrokerState(config,expires);
        displayName = "hepta-bg-" + config.generation;
        initializeExplicitUnlaunched032();
        try { publicScreenLease=config.publicOwnGroupScope==null?null:
                new PublicOwnGroupScreenLease(config.generation,expires,SystemClock::elapsedRealtime); }
        catch(IOException invalid){throw new BrokerProtocol.Refusal(invalid.getMessage());}
    }

    public static void main(String[] args) {
        BackgroundDisplayBroker broker = null;
        GeneralAppOwnerPreselectionBroker.Prepared early = null;
        int exit = 0;
        try {
            int uid = android.os.Process.myUid();
            if (uid != 0 && uid != 2000) throw new BrokerProtocol.Refusal("BROKER_REQUIRES_EXISTING_SHELL_OR_ROOT");
            if(args!=null&&args.length==2&&GeneralAppOwnerPreselectionProtocol.MODE.equals(args[0]))
                early=GeneralAppOwnerPreselectionBroker.await(args[1]);
            BrokerProtocol.Config config=early==null?BrokerProtocol.Config.parse(args):early.commit.config;
            if(config.publicOwnGroupScope!=null&&uid!=0)throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_ROOT_REQUIRED");
            broker = new BackgroundDisplayBroker(config);
            broker.ownerPreselection=early;
            final BackgroundDisplayBroker owner = broker;
            Runtime.getRuntime().addShutdownHook(new Thread(() -> {
                owner.beginCleanup("process_shutdown");
                owner.awaitCleanup(owner.cleanupBudgetMs());
                owner.holdProfileCustody();
                owner.holdPublicNotesCustody();
                owner.holdWebCustody();
            }, "HeptaBackgroundShutdown"));
            broker.startWatchdog();
            broker.initializeFramework();
            if(early!=null)early.monitor(()->owner.shutdown("OWNER_PRESELECTION_PEER_RETIRED"));
            broker.listen();
        } catch (Throwable error) {
            exit = 70;
            String code = code(error);
            // Preserve an outer/startup failure before finally retires the lease.
            // Fixed diagnostic labels are not a request or an execution capability.
            if (broker != null) try {
                broker.publicPolicyFailures.recordOperation("broker_main", "UNKNOWN", code, error, SystemClock.elapsedRealtime());
            } catch (Throwable ignored) { /* The original failure and cleanup remain decisive. */ }
            try { System.err.println(new JSONObject().put("schema", "hepta.background-broker-terminal.v1")
                .put("error", code).put("state", broker == null ? "INITIAL" : broker.state)); }
            catch (Throwable ignored) { System.err.println("background_broker_failed"); }
        } finally {
            if (broker != null) {
                broker.serve = false;
                broker.closeSockets();
                broker.beginCleanup("process_finally");
                broker.awaitCleanup(broker.cleanupBudgetMs());
                broker.printTerminal();
                if (!"RELEASED".equals(broker.state)) exit = 70;
            }
            if(early!=null)early.close();
        }
        // Binder threads must not retain an orphaned shell process after the session ends.
        // A profile custodian is deliberately retained when owned-task absence is unknown.
        // SIGKILL/OS death remains unprovable: Binder death can destroy the virtual display.
        if(broker!=null)broker.holdProfileCustody();
        if(broker!=null)broker.holdPublicNotesCustody();
        if(broker!=null)broker.holdWebCustody();
        System.exit(exit);
    }

    private void initializeFramework() throws Exception {
        if (Looper.getMainLooper() == null) Looper.prepareMainLooper();
        Context system;
        if(ownerPreselection!=null)system=ownerPreselection.system;
        else{
            Object activityThread = Class.forName("android.app.ActivityThread").getMethod("systemMain").invoke(null);
            system = (Context) activityThread.getClass().getMethod("getSystemContext").invoke(activityThread);
        }
        shell = system.createPackageContext("com.android.shell", 0);
        displays = (DisplayManager) shell.getSystemService(Context.DISPLAY_SERVICE);
        keyguard = (KeyguardManager) shell.getSystemService(Context.KEYGUARD_SERVICE);
        if (displays == null || keyguard == null) throw new BrokerProtocol.Refusal("FRAMEWORK_SERVICE_MISSING");
        if(config.publicOwnGroupScope!=null)publicOwnGroupFramework=new PublicOwnGroupFramework(
                shell,displays,config.publicOwnGroupScope,publicBootCount,Math.min(expires,started+STARTUP_MS));
        if(config.publicOwnGroupScope!=null){
            publicPowerManager=(PowerManager)shell.getSystemService(Context.POWER_SERVICE);
            if(publicPowerManager==null)throw new BrokerProtocol.Refusal("PUBLIC_SCREEN_POWER_SERVICE_UNAVAILABLE");
            // The two-argument overload can address all display groups. There is no fallback.
            newDisplayWakeLock=PowerManager.class.getMethod("newWakeLock",int.class,String.class,int.class);
        }
        requireUnlocked();
        virtualFlags = fields(DisplayManager.class, "VIRTUAL_DISPLAY_FLAG_PUBLIC", "VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY",
            "VIRTUAL_DISPLAY_FLAG_SUPPORTS_TOUCH", "VIRTUAL_DISPLAY_FLAG_DESTROY_CONTENT_ON_REMOVAL",
            "VIRTUAL_DISPLAY_FLAG_TRUSTED", "VIRTUAL_DISPLAY_FLAG_OWN_FOCUS", "VIRTUAL_DISPLAY_FLAG_STEAL_TOP_FOCUS_DISABLED");
        if(config.publicOwnGroupScope!=null)virtualFlags=publicOwnGroupFramework.requestedFlags;
        requiredDisplayFlags = fields(Display.class, "FLAG_TRUSTED", "FLAG_OWN_FOCUS", "FLAG_STEAL_TOP_FOCUS_DISABLED");
        forbiddenDisplayFlags = fields(Display.class, "FLAG_SECURE", "FLAG_ALWAYS_UNLOCKED");
        for(String name:BrokerProtocol.DisplayPolicy.REQUIRED)displayFlagConstants.put(name,Display.class.getField(name).getInt(null));
        for(String name:BrokerProtocol.DisplayPolicy.FORBIDDEN)displayFlagConstants.put(name,Display.class.getField(name).getInt(null));
        imeHide = WindowManager.class.getField("DISPLAY_IME_POLICY_HIDE").getInt(null);
        activityTasks = Class.forName("android.app.ActivityTaskManager").getMethod("getService").invoke(null);
        Class<?> atm = Class.forName("android.app.IActivityTaskManager");
        allRootTasks = atm.getMethod("getAllRootTaskInfos");
        startActivityAsUser = atm.getMethod("startActivityAsUser",
            Class.forName("android.app.IApplicationThread"), String.class, String.class,
            Intent.class, String.class, IBinder.class, String.class, int.class, int.class,
            Class.forName("android.app.ProfilerInfo"), Bundle.class, int.class);
        windowManager = Class.forName("android.view.WindowManagerGlobal").getMethod("getWindowManagerService").invoke(null);
        Class<?> wm = Class.forName("android.view.IWindowManager");
        setImePolicy = wm.getMethod("setDisplayImePolicy", int.class, int.class);
        getImePolicy = wm.getMethod("getDisplayImePolicy", int.class);
        Class<?> im = Class.forName("android.hardware.input.InputManagerGlobal");
        inputManager = im.getMethod("getInstance").invoke(null);
        // UID-targeted injection additionally rejects a target-window switch between the guard and dispatch.
        injectInput = im.getMethod("injectInputEvent", InputEvent.class, int.class, int.class);
        keyDisplayId = KeyEvent.class.getMethod("setDisplayId", int.class);
        if (activityTasks == null || windowManager == null || inputManager == null)
            throw new BrokerProtocol.Refusal("FRAMEWORK_SERVICE_MISSING");
        if(config.profileTarget==null) snapshot(); // Existing user-0 policy is unchanged.
        else {
            profilePackages=new ProfilePackages(shell);
            profileReadback=profilePreflight(Math.min(expires,started+STARTUP_MS));
        }
        checkOwnerPackages();
        if(config.publicOwnGroupScope!=null&&config.profileTarget==null
                &&config.packages.size()==1&&config.packages.contains(PublicPersonalNotesCustody.PACKAGE)){
            android.content.pm.ApplicationInfo before=shell.getPackageManager().getApplicationInfo(PublicPersonalNotesCustody.PACKAGE,0);
            PublicOwnGroupPhysicalFence.RecentCensus recents=PublicOwnGroupPhysicalFence.inspectHistoryCandidates(
                    BackgroundTaskOrganizer.profileRecents(()->Math.min(expires,started+STARTUP_MS)));
            ProfileTaskPolicy.Snapshot actual=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
            android.content.pm.ApplicationInfo after=shell.getPackageManager().getApplicationInfo(PublicPersonalNotesCustody.PACKAGE,0);
            if(before==null||after==null||before.uid!=after.uid||!before.enabled||!after.enabled
                    ||before.sourceDir==null||!before.sourceDir.equals(after.sourceDir))throw new BrokerProtocol.Refusal("NOTES_INSTALLATION_CHANGED");
            recents.requireHistoryCandidatesDetached(actual.allIds);
            publicNotesCustody=new PublicPersonalNotesCustody(config.generation,config.publicOwnGroupScope.sha256,before.uid,actual,recents);
        }
        if(config.publicOwnGroupScope!=null)publicTaskFence=config.profileTarget==null?new PublicOwnGroupTaskFence(
                BackgroundTaskOrganizer.profileSnapshot(activityTasks),config.publicOwnGroupScope.targetUserId,config.generation)
                :new PublicOwnGroupTaskFence(profileTargetSnapshot(),config.profileTarget,config.generation);
        requireUnlocked();
        frameworkReady = true;
        final boolean coalesceGeneralMonitor = config.generalAppLease
                && config.publicOwnGroupScope != null && config.profileTarget != null;
        Thread locks = new Thread(() -> {
            while (serve && !closing.get()) {
                try {
                    if (coalesceGeneralMonitor && !PublicProfileMonitorCadence.awaitDue(
                            SystemClock::elapsedRealtime, () -> lastUnlockedCheck,
                            () -> !serve || closing.get(), Thread::sleep)) return;
                    requireUnlocked(true);
                    if (!coalesceGeneralMonitor) Thread.sleep(100);
                }
                catch (Throwable error) {
                    // requireUnlocked may have entered just before the ordinary close retired
                    // the wake lock. Its late result cannot cut the close reader off mid-frame.
                    long now=SystemClock.elapsedRealtime();
                    if(!profileCloseReplyPending(now)&&!preparationFailureReplyPending(now))shutdown(code(error));
                    return;
                }
            }
        }, "HeptaBackgroundKeyguard");
        locks.setDaemon(true); locks.start();
    }

    private void checkOwnerPackages() throws Exception {
        PackageManager pm = shell.getPackageManager();
        String[] owners = pm.getPackagesForUid(config.ownerUid);
        if (owners == null || owners.length == 0) throw new BrokerProtocol.Refusal("OWNER_UID_UNRESOLVED");
        boolean heptaOwner = false;
        for (String owner : owners) if ("org.trillionnium.hepta.local".equals(owner)) heptaOwner = true;
        if (!heptaOwner) throw new BrokerProtocol.Refusal("OWNER_PACKAGE_MISMATCH");
        if(config.profileTarget!=null){
            if(profileReadback==null||!config.profileTarget.same(profileReadback.target))
                throw new BrokerProtocol.Refusal("PROFILE_INSTALLATION_IDENTITY_CHANGED");
            return; // Target PM identity was resolved in its actual user, not the controller's user.
        }
        if(config.packages.contains(WebHelperOwnedTask.PACKAGE)){
            if(config.profileTarget!=null||config.publicOwnGroupScope!=null||config.generalAppLease||config.packages.size()!=1)
                throw new BrokerProtocol.Refusal("WEB_FIXED_USER0_SINGLE_HELPER_REQUIRED");
            webHelperPeer=org.trillionnium.hepta.local.WebHelperIdentity.requireBrokerPeer(shell,config.ownerUid);
        }
        for (String pkg : config.packages) {
            if ("org.trillionnium.hepta.local".equals(pkg) || "com.android.systemui".equals(pkg)
                || "com.android.shell".equals(pkg)) throw new BrokerProtocol.Refusal("BROKER_CONTROL_PACKAGE_FORBIDDEN");
            Intent intent = pm.getLaunchIntentForPackage(pkg);
            if (intent == null || intent.getComponent() == null || !pkg.equals(intent.getComponent().getPackageName()))
                throw new BrokerProtocol.Refusal("PACKAGE_NOT_LAUNCHABLE");
        }
    }

    private void listen() throws Exception {
        if (closing.get() || SystemClock.elapsedRealtime() >= expires)
            throw new BrokerProtocol.Refusal("START_EXPIRED");
        server = new LocalServerSocket(config.socketName);
        while (serve && !closing.get()) {
            LocalSocket accepted;
            try { accepted = server.accept(); }
            catch (IOException error) { if (closing.get() || !serve) break; throw error; }
            connection = accepted;
            boolean generalWindowResponseWritten=false;
            connectionDeadline = SystemClock.elapsedRealtime() + SOCKET_MS;
            requestDeadline = 0;
            try {
                accepted.setSoTimeout((int) SOCKET_MS);
                // No request is parsed, response disclosed, or display action attempted for another UID.
                if (accepted.getPeerCredentials().getUid() != config.ownerUid) continue;
                BrokerProtocol.Request request = null;
                byte[] response;
                try {
                    request = BrokerProtocol.Request.parse(BrokerProtocol.readFrame(accepted.getInputStream()));
                    final int requestPeerUid=accepted.getPeerCredentials().getUid();
                    request.authenticate(config, requestPeerUid);
                    activeRequestPeerPid=accepted.getPeerCredentials().getPid();
                    response = receipts.replay(request);
                    if (response == null) {
                        generalLaunchBudget.accept(request,requestPeerUid,SystemClock.elapsedRealtime(),
                                generalProfileLaunchAttempted,profileOwnedTask!=null);
                        requestDeadline = Math.min(request.deadline, expires);
                        connectionDeadline = requestDeadline;
                        if(config.generalAppLease&&config.publicOwnGroupScope!=null&&config.profileTarget!=null&&"window".equals(request.operation))
                            generalWindowRpcTiming.beginRequest(request.requestId,requestDeadline);
                        if(config.publicOwnGroupScope!=null&&(config.profileTarget!=null||publicNotesCustody!=null)&&"close".equals(request.operation))
                            authenticatedProfileClosePeer=accepted;
                        preparationErrorReply=PublicPreparationErrorReply.authenticated(
                                config.publicOwnGroupScope!=null&&config.profileTarget!=null,request.operation,
                                request,accepted,SystemClock.elapsedRealtime(),requestDeadline);
                        response = perform(request);
                        receipts.remember(request, response);
                    }
                } catch (Throwable error) {
                    response = response(request, false, code(error), false);
                }
                if(config.publicOwnGroupScope!=null&&(closing.get()||publicAdmissionRetired.get())
                        &&request!=null&&!"close".equals(request.operation)){
                    // This is our own already serialized receipt, possibly for a real dispatched
                    // effect. Retiring admission must never rewrite that historical truth to false.
                    JSONObject retired=new JSONObject(new String(response,StandardCharsets.UTF_8));
                    String firstError=retired.optString("error","");
                    boolean keepOriginalFailure=PublicPolicyFailureAudit.preserveOriginalFailure(retired.opt("ok"),firstError);
                    retired.put("ok",false).put("error",keepOriginalFailure?firstError:"PUBLIC_SCOPE_RETIRED").put("state",state)
                        .put("public_scope_admission_retired",true).put("public_scope_closing",true)
                        .put("public_own_group_readback_wire",JSONObject.NULL).put("public_surface_detach",publicDetachEvidence());
                    if(keepOriginalFailure)retired.put("public_scope_retirement_error","PUBLIC_SCOPE_RETIRED");
                    response=retired.toString().getBytes(StandardCharsets.UTF_8);
                }
                PublicPreparationErrorReply failureReply=preparationErrorReply;
                if(failureReply!=null&&failureReply.armedFor(accepted)
                        &&!failureReply.pending(accepted,SystemClock.elapsedRealtime(),preparationFailureCleanupDeadline()))
                    throw new IOException("PREPARATION_FAILURE_REPLY_DEADLINE");
                long responseWriteBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.RESPONSE_WRITE);
                try{BrokerProtocol.writeFrame(accepted.getOutputStream(), response);generalWindowResponseWritten=true;}
                finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.RESPONSE_WRITE,responseWriteBegan,generalWindowResponseWritten);}
                // Only perform(close) may set closing. A rejected close envelope cannot retire the session.
                // Its successfully authenticated response is flushed before the loop notices closing.
            } catch (IOException error) {
                // EOF or a lost response never replays an effect with a new request identity.
                if (requestDeadline != 0) shutdown("CLIENT_TRANSPORT_LOST");
            } finally {
                try { accepted.close(); } catch (IOException ignored) {}
                generalWindowRpcTiming.finishRequest(generalWindowResponseWritten);
                authenticatedProfileClosePeer=null;preparationErrorReply=null;
                connection = null; requestDeadline = 0; connectionDeadline = 0;activeRequestPeerPid=-1;
            }
        }
    }

    private byte[] perform(BrokerProtocol.Request r) throws Exception {
        final boolean fusedPrepareGuards=config.generalAppLease&&config.publicOwnGroupScope!=null
                &&config.profileTarget!=null&&"prepare".equals(r.operation);
        publicPolicyFailures.beginPrepare(fusedPrepareGuards,r.requestId,r.deadline,SystemClock.elapsedRealtime());
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.entryPhase(r.operation));
        boolean dispatched = false;
        if(config.profileTarget!=null){activeProfileRequest=r;profileWindow=null;profileWindowRequest=null;
            permissionWindow=null;permissionWindowRequest=null;profileRequestDispatched=false;}
        try {
            if ("close".equals(r.operation)) {
                beginCleanup("client_close");
                awaitCleanup(Math.max(1, Math.min(cleanupBudgetMs(), r.deadline - SystemClock.elapsedRealtime())));
                ProfileOwnedTask.CleanupPhase settling=normalProfileCleanup;
                long now=SystemClock.elapsedRealtime();
                long remaining=settling==null?0:Math.min(settling.watchdogDeadline(),r.deadline)-now;
                if(settling!=null&&cleanupDone.getCount()!=0&&remaining>0)awaitCleanup(remaining);
                ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;
                if(contacts!=null&&contacts.mayAwait(SystemClock.elapsedRealtime())&&cleanupDone.getCount()!=0){
                    long left=Math.min(contacts.watchdogDeadline(),r.deadline)-SystemClock.elapsedRealtime();
                    if(left>0)awaitCleanup(left);
                }
                // The original deadline is decisive, not the next 50 ms watchdog tick.
                // A shorter request or a still-valid cleanup interval is not a failure decision.
                if(config.publicOwnGroupScope!=null&&config.profileTarget!=null
                        &&SystemClock.elapsedRealtime()>=cleanupWatchdogDeadline())quarantineProfile("cleanup_deadline");
                return response(r, "RELEASED".equals(state), "RELEASED".equals(state) ? null : "CLEANUP_NOT_CONFIRMED", false);
            }
            if(ownerPreselection!=null&&permissionControllerUi==null){
                PublicPermissionControllerUi.Locator captured=ownerPreselection.commit.start.locator;
                ownerPreselection.commit.owner.requireTargetCurrent(config,config.ownerUid,activeRequestPeerPid,
                        BackgroundTaskOrganizer.readOnlyControllerTask(activityTasks,displays,captured.task,captured.display,
                            ()->Math.min(r.deadline,ownerPreselection.commit.start.context.preparationDeadline)),SystemClock.elapsedRealtime());
            }
            if(r.generalVisual!=null&&r.generalVisual.commit())requireGeneralVisualCommitEntry(r);
            else{
                long entryGuardBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.ENTRY_GUARD);boolean entryGuardReturned=false;
                try{guard(r, fusedPrepareGuards);entryGuardReturned=true;}
                finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.ENTRY_GUARD,entryGuardBegan,entryGuardReturned);}
            }
            if(r.generalPermission!=null){
                if(generalPermissionSequence==null){
                    if(profileOwnedTask!=null||profilePreparing)throw new BrokerProtocol.Refusal("GENERAL_PERMISSION_LAUNCH_ALREADY_ATTEMPTED");
                    generalPermissionSequence=new GeneralAppPermissionRequest.Sequence(r.generalPermission,config,SystemClock.elapsedRealtime());
                }else generalPermissionSequence.require(r.generalPermission,config,SystemClock.elapsedRealtime(),profilePreparing);
            }
            if(config.profileTarget!=null&&profilePreparing&&!java.util.Arrays.asList("prepare_state","permission_window","prepare_done").contains(r.operation)
                    &&!(config.publicOwnGroupScope!=null&&"display_policy".equals(r.operation)))
                throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_PREPARATION_ACTIVE");
            if(config.publicOwnGroupScope!=null&&"display_policy".equals(r.operation)){
                guard(r,true);return response(r,true,null,false);
            }
            if ("create".equals(r.operation)) {
                if ("ACTIVE".equals(state)) { verifyDisplay(); return response(r, true, null, false); }
                if (!"INITIAL".equals(state)) throw new BrokerProtocol.Refusal("SESSION_NOT_CREATABLE");
                synchronized (dispatchGate) {
                  guard(r, false);
                  createInFlight = true;
                  try {
                    if(config.publicOwnGroupScope!=null&&publicCreateReturnedHandle!=null)
                        throw new BrokerProtocol.Refusal("PUBLIC_CREATE_HANDLE_ALREADY_BOUND");
                    ensureNameAbsent();
                    if(config.profileTarget!=null)profileReadback=profilePreflight(Math.min(r.deadline,expires));
                    final DisplayGeometry geometry = DisplayGeometry.snapshotDefault(displays);
                    displayGeometry = geometry;
                    guard(r, false);
                    displayThread = new HandlerThread("HeptaBackgroundSurface"); displayThread.start();
                    Handler handler = new Handler(displayThread.getLooper());
                    surfaceReader = ImageReader.newInstance(geometry.width, geometry.height, PixelFormat.RGBA_8888, 3);
                    surfaceReader.setOnImageAvailableListener(reader -> {
                        try (Image image = reader.acquireLatestImage()) {
                            if (image == null) return; // Drain without observing or copying pixels.
                        }
                        catch (Throwable error) { if (!closing.get()) shutdown("SURFACE_DRAIN_FAILED"); }
                    }, handler);
                    guard(r, false);
                    dispatched = true;
                    if(config.profileTarget!=null)profileCustody.beforeCreate();
                    if(publicNotesCustody!=null)publicNotesCustody.beforeCreate();
                    // Freeze before create; automatic ON readiness never obtains a new request budget.
                    final long displayInitializationDeadline=Math.min(Math.min(r.deadline,expires),SystemClock.elapsedRealtime()+5000);
                    if(webScope())webDisplayCustody.beforeCreate();
                    VirtualDisplay created = displays.createVirtualDisplay(displayName, geometry.width, geometry.height, geometry.density,
                        surfaceReader.getSurface(), virtualFlags);
                    if(config.publicOwnGroupScope!=null)publicCreateReturnedHandle=created;
                    virtual = created;
                    if(webScope()&&created!=null)webDisplayCustody.bind(created);
                    if(config.publicOwnGroupScope!=null&&created!=null&&closing.get())startPublicSurfaceDetach(created);
                    if (created == null) throw new BrokerProtocol.Refusal("DISPLAY_CREATION_FAILED");
                    displayId = created.getDisplay().getDisplayId();
                    if (displayId <= Display.DEFAULT_DISPLAY) throw new BrokerProtocol.Refusal("DEFAULT_DISPLAY_REFUSED");
                    if (closing.get()) throw new BrokerProtocol.Refusal("SESSION_CLOSING");
                    setImePolicy.invoke(windowManager, displayId, imeHide);
                    verifyDisplay();
                    activatePublicDisplay(created,displayInitializationDeadline,r);
                    beginGeneralStartupDiagnostics();
                    acquirePublicScreenLease(created,displayInitializationDeadline);
                    if(publicNotesCustody!=null){
                        publicNotesCustody.bindDisplay(displayId);
                        publicNotesReader=new PublicPersonalNotesReader(shell,activityTasks,displayId,
                                ()->cleanupStarted.get()?cleanupAt+CLEANUP_MS-100:Math.min(expires,requestDeadline>0?requestDeadline:expires));
                        if(publicNotesReader.uid!=publicNotesCustody.expectedUid())throw new BrokerProtocol.Refusal("NOTES_INSTALLATION_CHANGED");
                    }
                    guard(r, false);
                    state = "ACTIVE";
                  } finally { createInFlight = false; }
                }
            } else if ("state".equals(r.operation)) {
                if ("ACTIVE".equals(state)) {
                    verifyDisplay();
                    if(config.profileTarget!=null){
                        if(contactsReadOnlyGroup!=null){
                            if(!contactsReadOnlyGroup.observeUntil(Math.min(r.deadline,expires)-100))throw new BrokerProtocol.Refusal("CONTACTS_TASK_NOT_OBSERVED");
                        }else if(profileOwnedTask!=null&&!profileOwnedTask.observeStateUntil(Math.min(r.deadline,expires)-100))throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_OBSERVED");
                        else if(profileOwnedTask==null)requireUnlaunchedProfileEmpty();
                        if(profileOwnedTask!=null||contactsReadOnlyGroup!=null)refreshProfileTaskEvidence();
                    } else {
                        verifyLaunchedLocations(snapshot());
                        if(ownedSingleTask!=null&&!ownedSingleTask.observe())throw new BrokerProtocol.Refusal("OWNED_TASK_NOT_OBSERVED");
                    }
                }
            } else if(config.profileTarget!=null&&"prepare".equals(r.operation)) {
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_GUARD);
                // The same entry already read policy, installation and active VD.
                // Only pure request-sequence checks intervene; no launch or input.
                if(!fusedPrepareGuards)guard(r,true);
                if(profileOwnedTask!=null||profilePreparing)throw new BrokerProtocol.Refusal("PROFILE_LAUNCH_ALREADY_ATTEMPTED");
                if(r.controllerUi!=null){
                    publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_CONTROLLER_BIND);
                    if(config.publicOwnGroupScope==null||permissionControllerUi!=null)
                        throw new BrokerProtocol.Refusal("CONTROLLER_UI_SCOPE_INVALID");
                    PublicOwnGroupPolicy.Scope scope=config.publicOwnGroupScope;
                    PublicPermissionControllerUi.Session originScope=new PublicPermissionControllerUi.Session(scope.sha256,scope.generation,
                            scope.ownerSha256,scope.appUid,scope.targetUserId,scope.createdElapsedMs,scope.expiresElapsedMs);
                    if(ownerPreselection!=null){
                        if(r.generalPermission==null||!r.generalPermission.runtimeHandoff)
                            throw new BrokerProtocol.Refusal("OWNER_PRESELECTION_ORIGINAL_PERMISSION_HANDOFF_REQUIRED");
                        permissionControllerUi=ownerPreselection.commit.owner.handoff(config,originScope,
                                generalPermissionSequence.handoff(r.generalPermission,config,SystemClock.elapsedRealtime()),
                                config.ownerUid,activeRequestPeerPid,BackgroundTaskOrganizer.readOnlyControllerTask(
                                activityTasks,displays,r.controllerUi.task,r.controllerUi.display,
                                ()->Math.min(r.deadline,ownerPreselection.commit.start.context.preparationDeadline)),displayId,SystemClock.elapsedRealtime());
                    }else{
                        PublicPermissionControllerUi.Bound visibleStart=PublicPermissionControllerUi.bind(r.controllerUi,originScope,
                                config.ownerUid,activeRequestPeerPid,BackgroundTaskOrganizer.readOnlyControllerTask(
                                activityTasks,displays,r.controllerUi.task,r.controllerUi.display,()->Math.min(r.deadline,expires)),displayId,SystemClock.elapsedRealtime());
                        // Strict visible bind precedes the only private runtime
                        // handoff; all old non-General/legacy paths retain Bound.
                        permissionControllerUi=r.generalPermission!=null&&r.generalPermission.runtimeHandoff
                                ?visibleStart.handoff(originScope,generalPermissionSequence.handoff(r.generalPermission,config,SystemClock.elapsedRealtime()),
                                        config.ownerUid,activeRequestPeerPid,SystemClock.elapsedRealtime())
                                :visibleStart;
                    }
                }
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_PHYSICAL_BASELINE);
                permissionPhysicalBaseline=permissionPhysicalFence(r);permissionProjectionBaseline=permissionProjectionCurrent;profilePreparing=true;
                dispatched=launchProfile(r,true);
            } else if(config.profileTarget!=null&&"prepare_state".equals(r.operation)) {
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_STATE_ACTIVE_GUARD);
                requirePermissionPreparing(r);
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_STATE_SAMPLE);
                // Freeze this authenticated request's read-only admission before
                // sampling: APP_READY may become PERMISSION_PENDING within the
                // same full read. No operation, budget, or deadline is extended.
                final String preparationStateBeforeSample=profilePreparationState;
                final boolean initializationReadRetryAllowed=config.publicOwnGroupScope!=null
                        &&initializationHistoryResampleAllowed(r.operation,preparationStateBeforeSample,profilePreparing,
                                profilePermissionWindowRequested,dispatched,profileRequestDispatched,effectInFlight);
                profilePreparationState=initializationReadRetryAllowed
                        ?profileOwnedTask.initializationStateWithHistoryRetry(Math.min(r.deadline,expires))
                        :profileOwnedTask.initializationState(Math.min(r.deadline,expires));
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_STATE_PHYSICAL_FENCE);
                final boolean initializationPhysicalRetryAllowed=initializationPhysicalResampleAllowed(r.operation,
                        config.publicOwnGroupScope!=null,preparationStateBeforeSample,profilePreparationState,profilePreparing,
                        profilePermissionWindowRequested,dispatched,profileRequestDispatched,effectInFlight);
                if(config.publicOwnGroupScope!=null)
                    acceptPermissionPreparationRead(publicPermissionPhysicalFence(r,initializationPhysicalRetryAllowed,
                            initializationReadRetryAllowed&&"APP_READY".equals(profilePreparationState)
                            &&config.profileTarget instanceof ProfileTarget&&"ctrip.android.view".equals(config.profileTarget.packageName),
                            generalPermissionPairResampleAllowed(r,dispatched)));
                else requirePermissionPhysicalUnchanged(permissionPhysicalFence(r,initializationReadRetryAllowed));
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_STATE_REFRESH);
                refreshProfileTaskEvidence();
            } else if(config.profileTarget!=null&&"permission_window".equals(r.operation)) {
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_ACTIVE_GUARD);
                requirePermissionPreparing(r);profilePermissionWindowRequested=true;
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_PHYSICAL_BEFORE);
                java.util.Map<Integer,String> before=permissionPhysicalFence(r);requirePermissionPhysicalUnchanged(before);
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_OWNED_READ);
                ProfileOwnedTask.PermissionRead read=profileOwnedTask.permissionForInitialization(r.windowId,r.observedTaskId,Math.min(r.deadline,expires));
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_PHYSICAL_AFTER);
                java.util.Map<Integer,String> after=permissionPhysicalFence(r);requirePermissionPhysicalUnchanged(after);
                if(config.publicOwnGroupScope==null&&!before.equals(after))throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_PHYSICAL_CHANGED_DURING_READ");
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_FINAL_GUARD);
                guard(r,true);
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_PROJECTION);
                permissionWindow=config.publicOwnGroupScope==null
                        ?PermissionWindowObservation.fromLive(read,after,SystemClock.elapsedRealtime())
                        :PermissionWindowObservation.fromLive(read,after,permissionProjectionCurrent,SystemClock.elapsedRealtime());
                permissionWindowRequest=r.requestId;profilePreparationState="PERMISSION_PENDING";
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PERMISSION_WINDOW_REFRESH);
                refreshProfileTaskEvidence();
            } else if(config.profileTarget!=null&&"prepare_done".equals(r.operation)) {
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_ACTIVE_GUARD);
                requirePermissionPreparing(r);
                boolean wasReady="APP_READY".equals(profilePreparationState);
                profileConfirmationSample="UNAVAILABLE";
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_SAMPLE);
                profileConfirmationSample=profileOwnedTask.initializationState(Math.min(r.deadline,expires));
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_PHYSICAL_BEFORE);
                requirePermissionPhysicalUnchanged(permissionPhysicalFence(r,
                        initializationConfirmationResampleAllowed(r.operation,config.publicOwnGroupScope!=null,
                                wasReady,profileConfirmationSample,profilePreparing,profilePermissionWindowRequested,
                                dispatched,profileRequestDispatched,effectInFlight)));
                if("APP_READY".equals(profileConfirmationSample)){
                    profileConfirmationSample="UNAVAILABLE";
                    try{
                        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_CONFIRM);
                        profileConfirmationSample=profileOwnedTask.confirmInitializationReady(Math.min(r.deadline,expires))
                                ?"APP_READY":"WAITING";
                    }catch(ProfileTaskPolicy.Refusal refused){
                        if(!ProfileOwnedTask.verifiedPermissionDuringConfirmation(refused))throw refused;
                        profileConfirmationSample="PERMISSION_PENDING";
                    }
                }
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_PHYSICAL_AFTER);
                requirePermissionPhysicalUnchanged(permissionPhysicalFence(r,
                        initializationConfirmationResampleAllowed(r.operation,config.publicOwnGroupScope!=null,
                                wasReady,profileConfirmationSample,profilePreparing,profilePermissionWindowRequested,
                                dispatched,profileRequestDispatched,effectInFlight)));
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_FINAL_GUARD);
                guard(r,true);
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_STATE_CHECK);
                if("APP_READY".equals(profileConfirmationSample)){
                    profilePreparing=false;profilePreparationState="COMPLETE";
                }else{
                    if(!wasReady||profileConfirmationDeferred||!("WAITING".equals(profileConfirmationSample)
                            ||"PERMISSION_PENDING".equals(profileConfirmationSample)))
                        throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_SETUP_REQUIRED");
                    profileConfirmationDeferred=true;profilePreparationState=profileConfirmationSample;
                }
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PREPARE_DONE_REFRESH);
                refreshProfileTaskEvidence();
            } else if(config.profileTarget!=null&&"launch".equals(r.operation)) {
                dispatched=launchProfile(r);
            } else if(config.profileTarget!=null&&"window".equals(r.operation)) {
                if(config.generalAppLease){
                    finishGeneralStartupDiagnostics("FIRST_WINDOW_REQUEST");profileWindow=readGeneralWindow(r,true);
                }
                else{
                    guard(r,true);
                    if(contactsReadOnlyGroup!=null)profileWindow=contactsReadOnlyGroup.window(r.windowId,r.observedTaskId,Math.min(r.deadline,expires));
                    else{if(profileOwnedTask==null)throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_ACTIVE");
                        profileWindow=profileOwnedTask.window(r.windowId,r.observedTaskId,Math.min(r.deadline,expires));}
                }
                profileWindowRequest=r.requestId;
                refreshProfileTaskEvidence();
            } else if(config.profileTarget!=null&&"profile_notes_target".equals(r.operation)) {
                guard(r,true);ProfileNotesTarget.requireTarget(config.profileTarget);
                if(profileOwnedTask==null||!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("PROFILE_NOTES_TASK_NOT_ACTIVE");
                profileNotesComponent=profilePackages.notesTarget(config.profileTarget,Math.min(r.deadline,expires));
                profileNotesRequest=r.requestId;guard(r,true);refreshProfileTaskEvidence();
            } else if(config.profileTarget!=null&&r.generalNotes!=null) {
                r.generalNotes.authenticate(config);dispatched=dispatchProfileNotes(r);
            } else if(config.profileTarget!=null&&"profile_notes_create".equals(r.operation)) {
                dispatched=dispatchProfileNotes(r);
            } else if(config.profileTarget!=null&&"calendar_probe".equals(r.operation)) {
                probeCalendarWindow(r);
            } else if(config.profileTarget!=null&&"calendar_date".equals(r.operation)) {
                // Dedicated authenticated profile operation. The App sends this
                // only through its private one-use ActionWork/Slot-bound attempt.
                dispatched=dispatchCalendarDate(r);
            } else if(config.profileTarget!=null&&r.generalVisual!=null) {
                if(r.generalVisual.commit())dispatched=clickGeneralVisual(r);else prepareGeneralVisual(r);
            } else if(config.profileTarget!=null&&(GeneralAppBackRequest.OP.equals(r.operation)||r.generalEditCommit!=null)) {
                dispatched=backGeneralApp(r);
            } else if(config.profileTarget!=null&&"back".equals(r.operation)) {
                dispatched=backProfile(r);
            } else if ("web_window".equals(r.operation)) {
                synchronized(dispatchGate){
                    guard(r,true);
                    if(displayId<=1||ownedWebTask==null||webHelperPeer==null||!WebHelperOwnedTask.PACKAGE.equals(r.packageName))
                        throw new BrokerProtocol.Refusal("WEB_WINDOW_OWNED_TASK_UNAVAILABLE");
                    webHelperPeer.requireCurrent();
                    snapshot().requireNoOtherDisplay(r.packageName,displayId);
                    webOwnedWindow=new JSONObject(ownedWebTask.windowEvidence(r.requestId,r.windowId,r.observedTaskId,SystemClock::elapsedRealtime));
                    guard(r,true);webHelperPeer.requireCurrent();webOwnedWindowRequest=r.requestId;
                }
            } else if ("launch".equals(r.operation)||FixedIntentTools.isTool(r.operation)) {
                guard(r, true);
                if(ownedSingleTask!=null||ownedWebTask!=null)throw new BrokerProtocol.Refusal("OWNED_TASK_LAUNCH_ALREADY_ATTEMPTED");
                TaskSnapshot before = snapshot(); before.requireNoOtherDisplay(r.packageName, displayId);
                final FixedIntentTarget fixedTarget;
                final Intent intent;
                final String resolvedType;
                if(FixedIntentTools.isTool(r.operation)){
                    fixedTarget=FixedIntentDispatch.inspect(shell,config.ownerUid,r.operation);
                    if(fixedTarget.uid!=r.targetUid)throw new BrokerProtocol.Refusal("FIXED_TARGET_UID_CHANGED");
                    intent=FixedIntentDispatch.intent(fixedTarget,r.payload,r.notesTitle);
                    resolvedType=FixedIntentTools.forAction(r.operation).mimeType;
                }else{
                    fixedTarget=null;resolvedType=null;
                    Intent base = shell.getPackageManager().getLaunchIntentForPackage(r.packageName);
                    if (base == null || base.getComponent() == null
                        || !r.packageName.equals(base.getComponent().getPackageName()))
                        throw new BrokerProtocol.Refusal("PACKAGE_NOT_LAUNCHABLE");
                    ActivityInfo info = shell.getPackageManager().getActivityInfo(base.getComponent(), 0);
                    if (!info.enabled || !info.exported) throw new BrokerProtocol.Refusal("ACTIVITY_NOT_EXPORTED");
                    Intent nativeHome=BackgroundTaskOrganizer.nativeHome(shell,base);
                    intent = nativeHome!=null ? nativeHome : new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                        .setComponent(base.getComponent()).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_MULTIPLE_TASK);
                }
                final BackgroundOwnedTaskPolicy.Activity initialActivity = launchActivityInfo(
                    intent.getComponent(), r.packageName, fixedTarget == null ? -1 : fixedTarget.uid);
                ActivityOptions options = ActivityOptions.makeBasic().setLaunchDisplayId(displayId);
                synchronized (dispatchGate) {
                    guard(r, true);
                    snapshot().requireNoOtherDisplay(r.packageName, displayId);
                    if (closing.get()) throw new BrokerProtocol.Refusal("SESSION_CLOSING");
                    if(fixedTarget!=null)FixedIntentDispatch.recheck(shell,config.ownerUid,fixedTarget);
                    BackgroundOwnedTaskPolicy.Activity currentActivity = launchActivityInfo(
                        intent.getComponent(), r.packageName, initialActivity.uid);
                    if (!initialActivity.same(currentActivity))
                        throw new BrokerProtocol.Refusal("LAUNCH_ACTIVITY_INFO_CHANGED");
                    guard(r, true);
                    if (WebHelperOwnedTask.PACKAGE.equals(r.packageName)) {
                        if(!webScope()||fixedTarget!=null||ownedWebTask!=null||webHelperPeer==null||displayId<=1
                                ||webHelperPeer.helperUid()!=currentActivity.uid
                                ||!WebHelperOwnedTask.eligible(currentActivity,intent.getFlags()))
                            throw new BrokerProtocol.Refusal("WEB_HELPER_FIXED_TASK_CAPABILITY_UNAVAILABLE");
                        webHelperPeer.requireCurrent();
                        BackgroundTaskOrganizer organizer=new BackgroundTaskOrganizer(activityTasks,options,displayId,
                            () -> { guard(r,true);webHelperPeer.requireCurrent();snapshot().requireNoOtherDisplay(r.packageName,displayId); },
                            () -> { webHelperPeer.requireCurrent();snapshot().requireNoOtherDisplay(r.packageName,displayId); },
                            () -> webOrganizerDeadline(cleanupStarted.get()?cleanupAt+CLEANUP_MS-100:Math.min(r.deadline,expires)));
                        ownedWebTask=new WebHelperOwnedTask(new WebHelperTaskOrganizer(organizer),config.generation,r.requestId,
                                displayId,currentActivity,intent.getFlags());
                        webTaskLaunchAttempted=true;effectInFlight=true;
                        try{ownedWebTask.prepare();}finally{effectInFlight=false;}
                        BackgroundOwnedTaskPolicy.Activity checkedActivity=launchActivityInfo(
                                intent.getComponent(),r.packageName,currentActivity.uid);
                        if(!currentActivity.same(checkedActivity))throw new BrokerProtocol.Refusal("WEB_HELPER_ACTIVITY_CHANGED");
                        webHelperPeer.requireCurrent();ownedWebTask.beforeDispatch();
                    } else if (BackgroundOwnedSingleTask.eligible(currentActivity,intent.getFlags()) && fixedTarget==null) {
                        if(ownedSingleTask!=null)throw new BrokerProtocol.Refusal("OWNED_TASK_LAUNCH_ALREADY_ATTEMPTED");
                        BackgroundTaskOrganizer.recheckHome(shell,currentActivity);
                        BackgroundTaskOrganizer organizer=new BackgroundTaskOrganizer(activityTasks,options,displayId,
                            () -> { guard(r,true); snapshot().requireNoOtherDisplay(r.packageName,displayId); },
                            () -> { snapshot().requireNoOtherDisplay(r.packageName,displayId); },
                            () -> cleanupStarted.get() ? cleanupAt+CLEANUP_MS-100 : Math.min(r.deadline,expires));
                        ownedSingleTask=new BackgroundOwnedSingleTask(organizer,config.generation,r.requestId,
                            displayId,currentActivity,intent.getFlags());
                        effectInFlight=true;
                        try { ownedSingleTask.prepare(); } finally { effectInFlight=false; }
                        BackgroundOwnedTaskPolicy.Activity preparedActivity=launchActivityInfo(
                            intent.getComponent(),r.packageName,currentActivity.uid);
                        if(!currentActivity.same(preparedActivity))throw new BrokerProtocol.Refusal("LAUNCH_ACTIVITY_INFO_CHANGED");
                        BackgroundTaskOrganizer.recheckHome(shell,preparedActivity);
                        ownedSingleTask.beforeDispatch();
                    } else {
                    BackgroundOwnedTaskPolicy.Plan taskPolicy = BackgroundOwnedTaskPolicy.choose(
                        config.generation, displayId, r.packageName, currentActivity, intent.getFlags());
                    taskLaunchPolicies.put(r.requestId, taskLaunchPolicyEvidence(r, currentActivity, taskPolicy));
                    requireIsolatedTaskLaunch(taskPolicy);
                    intent.setFlags(taskPolicy.outboundFlags);
                    // End unchanged standard/document admission.
                    }
                    if(fixedTarget!=null){
                        if(!fixedToolsConsumed.add(r.operation))throw new BrokerProtocol.Refusal("FIXED_TOOL_ALREADY_CONSUMED");
                        fixedIntentProofs.put(r.requestId,withFixedNotesTitle(new JSONObject().put("schema",r.notesTitle==null?"hepta.background-fixed-intent.v1":FixedIntentTools.NAMED_BACKGROUND_SCHEMA)
                            .put("request_id",r.requestId).put("generation",config.generation).put("display_id",displayId)
                            .put("action",r.operation).put("attempt_id",r.attemptId).put("payload_sha256",FixedIntentTarget.payloadSha256(r.payload))
                            .put("target",new JSONObject(fixedTarget.evidence())).put("ordinary_caller_uid",config.ownerUid)
                            .put("resolved_type",resolvedType==null?JSONObject.NULL:resolvedType).put("attempt_consumed",true)
                            .put("goal_independently_verified",false),r.notesTitle));
                    }
                    dispatched = true; launched.add(r.packageName);
                    if(publicNotesCustody!=null){
                        PublicPersonalNotesReader reader=publicNotesReader;
                        if(reader==null)throw new IOException("NOTES_ACTIVE_READER_UNAVAILABLE");
                        reader.markLaunch(publicNotesCustody);
                    }
                    effectInFlight = true;
                    try {
                        // systemMain() supplies a Context but does not register this shell process as
                        // an app process. Context.startActivity would forward its unregistered nonnull
                        // ApplicationThread and ActivityStarter rejects that caller. Use the existing
                        // shell/root Binder identity, null app caller, and the fixed user-0 contract.
                        Object launchResult = startActivityAsUser.invoke(activityTasks,
                            null, "com.android.shell", null, intent, resolvedType, null, null, 0, 0,
                            null, options.toBundle(), 0);
                        if (!(launchResult instanceof Integer) || ((Integer) launchResult).intValue() < 0)
                            throw new BrokerProtocol.Refusal("FRAMEWORK_LAUNCH_NOT_ACCEPTED");
                        if(ownedSingleTask!=null)ownedSingleTask.accepted(((Integer)launchResult).intValue());
                        if(ownedWebTask!=null)ownedWebTask.accepted(((Integer)launchResult).intValue());
                        if(publicNotesCustody!=null&&ownedSingleTask==null&&fixedTarget==null)
                            publicNotesCustody.acceptedOrdinaryLaunch(currentActivity.component,SystemClock.elapsedRealtime());
                    }
                    finally { effectInFlight = false; }
                }
                boolean observed = false;
                while (SystemClock.elapsedRealtime() < r.deadline - 100) {
                    guard(r, true);
                    TaskSnapshot after = snapshot(); after.requireNoOtherDisplay(r.packageName, displayId);
                    verifyLaunchedLocations(after);
                    if (r.packageName.equals(after.singleVisibleTop(displayId))
                        && (ownedSingleTask==null || ownedSingleTask.observe())
                        && (ownedWebTask==null || ownedWebTask.observe())) { observed = true; break; }
                    Thread.sleep(40);
                }
                if (!observed) throw new BrokerProtocol.Refusal("LAUNCH_NOT_OBSERVED_ON_SESSION_DISPLAY");
            } else if ("back".equals(r.operation)) {
                guard(r, true);
                TaskSnapshot current = snapshot(); verifyLaunchedLocations(current);
                String pkg = current.singleVisibleTop(displayId);
                if (pkg == null || !config.packages.contains(pkg)) throw new BrokerProtocol.Refusal("BACK_TARGET_NOT_ALLOWED");
                if (!pkg.equals(r.packageName)) throw new BrokerProtocol.Refusal("BACK_TARGET_CHANGED");
                current.requireNoOtherDisplay(pkg, displayId);
                int uid = shell.getPackageManager().getApplicationInfo(pkg, 0).uid;
                if (uid < 0) throw new BrokerProtocol.Refusal("BACK_TARGET_UID_UNKNOWN");
                if(WebHelperOwnedTask.PACKAGE.equals(pkg)){
                    if(ownedWebTask==null||webHelperPeer==null||uid!=webHelperPeer.helperUid()||!ownedWebTask.observe())
                        throw new BrokerProtocol.Refusal("WEB_BACK_OWNED_TASK_UNAVAILABLE");
                    webHelperPeer.requireCurrent();
                }
                guard(r, true);
                long now = SystemClock.uptimeMillis();
                KeyEvent down = new KeyEvent(now, now, KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_BACK, 0, 0,
                    KeyCharacterMap.VIRTUAL_KEYBOARD, 0, KeyEvent.FLAG_FROM_SYSTEM, InputDevice.SOURCE_KEYBOARD);
                KeyEvent up = new KeyEvent(now, now + 1, KeyEvent.ACTION_UP, KeyEvent.KEYCODE_BACK, 0, 0,
                    KeyCharacterMap.VIRTUAL_KEYBOARD, 0, KeyEvent.FLAG_FROM_SYSTEM, InputDevice.SOURCE_KEYBOARD);
                keyDisplayId.invoke(down, displayId); keyDisplayId.invoke(up, displayId);
                boolean downOk, upOk;
                synchronized (dispatchGate) {
                    guard(r, true);
                    TaskSnapshot fresh = snapshot();
                    if (!r.packageName.equals(fresh.singleVisibleTop(displayId)))
                        throw new BrokerProtocol.Refusal("BACK_TARGET_CHANGED");
                    fresh.requireNoOtherDisplay(r.packageName, displayId);
                    if(WebHelperOwnedTask.PACKAGE.equals(r.packageName)){
                        webHelperPeer.requireCurrent();
                        if(ownedWebTask==null||!ownedWebTask.observe())throw new BrokerProtocol.Refusal("WEB_BACK_OWNED_TASK_CHANGED");
                    }
                    if (closing.get()) throw new BrokerProtocol.Refusal("SESSION_CLOSING");
                    dispatched = true; effectInFlight = true;
                    try {
                        downOk = Boolean.TRUE.equals(injectInput.invoke(inputManager, down, 1, uid));
                        upOk = Boolean.TRUE.equals(injectInput.invoke(inputManager, up, 1, uid));
                    } finally { effectInFlight = false; }
                }
                if (!downOk || !upOk) throw new BrokerProtocol.Refusal("BACK_INJECTION_NOT_CONFIRMED");
                guard(r, true);
            } else throw new BrokerProtocol.Refusal("OPERATION_NOT_ALLOWED");
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.FINAL_OPERATION_GUARD);
            long finalGuardBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.FINAL_GUARD);boolean finalGuardReturned=false;
            try{guard(r, "ACTIVE".equals(state));finalGuardReturned=true;}
            finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.FINAL_GUARD,finalGuardBegan,finalGuardReturned);}
            return response(r, true, null, dispatched);
        } catch (Throwable error) {
            // Preserve the actual first exception before cleanup changes state or retires admission.
            // Diagnostic collection is bounded and can never replace the original failure.
            try{publicPolicyFailures.recordOperation(r.operation,r.requestId,code(error),error,SystemClock.elapsedRealtime());}
            catch(Throwable ignored){}
            if(config.profileTarget!=null)dispatched|=profileRequestDispatched;
            // Arm only the original authenticated read before cleanup retires
            // admission. No effect, successful response or new peer is covered.
            PublicPreparationErrorReply failureReply=preparationErrorReply;
            if(failureReply!=null)failureReply.arm(r,connection,SystemClock.elapsedRealtime(),CLEANUP_MS,
                    closing.get(),dispatched,profileRequestDispatched,effectInFlight);
            beginCleanup(code(error));
            awaitCleanup(Math.max(1, Math.min(cleanupBudgetMs(), r.deadline - SystemClock.elapsedRealtime())));
            serve = false;
            return response(r, false, code(error), dispatched);
        } finally {
            publicPolicyFailures.finishPrepare(r.requestId,SystemClock.elapsedRealtime());
            if(config.profileTarget!=null)activeProfileRequest=null;
        }
    }

    private void guard(BrokerProtocol.Request r, boolean active) throws Exception {
        generalLaunchBudget.check(r,SystemClock.elapsedRealtime(),expires);
        if (closing.get()) throw new BrokerProtocol.Refusal("SESSION_CLOSING");
        long policyBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.GUARD_POLICY);boolean policyReturned=false;
        try{requireUnlocked();policyReturned=true;}
        finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.GUARD_POLICY,policyBegan,policyReturned);}
        if(config.profileTarget!=null){
            long installationBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.GUARD_INSTALLATION);boolean installationReturned=false;
            try{recheckProfile(true,Math.min(r.deadline,expires));installationReturned=true;}
            finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.GUARD_INSTALLATION,installationBegan,installationReturned);}
        }
        if (active) {
            if (!"ACTIVE".equals(state)) throw new BrokerProtocol.Refusal("SESSION_NOT_ACTIVE");
            long displayBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.GUARD_DISPLAY);boolean displayReturned=false;
            try{verifyDisplay();displayReturned=true;}
            finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.GUARD_DISPLAY,displayBegan,displayReturned);}
        }
    }

    private void recheckProfile(boolean ready,long deadline)throws Exception {
        if(profilePackages==null)throw new BrokerProtocol.Refusal("PROFILE_PLATFORM_UNAVAILABLE");
        ProfilePackages.Readback actual=profilePackages.readBound(config.profileTarget,ready,deadline);
        if(!config.profileTarget.same(actual.target))throw new BrokerProtocol.Refusal("PROFILE_INSTALLATION_IDENTITY_CHANGED");
        profileReadback=actual;
    }
    private ProfileTaskPolicy.Snapshot profileTargetSnapshot()throws Exception{
        return config.publicOwnGroupScope==null?BackgroundTaskOrganizer.profileSnapshot(activityTasks)
                :ProfileTaskPlatform.targetSnapshot(activityTasks,config.profileTarget,profileReadback.activity,()->profileDeadline());
    }
    private ProfilePackages.Readback profilePreflight(long deadline)throws Exception{
        if(config.publicOwnGroupScope==null)return ProfileTaskPlatform.preflight(activityTasks,profilePackages,config.profileTarget,deadline);
        ProfilePackages.Readback actual=ProfileTaskPlatform.publicPreflight(activityTasks,profilePackages,config.profileTarget,deadline);
        long began=SystemClock.elapsedRealtime();String raw=BackgroundTaskOrganizer.profileRecents(()->deadline);
        ProfileTaskPolicy.Snapshot current=BackgroundTaskOrganizer.profileSnapshot(activityTasks)
                .withResolvedActivity(actual.target,actual.activity);
        if(publicProfileHistory==null){PublicProfileRecentHistory.Snapshot admitted=
                actual.target instanceof ExplicitProfileTarget
                        ?(!config.generalAppLease&&config.protocolVersion()==BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                            ?PublicProfileRecentHistory.currentReadOnlyHistory(raw,actual.target,current,began,deadline,SystemClock::elapsedRealtime)
                            :PublicProfileRecentHistory.currentAbsence(raw,actual.target,current,began,deadline,SystemClock::elapsedRealtime))
                        :PublicProfileRecentHistory.currentTargetHistory(raw,actual.target,current,began,deadline,SystemClock::elapsedRealtime);
            publicProfileHistory=config.generalAppLease
                    ?PublicProfileRecentHistory.ordinaryGeneralBaseline(admitted,config.publicOwnGroupScope,began,deadline,SystemClock::elapsedRealtime)
                    :new PublicProfileRecentHistory.Baseline(admitted,SystemClock.elapsedRealtime());}
        else publicProfileHistory.requireCurrentTargetAbsent(raw,actual.target,current,began,deadline,SystemClock::elapsedRealtime);
        if(config.protocolVersion()==BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION&&ContactsReadOnlyPlan.applies(actual.target)){
            if(config.generalAppLease)throw new BrokerProtocol.Refusal("CONTACTS_READONLY_DOMAIN_REQUIRED");
            if(contactsReadOnlyPlan==null)contactsReadOnlyPlan=profilePackages.contactsPlan((ExplicitProfileTarget)actual.target,deadline);
            else profilePackages.requireContactsPlan(contactsReadOnlyPlan,true,deadline);
            ContactsReadOnlyPlan.requireAbsent(current,PublicOwnGroupPhysicalFence.inspectHistoryCandidates(raw),contactsReadOnlyPlan);
        }
        // Both actual Binder samples still reject the selected target; unrelated
        // physical tasks require independent full UID/Recents identity joins.
        ProfileTaskPlatform.targetSnapshot(activityTasks,actual.target,actual.activity,()->deadline).requireDedicatedEmpty(actual.target);return actual;
    }
    private long profileDeadline(){
        Long retainedDeadline=retainedReadDeadline.get();
        if(retainedDeadline!=null)return retainedDeadline.longValue();
        ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;
        if(cleanupStarted.get()&&normal!=null)return normal.ioDeadline();
        ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;
        if(cleanupStarted.get()&&contacts!=null&&contacts.hasClose())return contacts.ioDeadline();
        return cleanupStarted.get()?cleanupAt+cleanupBudgetMs()-100:
                Math.min(expires,requestDeadline>0?requestDeadline:started+STARTUP_MS);
    }
    private void profileActiveGuard()throws Exception {
        BrokerProtocol.Request request=activeProfileRequest;
        if(request==null)throw new BrokerProtocol.Refusal("PROFILE_ACTIVE_REQUEST_MISSING");
        guard(request,true);
    }
    private void requireUnlaunchedProfileEmpty()throws Exception {
        long began=SystemClock.elapsedRealtime(),deadline=profileDeadline();
        ProfileTaskPolicy.Snapshot snapshot=profileTargetSnapshot();
        snapshot.requireDedicatedEmpty(config.profileTarget);
        String raw=BackgroundTaskOrganizer.profileRecents(()->profileDeadline());
        if(config.publicOwnGroupScope==null)ProfileTaskPolicy.Recents.parse(raw).requireDedicatedEmpty(config.profileTarget);
        else{
            if(publicProfileHistory==null)throw new BrokerProtocol.Refusal("PUBLIC_HISTORY_BASELINE_UNAVAILABLE");
            ProfileTaskPolicy.Snapshot current=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
            if(publicProfileHistory.currentUnassignedHistory()){
                recheckProfile(false,deadline);
                current=current.withResolvedActivity(config.profileTarget,profileReadback.activity);
            }
            publicProfileHistory.requireCurrentTargetAbsent(raw,config.profileTarget,current,began,deadline,SystemClock::elapsedRealtime);
        }
        if(contactsReadOnlyPlan!=null)
            ContactsReadOnlyPlan.requireAbsent(snapshot,PublicOwnGroupPhysicalFence.inspectHistoryCandidates(raw),contactsReadOnlyPlan);
        for(ProfileTaskPolicy.Root root:snapshot.roots)if(root.display==displayId)
            throw new BrokerProtocol.Refusal("PROFILE_FOREIGN_ROOT_ON_DISPLAY");
    }
    private void requirePermissionPreparing(BrokerProtocol.Request r)throws Exception{
        guard(r,true);
        if(!profilePreparing||profileOwnedTask==null||permissionPhysicalBaseline==null)
            throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_PREPARATION_NOT_ACTIVE");
    }
    private java.util.Map<Integer,String> permissionPhysicalFence(BrokerProtocol.Request r)throws Exception{
        return permissionPhysicalFence(r,false);
    }
    private java.util.Map<Integer,String> permissionPhysicalFence(BrokerProtocol.Request r,boolean permissionExitRetryAllowed)throws Exception{
        if(config.publicOwnGroupScope!=null)return publicPermissionPhysicalFence(r,permissionExitRetryAllowed).physicalAudit;
        if(permissionControllerUi!=null){
            guard(r,true);permissionControllerUi.requirePeer(config.ownerUid,activeRequestPeerPid);
            java.util.Map<Integer,String> value=PublicOwnGroupPhysicalReader.readControllerInitialization(windowManager,displays,
                    activityTasks,config.profileTarget,permissionControllerUi,()->Math.min(r.deadline,expires));
            guard(r,true);return value;
        }
        guard(r,true);java.util.Map<Integer,String> value=config.publicOwnGroupScope==null?
                ProfilePermissionPhysicalReader.read(windowManager,displays,config.profileTarget.profile.userId,()->Math.min(r.deadline,expires)):
                PublicOwnGroupPhysicalReader.read(windowManager,displays,config.profileTarget,()->Math.min(r.deadline,expires));
        guard(r,true);return value;
    }
    private PublicOwnGroupPhysicalReader.InitializationRead publicPermissionPhysicalFence(BrokerProtocol.Request r,
            boolean permissionExitRetryAllowed)throws Exception{
        return publicPermissionPhysicalFence(r,permissionExitRetryAllowed,false);
    }
    private PublicOwnGroupPhysicalReader.InitializationRead publicPermissionPhysicalFence(BrokerProtocol.Request r,
            boolean permissionExitRetryAllowed,boolean taskInfoRetryAllowed)throws Exception{
        return publicPermissionPhysicalFence(r,permissionExitRetryAllowed,taskInfoRetryAllowed,false);
    }
    private PublicOwnGroupPhysicalReader.InitializationRead publicPermissionPhysicalFence(BrokerProtocol.Request r,
            boolean permissionExitRetryAllowed,boolean taskInfoRetryAllowed,boolean permissionPairReadRetryAllowed)throws Exception{
        if(permissionPairReadRetryAllowed&&!generalPermissionPairResampleAllowed(r,false))
            throw new IOException("GENERAL_PERMISSION_PAIR_READ_SCOPE_INVALID");
        if(taskInfoRetryAllowed&&!(permissionExitRetryAllowed&&r!=null&&"prepare_state".equals(r.operation)
                &&config.profileTarget instanceof ProfileTarget&&"ctrip.android.view".equals(config.profileTarget.packageName)
                &&profilePreparing&&"APP_READY".equals(profilePreparationState)&&!profilePermissionWindowRequested
                &&!profileRequestDispatched&&!effectInFlight))
            throw new IOException("PROFILE_INITIALIZATION_TASKINFO_SCOPE_INVALID");
        guard(r,true);if(permissionControllerUi!=null)permissionControllerUi.requirePeer(config.ownerUid,activeRequestPeerPid);
        // The already authenticated no-effect prepare scope is the only entry.
        // The original owner, not this broker wrapper, consumes its shared one-read budget.
        OwnedPermissionReadRetry.Scope recentRetry=permissionPairReadRetryAllowed?
                OwnedPermissionReadRetry.open(profileOwnedTask,config.profileTarget,displayId,
                        config.publicOwnGroupScope.taskId,config.generation,config.publicOwnGroupScope.sha256,
                        r.requestId,Math.min(r.deadline,expires),SystemClock::elapsedRealtime):null;
        try{
            PublicOwnGroupPhysicalReader.InitializationRead value=PublicOwnGroupPhysicalReader.readInitialization(windowManager,displays,activityTasks,
                    publicOwnGroupFramework,config.publicOwnGroupScope,config.profileTarget,displayId,displayName,permissionControllerUi,profileOwnedTask,
                    permissionExitRetryAllowed,taskInfoRetryAllowed,permissionPairReadRetryAllowed,
                    profileReadback.activity,()->Math.min(r.deadline,expires));
            guard(r,true);permissionProjectionCurrent=value.projection;permissionPhysicalAudit=value.physicalAudit;return value;
        }finally{
            if(recentRetry!=null){
                try{
                    java.util.Map<String,Object> evidence=recentRetry.evidence();
                    if(!evidence.isEmpty())ownedPermissionRecentReread=evidence;
                }finally{recentRetry.close();}
            }
        }
    }
    /** This call is after the original General Sequence authentication in perform.
     * A historical permission_window request is a read, not input authority.
     * Only this no-effect prepare_state may opt into the typed pair replacement;
     * the older history/cookie/task-info gates retain their own booleans. */
    private boolean generalPermissionPairResampleAllowed(BrokerProtocol.Request r,boolean dispatched){
        boolean runtimeHandoff=r!=null&&r==activeProfileRequest&&config.generalAppLease
                &&generalPermissionSequence!=null&&r.generalPermission!=null&&r.generalPermission.runtimeHandoff;
        boolean ctrip=config.profileTarget instanceof ProfileTarget&&config.profileTarget.profile.userId==10
                &&"ctrip.android.view".equals(config.profileTarget.packageName);
        return initializationGeneralPermissionPairResampleAllowed(r==null?null:r.operation,
                config.publicOwnGroupScope!=null,runtimeHandoff,ctrip,profilePreparationState,profilePreparing,
                dispatched,profileRequestDispatched,effectInFlight);
    }
    static boolean initializationGeneralPermissionPairResampleAllowed(String operation,boolean publicScope,
            boolean authenticatedRuntimeHandoff,boolean ctripTarget,String sampledState,boolean preparing,
            boolean dispatched,boolean requestDispatched,boolean effectInFlight){
        return publicScope&&authenticatedRuntimeHandoff&&ctripTarget&&"prepare_state".equals(operation)
                &&"APP_READY".equals(sampledState)&&preparing&&!dispatched&&!requestDispatched&&!effectInFlight;
    }
    private void acceptPermissionPreparationRead(PublicOwnGroupPhysicalReader.InitializationRead value)throws Exception{
        requirePermissionPhysicalUnchanged(value.physicalAudit);
        // Report the actual accepted full sample, which can supersede the
        // preliminary state read after a bounded permission-exit replacement.
        profilePreparationState=value.requireOwnedPreparationState();
    }
    private void requirePermissionPhysicalUnchanged(java.util.Map<Integer,String> actual)throws Exception{
        if(config.publicOwnGroupScope!=null){
            if(permissionPhysicalBaseline==null||actual==null||actual!=permissionPhysicalAudit||permissionProjectionBaseline==null
                    ||!permissionProjectionBaseline.same(permissionProjectionCurrent))
                throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_PUBLIC_OWNERSHIP_CHANGED");
            return;
        }
        if(permissionPhysicalBaseline==null||!permissionPhysicalBaseline.equals(actual))
            throw new BrokerProtocol.Refusal("PROFILE_PERMISSION_PHYSICAL_DISPLAY_CHANGED");
    }
    private boolean launchProfile(BrokerProtocol.Request r)throws Exception{return launchProfile(r,false);}
    private boolean launchProfile(BrokerProtocol.Request r,boolean initialization)throws Exception {
        markExplicitLaunch032();
        if(config.generalAppLease)generalProfileLaunchAttempted=true;
        final boolean fusedPrepareGuards=initialization&&config.generalAppLease
                &&config.publicOwnGroupScope!=null&&config.profileTarget!=null;
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_LAUNCH_GUARD);
        // The dispatchGate path below still performs the complete current guard
        // before any task operation; only in-memory intent/options precede it.
        if(!fusedPrepareGuards)guard(r,true);
        if(profileOwnedTask!=null||contactsReadOnlyGroup!=null)throw new BrokerProtocol.Refusal("PROFILE_LAUNCH_ALREADY_ATTEMPTED");
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_INTENT_AND_OPTIONS);
        final ProfileTaskPolicy.Activity initial=profileReadback.activity;
        initial.requireEligible(config.profileTarget);
        final Intent intent=ProfilePackages.launchIntent(profileReadback.target);
        final ActivityOptions options=ActivityOptions.makeBasic().setLaunchDisplayId(displayId);
        if(contactsReadOnlyPlan!=null){
            if(initialization||config.generalAppLease||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION)
                throw new BrokerProtocol.Refusal("CONTACTS_READONLY_DOMAIN_REQUIRED");
            return launchContactsReadOnly(r,initial,intent,options);
        }
        synchronized(dispatchGate){
            try(PublicProfileReadGate.Permit ignored=config.publicOwnGroupScope==null?null:enterPublicProfileReadGate()){
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_EMPTY_TASK_GUARD);
            guard(r,true);requireUnlaunchedProfileEmpty();
            if(!initial.same(profileReadback.activity))throw new BrokerProtocol.Refusal("PROFILE_ACTIVITY_INFO_CHANGED");
            profilePlatform=new ProfileTaskPlatform(activityTasks,options,displayId,profilePackages,
                    config.profileTarget,()->profileActiveGuard(),()->profileDeadline(),config.publicOwnGroupScope!=null);
            profileOwnedTask=new ProfileOwnedTask(profilePlatform,config.profileTarget,config.generation,r.requestId,displayId,publicProfileHistory);
            if(config.publicOwnGroupScope!=null){
                final ProfileOwnedTask originalOwner=profileOwnedTask;
                final ProfileTaskPlatform originalPlatform=profilePlatform;
                originalPlatform.bindDetachedPhysicalAudit((read,until)->{
                    if(profileOwnedTask!=originalOwner||profilePlatform!=originalPlatform||!closing.get()
                            ||!publicAdmissionRetired.get()||virtual==null||virtual!=publicCreateReturnedHandle
                            ||createInFlight||effectInFlight||SystemClock.elapsedRealtime()>=until)
                        throw new IOException("OWNED_RECENT_PHYSICAL_OWNER_CHANGED");
                    publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                    PublicOwnGroupPhysicalReader.readRetainedCleanup(windowManager,displays,config.profileTarget,read,()->until);
                });
            }
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_ROOT_PREPARE);
            effectInFlight=true;
            try{profileOwnedTask.prepare();}finally{effectInFlight=false;}
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_BEFORE_DISPATCH);
            if(config.generalAppLease&&!initialization)prepareGeneralProfileDispatch(r,initial);
            else{
                if(!fusedPrepareGuards){
                    guard(r,true);
                    if(!initial.same(profileReadback.activity))throw new BrokerProtocol.Refusal("PROFILE_ACTIVITY_INFO_CHANGED");
                }
                // beforeDispatch retains both original platform.guard calls.
                // Check ActivityInfo after its final fresh guard, before launch.
                profileOwnedTask.beforeDispatch();
                if(fusedPrepareGuards&&!initial.same(profileReadback.activity))
                    throw new BrokerProtocol.Refusal("PROFILE_ACTIVITY_INFO_CHANGED");
            }
            profileRequestDispatched=true;effectInFlight=true;
            try{
                // Explicit target user under the existing root Binder identity. No current-user
                // fallback, task-ID override, reparenting, user switch or cross-profile intent proxy.
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_START_ACTIVITY);
                Object result=startActivityAsUser.invoke(activityTasks,null,"com.android.shell",null,
                        intent,null,null,null,0,0,null,options.toBundle(),config.profileTarget.profile.userId);
                if(!(result instanceof Integer))throw new BrokerProtocol.Refusal("PROFILE_START_RESULT_UNAVAILABLE");
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_START_ACCEPTED);
                profileOwnedTask.accepted((Integer)result);
                launched.add(r.packageName);
            }finally{effectInFlight=false;}
            }
        }
        boolean observed=false;
        while(SystemClock.elapsedRealtime()<Math.min(r.deadline,expires)-100){
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_WAIT_GUARD);
            guard(r,true);
            if(initialization){
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_INITIALIZATION_READ);
                profilePreparationState=profileOwnedTask.initializationState(Math.min(r.deadline,expires));
                if(!"WAITING".equals(profilePreparationState)){observed=true;break;}
            }else if(config.generalAppLease
                    ?profileOwnedTask.observeGeneralLaunch(config,Math.min(r.deadline,expires))
                    :profileOwnedTask.observe()){observed=true;break;}
            Thread.sleep(40);
        }
        if(!observed)throw new BrokerProtocol.Refusal("PROFILE_LAUNCH_NOT_OBSERVED");
        if(initialization){
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_PHYSICAL_AFTER_LAUNCH);
            requirePermissionPhysicalUnchanged(permissionPhysicalFence(r,
                    initializationLaunchPermissionExitRetryAllowed(r.operation,config.publicOwnGroupScope!=null,
                            profilePreparationState,profilePreparing,profilePermissionWindowRequested,
                            profileRequestDispatched,effectInFlight)));
        }
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.PROFILE_REFRESH_EVIDENCE);
        refreshProfileTaskEvidence();
        return true;
    }
    private boolean launchContactsReadOnly(BrokerProtocol.Request r,ProfileTaskPolicy.Activity initial,Intent intent,ActivityOptions options)throws Exception{
        synchronized(dispatchGate){
            try(PublicProfileReadGate.Permit ignored=enterPublicProfileReadGate()){
                guard(r,true);requireUnlaunchedProfileEmpty();
                if(!initial.same(profileReadback.activity)||contactsReadOnlyGroup!=null||profileOwnedTask!=null)
                    throw new BrokerProtocol.Refusal("CONTACTS_LAUNCH_BINDING_CHANGED");
                profilePlatform=new ProfileTaskPlatform(activityTasks,options,displayId,profilePackages,
                        config.profileTarget,()->profileActiveGuard(),()->profileDeadline(),true);
                contactsReadOnlyGroup=new ContactsReadOnlyGroup(profilePlatform,contactsReadOnlyPlan,
                        config.generation,r.requestId,displayId,publicProfileHistory,config.publicOwnGroupScope.sha256);
                effectInFlight=true;try{contactsReadOnlyGroup.prepare();}finally{effectInFlight=false;}
                guard(r,true);contactsReadOnlyGroup.beforeDispatch();
                profileRequestDispatched=true;effectInFlight=true;
                try{
                    Object result=startActivityAsUser.invoke(activityTasks,null,"com.android.shell",null,
                            intent,null,null,null,0,0,null,options.toBundle(),config.profileTarget.profile.userId);
                    if(!(result instanceof Integer))throw new BrokerProtocol.Refusal("PROFILE_START_RESULT_UNAVAILABLE");
                    contactsReadOnlyGroup.accepted(((Integer)result).intValue());launched.add(r.packageName);
                }finally{effectInFlight=false;}
            }
        }
        if(!contactsReadOnlyGroup.observeUntil(Math.min(r.deadline,expires)-100))throw new BrokerProtocol.Refusal("CONTACTS_LAUNCH_NOT_OBSERVED");
        refreshProfileTaskEvidence();return true;
    }
    /** Consolidate only the adjacent General launch pre-dispatch phase.
     * The owned method still invokes the real active broker guard before and
     * after its complete installation/root/child/history reads. These local
     * checks bind that invocation to the same original request object. */
    private void prepareGeneralProfileDispatch(BrokerProtocol.Request r,ProfileTaskPolicy.Activity initial)throws Exception{
        final ProfileOwnedTask tasks=profileOwnedTask;
        requireGeneralProfileDispatch(r,tasks);
        tasks.beforeGeneralDispatch(config,r,initial,generalLaunchBudget);
        requireGeneralProfileDispatch(r,tasks);
    }
    private void requireGeneralProfileDispatch(BrokerProtocol.Request r,ProfileOwnedTask tasks)throws Exception{
        if(r==null||r!=activeProfileRequest||config==null||!config.generalAppLease
                ||config.publicOwnGroupScope==null||config.profileTarget==null
                ||!"launch".equals(r.operation)||r.generalBack!=null||r.generalEditCommit!=null
                ||!config.generation.equals(r.generation)||!config.profileTarget.sha256.equals(r.profileTargetSha256)
                ||!config.publicOwnGroupScope.sha256.equals(r.displayScopeSha256)
                ||!config.profileTarget.packageName.equals(r.packageName)
                ||expires!=config.expiresElapsedMs||requestDeadline!=Math.min(r.deadline,expires)
                ||profilePreparing||profileRequestDispatched||effectInFlight)
            throw new BrokerProtocol.Refusal("GENERAL_LAUNCH_DISPATCH_BINDING_CHANGED");
        generalLaunchBudget.check(r,SystemClock.elapsedRealtime(),expires);
        if(closing.get())throw new BrokerProtocol.Refusal("SESSION_CLOSING");
        if(publicAdmissionRetired.get())throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_RETIRED");
        if(!"ACTIVE".equals(state)||displayId<=1)throw new BrokerProtocol.Refusal("SESSION_NOT_ACTIVE");
        if(tasks==null||tasks!=profileOwnedTask)throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_ACTIVE");
    }
    private static JSONObject withFixedNotesTitle(JSONObject proof,String title)throws Exception{
        if(title!=null){
            FixedIntentTools.validateNotesTitle("notes.create",title);
            proof.put("notes_title_extra_name",FixedIntentTools.NOTES_TITLE_EXTRA)
                    .put("notes_title_sha256",FixedIntentTarget.payloadSha256(title));
        }
        return proof;
    }
    /** Compiled SEND within one already owned managed Notes leaf; no main-display route. */
    private boolean dispatchProfileNotes(BrokerProtocol.Request r)throws Exception{
        guard(r,true);ProfileNotesTarget.requireTarget(config.profileTarget);
        if(config.publicOwnGroupScope==null||profileOwnedTask==null||profilePreparing)
            throw new BrokerProtocol.Refusal("PROFILE_NOTES_ACTIVE_SCOPE_REQUIRED");
        final long deadline=Math.min(r.deadline,expires);
        ProfileNotesTarget metadata=profilePackages.notesTarget(config.profileTarget,deadline);
        if((r.generalNotes==null&&!metadata.sha256.equals(r.notesComponentSha256))||metadata.target.fullUid!=r.targetUid)
            throw new BrokerProtocol.Refusal("PROFILE_NOTES_COMPONENT_CHANGED");
        WindowOwnership before=profileOwnedTask.window(r.windowId,r.observedTaskId,deadline);
        if(r.generalNotes!=null)r.generalNotes.requireCurrent(config.profileTarget,config.generation,displayId,before,SystemClock.elapsedRealtime());
        ProfileOwnedTask.NotesLaunch plan=profileOwnedTask.prepareNotes(metadata,before,r.attemptId,deadline);
        FixedIntentTools.forAction("notes.create").validatePayload(r.payload);
        Intent intent=FixedIntentDispatch.intent(FixedIntentTarget.managedNotes(metadata),r.payload,r.notesTitle)
                .setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        synchronized(dispatchGate){
            guard(r,true);ProfileNotesTarget fresh=profilePackages.notesTarget(config.profileTarget,deadline);
            if(r.generalNotes!=null)r.generalNotes.requireCurrent(config.profileTarget,config.generation,displayId,before,SystemClock.elapsedRealtime());
            final ActivityOptions options=ActivityOptions.makeBasic().setLaunchDisplayId(displayId);
            profileOwnedTask.claimNotes(plan,fresh,(root,cookie,leafId)->profilePlatform.bindNotesLeaf(options,root,cookie,leafId));
            guard(r,true);if(!fixedToolsConsumed.add("profile_notes_create"))throw new BrokerProtocol.Refusal("PROFILE_NOTES_ALREADY_CONSUMED");
            profileRequestDispatched=true;effectInFlight=true;
            try{
                Object result=startActivityAsUser.invoke(activityTasks,null,"com.android.shell",null,intent,"text/plain",null,null,0,0,null,
                        options.toBundle(),config.profileTarget.profile.userId);
                if(!(result instanceof Integer))throw new BrokerProtocol.Refusal("PROFILE_NOTES_START_RESULT_UNAVAILABLE");
                profileOwnedTask.notesReturned(plan,((Integer)result).intValue());
            }finally{effectInFlight=false;}
        }
        boolean observed=false;
        while(SystemClock.elapsedRealtime()<deadline-100){
            guard(r,true);if(profileOwnedTask.confirmNotes(plan)){observed=true;break;}Thread.sleep(40);
        }
        if(!observed)throw new BrokerProtocol.Refusal("PROFILE_NOTES_EDITOR_NOT_OBSERVED_IN_ORIGINAL_LEAF");
        if(!metadata.same(profilePackages.notesTarget(config.profileTarget,deadline)))throw new BrokerProtocol.Refusal("PROFILE_NOTES_COMPONENT_CHANGED");
        guard(r,true);refreshProfileTaskEvidence();
        JSONObject notesProof=withFixedNotesTitle(new JSONObject().put("schema",r.generalNotes!=null?GeneralAppNotesCreateRequest.RESULT_SCHEMA:
                r.notesTitle==null?"hepta.profile-notes-fixed-intent.v1":FixedIntentTools.NAMED_PROFILE_SCHEMA)
                .put("request_id",r.requestId).put("generation",config.generation).put("display_id",displayId)
                .put("action","notes.create").put("attempt_id",r.attemptId).put("payload_sha256",FixedIntentTarget.payloadSha256(r.payload))
                .put("target",new JSONObject(FixedIntentTarget.managedNotes(metadata).evidence()))
                .put("owned_window_before_wire",before.wire()).put("same_leaf",new JSONObject(plan.evidence()))
                .put("attempt_consumed",true).put("resolved_type","text/plain").put("saved_note_verified",false),r.notesTitle);
        if(r.generalNotes!=null)notesProof.put("general_origin",new JSONObject(r.generalNotes.evidence()))
                .put("profile_notes_component_wire",metadata.wire());
        fixedIntentProofs.put(r.requestId,notesProof);
        return true;
    }
    /** Read-only ROM qualification. It cannot consume a calendar model intent or inject input. */
    private void probeCalendarWindow(BrokerProtocol.Request r)throws Exception {
        final long entered=SystemClock.elapsedRealtime();
        final long deadline=Math.min(Math.min(r.deadline,expires),entered>Long.MAX_VALUE-4000?Long.MAX_VALUE:entered+4000);
        final java.util.Map<String,Object> proof=new java.util.LinkedHashMap<String,Object>();
        proof.put("schema","hepta.calendar-window-probe.v1");proof.put("request_id",r.requestId);
        proof.put("generation",config.generation);proof.put("target_sha256",r.profileTargetSha256);
        proof.put("display_scope_sha256",r.displayScopeSha256);proof.put("entered_elapsed_ms",entered);
        proof.put("original_request_deadline_elapsed_ms",r.deadline);proof.put("probe_deadline_elapsed_ms",deadline);
        proof.put("grants_dispatch",false);proof.put("input_attempts",0);proof.put("dispatched",false);
        proof.put("calendar_date_effect_integrated",false);proof.put("qualified",false);
        proof.put("phase","admission");
        calendarProbeRequest=r.requestId;calendarProbeEvidence=new JSONObject(proof);
        WindowInfosCapture capture=null;Throwable firstFailure=null;
        try{
            if(config.publicOwnGroupScope==null||config.profileTarget==null
                    ||!ProfileTarget.CTRIP.equals(config.profileTarget.packageName)
                    ||!ProfileTarget.CTRIP.equals(r.packageName)||r.windowId<0||r.observedTaskId<=0)
                throw new BrokerProtocol.Refusal("CALENDAR_PROBE_SCOPE_REQUIRED");
            guard(r,true);
            if(profileOwnedTask==null)throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_ACTIVE");
            WindowOwnership first=profileOwnedTask.window(r.windowId,r.observedTaskId,deadline);
            first.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
            DisplayGeometry geometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!displayName.equals(geometry.name))throw new BrokerProtocol.Refusal("INPUT_OWNED_DISPLAY_CHANGED");
            AccessibilityWindowTokens.Read before=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
            proof.put("namespace_before",new JSONObject(before.evidence()));proof.put("owned_window_before",new JSONObject(first.evidence()));
            proof.put("display_before",new JSONObject(geometry.evidence()));
            synchronized(dispatchGate){
                guard(r,true);
                if(calendarWindowCapture!=null)throw new BrokerProtocol.Refusal("INPUT_LISTENER_SLOT_OCCUPIED");
                capture=new WindowInfosCapture(deadline);calendarWindowCapture=capture;
            }
            proof.put("phase","register_and_callback");capture.register();
            InputChannelIsolation.Census census=capture.awaitCallback();
            proof.put("phase","current_window_binding");capture.requireCurrent(census);
            guard(r,true);
            WindowOwnership fresh=profileOwnedTask.window(r.windowId,r.observedTaskId,deadline);
            fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
            if(first.taskId!=fresh.taskId||first.parentTaskId!=fresh.parentTaskId||first.fullUid!=fresh.fullUid
                    ||!first.taskTokenId.equals(fresh.taskTokenId))throw new BrokerProtocol.Refusal("INPUT_OWNED_TASK_CHANGED");
            AccessibilityWindowTokens.Read after=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
            before.requireSame(after);
            DisplayGeometry finalGeometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!geometry.sameSize(finalGeometry)||geometry.rotation!=finalGeometry.rotation
                    ||!geometry.name.equals(finalGeometry.name))throw new BrokerProtocol.Refusal("INPUT_OWNED_DISPLAY_CHANGED");
            InputChannelIsolation.Match match;
            synchronized(dispatchGate){
                guard(r,true);
                if(calendarWindowCapture!=capture)throw new BrokerProtocol.Refusal("INPUT_LISTENER_OWNER_CHANGED");
                capture.requireCurrent(census);
                fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
                match=InputChannelIsolation.inspect(census,new InputChannelIsolation.Expected(displayId,
                        profileReadback.target.fullUid,profileReadback.target.profile.userId,after.namespaceUserId,
                        r.windowId,r.observedTaskId,r.packageName,finalGeometry.width,finalGeometry.height,
                        finalGeometry.rotation,after.token),SystemClock.elapsedRealtime(),deadline);
                if(!(match.target.inputToken instanceof IBinder)||!((IBinder)match.target.inputToken).isBinderAlive())
                    throw new BrokerProtocol.Refusal("INPUT_CHANNEL_TOKEN_NOT_LIVE");
                capture.requireCurrent(census);
            }
            proof.put("namespace_after",new JSONObject(after.evidence()));proof.put("owned_window_after",new JSONObject(fresh.evidence()));
            proof.put("display_after",new JSONObject(finalGeometry.evidence()));proof.put("isolation",new JSONObject(match.evidence()));
            proof.put("phase","unregister_and_local_drain");
        }catch(Throwable error){
            firstFailure=error;proof.put("first_failure",code(error));
            if(error instanceof Exception)throw (Exception)error;if(error instanceof Error)throw (Error)error;
            throw new IllegalStateException(error);
        }finally{
            if(capture!=null){
                try{capture.unregisterAndDrain(Math.min(expires,r.deadline));}
                catch(InputChannelIsolation.Refusal closingFailure){
                    proof.put("listener_close_failure",closingFailure.code);
                    if(firstFailure==null){firstFailure=closingFailure;proof.put("first_failure",closingFailure.code);}
                }
                proof.put("listener_lifecycle",new JSONObject(capture.evidence()));
                synchronized(dispatchGate){if(calendarWindowCapture==capture&&capture.locallyDrained())calendarWindowCapture=null;}
            }
            proof.put("read_finished_elapsed_ms",SystemClock.elapsedRealtime());calendarProbeEvidence=new JSONObject(proof);
        }
        if(firstFailure!=null){
            if(firstFailure instanceof Exception)throw (Exception)firstFailure;
            throw new IllegalStateException(firstFailure);
        }
        if(SystemClock.elapsedRealtime()>=deadline)throw new BrokerProtocol.Refusal("INPUT_PROBE_DEADLINE");
        if(capture==null||!capture.locallyDrained())throw new BrokerProtocol.Refusal("INPUT_LISTENER_DRAIN_UNKNOWN");
        proof.put("qualified",true);proof.put("phase","readonly_window_channel_isolation_verified");
        proof.put("qualified_elapsed_ms",SystemClock.elapsedRealtime());calendarProbeEvidence=new JSONObject(proof);
    }

    /**
     * Dedicated calendar_date implementation reached only from that perform branch.
     * Current owner/window/channel qualification still runs before the one DOWN.
     * The authenticated wire is intent data, not a substitute for the App's
     * private one-use CalendarInputAttempt from the original ActionWork/Slot.
     */
    private boolean dispatchCalendarDate(BrokerProtocol.Request r)throws Exception{
        final long entered=SystemClock.elapsedRealtime();
        final long deadline=Math.min(Math.min(r.deadline,expires),entered>Long.MAX_VALUE-4000?Long.MAX_VALUE:entered+4000);
        final BrokerProtocol.CalendarDate date=r.calendarDate;
        final java.util.Map<String,Object> proof=new java.util.LinkedHashMap<String,Object>();
        proof.put("schema","hepta.calendar-date-input-attempt.v1");proof.put("request_id",r.requestId);
        proof.put("generation",config.generation);proof.put("display_id",displayId);
        proof.put("entered_elapsed_ms",entered);proof.put("original_request_deadline_elapsed_ms",r.deadline);
        proof.put("effect_deadline_elapsed_ms",deadline);proof.put("effect_route_integrated",true);
        proof.put("attempt_consumed",false);proof.put("down_attempted",false);proof.put("down_returned_true",false);
        proof.put("up_attempted",false);proof.put("up_returned_true",false);proof.put("cancel_attempted",false);
        proof.put("second_down_attempted",false);proof.put("date_independently_verified",false);
        proof.put("business_completion_verified",false);proof.put("phase","admission");
        calendarDateRequest=r.requestId;calendarDateEvidence=new JSONObject(proof);
        WindowInfosCapture capture=null;Throwable firstFailure=null;boolean pairAccepted=false;
        // References only: no extra read, serialization, or RPC on the input path.
        InputChannelIsolation.Census comparedCensus=null;
        InputChannelIsolation.Expected comparedExpected=null;
        long comparedElapsed=-1;String comparisonStage=null;
        MotionEvent down=null,up=null;
        try{
            if(config.publicOwnGroupScope==null||config.profileTarget==null||date==null
                    ||!ProfileTarget.CTRIP.equals(config.profileTarget.packageName)
                    ||!ProfileTarget.CTRIP.equals(r.packageName)
                    ||!date.ownerTaskId.equals(config.publicOwnGroupScope.taskId)
                    ||r.windowId<0||r.observedTaskId<=0)
                throw new BrokerProtocol.Refusal("CALENDAR_DATE_SCOPE_REQUIRED");
            proof.put("owner_task_id",date.ownerTaskId);proof.put("goal_sha256",date.goalSha256);proof.put("date",date.date);
            proof.put("observation_id",date.observationId);proof.put("screen_sha256",date.screenSha256);
            proof.put("permit_sha256",date.permitSha256);proof.put("attempt_record_sha256",date.attemptRecordSha256);
            proof.put("rectangle",java.util.Arrays.asList(date.left,date.top,date.right,date.bottom));
            proof.put("profile_target_sha256",r.profileTargetSha256);proof.put("display_scope_sha256",r.displayScopeSha256);
            guard(r,true);
            if(profileOwnedTask==null)throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_ACTIVE");
            WindowOwnership first=profileOwnedTask.window(r.windowId,r.observedTaskId,deadline);
            first.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
            DisplayGeometry geometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!displayName.equals(geometry.name)||geometry.width!=date.width||geometry.height!=date.height
                    ||geometry.rotation!=date.rotation)throw new BrokerProtocol.Refusal("CALENDAR_DISPLAY_GEOMETRY_CHANGED");
            AccessibilityWindowTokens.Read before=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
            proof.put("namespace_before",new JSONObject(before.evidence()));
            proof.put("owned_window_before",new JSONObject(first.evidence()));
            proof.put("display_before",new JSONObject(geometry.evidence()));

            // Resolve the real bootclasspath field. No guessed integer fallback.
            int noFocusChange=calendarPlatformInt(MotionEvent.class,"FLAG_NO_FOCUS_CHANGE");
            if(noFocusChange<=0||(noFocusChange&(noFocusChange-1))!=0)
                throw new BrokerProtocol.Refusal("CALENDAR_NO_FOCUS_CHANGE_UNAVAILABLE");
            int waitForResult=calendarPlatformInt(Class.forName("android.hardware.input.InputManager"),
                    "INJECT_INPUT_EVENT_MODE_WAIT_FOR_RESULT");
            if(waitForResult!=1)throw new BrokerProtocol.Refusal("CALENDAR_WAIT_FOR_RESULT_UNSUPPORTED");
            Method setMotionDisplay=MotionEvent.class.getMethod("setDisplayId",int.class);
            Method getMotionDisplay=MotionEvent.class.getMethod("getDisplayId");
            proof.put("no_focus_change_platform_value",noFocusChange);
            proof.put("injection_mode_platform_value",waitForResult);
            proof.put("requested_device_id",KeyCharacterMap.VIRTUAL_KEYBOARD);
            proof.put("dispatcher_device_id_isolation_claimed",false);
            synchronized(dispatchGate){
                guard(r,true);
                if(calendarWindowCapture!=null)throw new BrokerProtocol.Refusal("INPUT_LISTENER_SLOT_OCCUPIED");
                capture=new WindowInfosCapture(deadline);calendarWindowCapture=capture;
            }
            proof.put("phase","fresh_register_and_callback");calendarDateEvidence=new JSONObject(proof);
            capture.register();InputChannelIsolation.Census census=capture.awaitCallback();
            capture.requireCurrent(census);guard(r,true);
            WindowOwnership fresh=profileOwnedTask.window(r.windowId,r.observedTaskId,deadline);
            fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
            if(first.taskId!=fresh.taskId||first.parentTaskId!=fresh.parentTaskId||first.fullUid!=fresh.fullUid
                    ||!first.taskTokenId.equals(fresh.taskTokenId))throw new BrokerProtocol.Refusal("INPUT_OWNED_TASK_CHANGED");
            AccessibilityWindowTokens.Read after=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
            before.requireSame(after);
            DisplayGeometry finalGeometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!geometry.sameSize(finalGeometry)||geometry.rotation!=finalGeometry.rotation
                    ||!geometry.name.equals(finalGeometry.name))throw new BrokerProtocol.Refusal("INPUT_OWNED_DISPLAY_CHANGED");
            proof.put("namespace_after",new JSONObject(after.evidence()));
            proof.put("owned_window_after",new JSONObject(fresh.evidence()));
            proof.put("display_after",new JSONObject(finalGeometry.evidence()));
            synchronized(dispatchGate){
                // This gate excludes this broker's own cleanup/effect races.
                // It is not an atomic SurfaceFlinger/InputDispatcher epoch CAS.
                guard(r,true);
                if(calendarWindowCapture!=capture)throw new BrokerProtocol.Refusal("INPUT_LISTENER_OWNER_CHANGED");
                capture.requireCurrent(census);
                fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
                InputChannelIsolation.Expected expected=new InputChannelIsolation.Expected(displayId,
                        profileReadback.target.fullUid,profileReadback.target.profile.userId,after.namespaceUserId,
                        r.windowId,r.observedTaskId,r.packageName,finalGeometry.width,finalGeometry.height,
                        finalGeometry.rotation,after.token);
                comparedCensus=census;comparedExpected=expected;
                comparedElapsed=SystemClock.elapsedRealtime();comparisonStage="calendar_target_and_point";
                InputChannelIsolation.Match match=InputChannelIsolation.inspectCalendar(
                        census,expected,date,comparedElapsed,deadline);
                if(!(match.target.inputToken instanceof IBinder)||!((IBinder)match.target.inputToken).isBinderAlive())
                    throw new BrokerProtocol.Refusal("INPUT_CHANNEL_TOKEN_NOT_LIVE");
                comparisonStage="calendar_point";comparedElapsed=SystemClock.elapsedRealtime();
                double[] point=InputChannelIsolation.calendarPoint(match,date,comparedElapsed,deadline);
                int actualFullUid=profileReadback.target.fullUid;
                proof.put("target_full_uid",actualFullUid);proof.put("isolation",new JSONObject(match.evidence()));
                proof.put("logical_point",java.util.Arrays.asList(point[0],point[1]));
                long downTime=SystemClock.uptimeMillis();
                down=calendarMotion(downTime,downTime,MotionEvent.ACTION_DOWN,point,noFocusChange,
                        setMotionDisplay,getMotionDisplay);
                // All blocking owner/window checks preceded this final fence.
                capture.requireCurrent(census);
                fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
                if(closing.get()||publicAdmissionRetired.get()||SystemClock.elapsedRealtime()>=deadline)
                    throw new BrokerProtocol.Refusal("CALENDAR_DATE_RETIRED_BEFORE_DOWN");
                if(!calendarDateConsumed.compareAndSet(false,true))
                    throw new BrokerProtocol.Refusal("CALENDAR_DATE_ALREADY_CONSUMED");
                proof.put("attempt_consumed",true);proof.put("consumed_elapsed_ms",SystemClock.elapsedRealtime());
                proof.put("phase","down_attempted");proof.put("down_attempted",true);
                proof.put("down_time_uptime_ms",downTime);proof.put("down_attempted_elapsed_ms",SystemClock.elapsedRealtime());
                calendarDateEvidence=new JSONObject(proof);
                profileRequestDispatched=true;effectInFlight=true;
                try{
                    // Same actual targeted overload as profile BACK. No uid-less
                    // overload, default-display fallback, or host input path.
                    Object result=injectInput.invoke(inputManager,down,waitForResult,actualFullUid);
                    if(!Boolean.TRUE.equals(result)){
                        proof.put("phase","down_not_confirmed_owned_cleanup_only");calendarDateEvidence=new JSONObject(proof);
                        throw new BrokerProtocol.Refusal("CALENDAR_DOWN_NOT_CONFIRMED");
                    }
                    proof.put("down_returned_true",true);proof.put("down_returned_elapsed_ms",SystemClock.elapsedRealtime());
                    proof.put("phase","down_accepted");calendarDateEvidence=new JSONObject(proof);
                    // Only an explicitly true DOWN return permits this same
                    // pointer's single bounded UP. Any error/false/unknown
                    // before this point has NO UP, CANCEL, or second DOWN.
                    guard(r,true);capture.requireCurrent(census);
                    fresh.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,SystemClock.elapsedRealtime());
                    if(calendarWindowCapture!=capture||closing.get()||publicAdmissionRetired.get()
                            ||SystemClock.elapsedRealtime()>=deadline)
                        throw new BrokerProtocol.Refusal("CALENDAR_DATE_RETIRED_BEFORE_UP");
                    long upTime=SystemClock.uptimeMillis();
                    if(upTime<downTime)throw new BrokerProtocol.Refusal("CALENDAR_UPTIME_REGRESSED");
                    up=calendarMotion(downTime,upTime,MotionEvent.ACTION_UP,point,noFocusChange,
                            setMotionDisplay,getMotionDisplay);
                    capture.requireCurrent(census);
                    if(SystemClock.elapsedRealtime()>=deadline||closing.get()||publicAdmissionRetired.get())
                        throw new BrokerProtocol.Refusal("CALENDAR_DATE_RETIRED_BEFORE_UP");
                    proof.put("phase","up_attempted");proof.put("up_attempted",true);
                    proof.put("up_time_uptime_ms",upTime);proof.put("up_attempted_elapsed_ms",SystemClock.elapsedRealtime());
                    calendarDateEvidence=new JSONObject(proof);
                    Object upResult=injectInput.invoke(inputManager,up,waitForResult,actualFullUid);
                    if(!Boolean.TRUE.equals(upResult))throw new BrokerProtocol.Refusal("CALENDAR_UP_NOT_CONFIRMED");
                    proof.put("up_returned_true",true);proof.put("up_returned_elapsed_ms",SystemClock.elapsedRealtime());
                    pairAccepted=true;proof.put("phase","input_pair_accepted_date_unverified");
                    calendarDateEvidence=new JSONObject(proof);
                }finally{effectInFlight=false;}
            }
        }catch(Throwable error){
            firstFailure=error;proof.put("first_failure",code(error));
            if(Boolean.TRUE.equals(proof.get("down_attempted"))&&!Boolean.TRUE.equals(proof.get("down_returned_true")))
                proof.put("phase","down_outcome_unknown_owned_cleanup_only");
            if(error instanceof Exception)throw (Exception)error;if(error instanceof Error)throw (Error)error;
            throw new IllegalStateException(error);
        }finally{
            if(down!=null)down.recycle();if(up!=null)up.recycle();
            if(capture!=null){
                try{capture.unregisterAndDrain(deadline);}
                catch(InputChannelIsolation.Refusal closeFailure){
                    proof.put("listener_close_failure",closeFailure.code);
                    if(firstFailure==null){firstFailure=closeFailure;proof.put("first_failure",closeFailure.code);}
                }
                proof.put("listener_lifecycle",new JSONObject(capture.evidence()));
                synchronized(dispatchGate){if(calendarWindowCapture==capture&&capture.locallyDrained())calendarWindowCapture=null;}
            }
            proof.put("finished_elapsed_ms",SystemClock.elapsedRealtime());proof.put("input_pair_accepted",pairAccepted);
            // The original refusal has already happened and the listener has
            // retired. Copy only the exact failed-comparison census, never its
            // later replacement. Diagnostics cannot authorize/retry any input.
            if(firstFailure instanceof InputChannelIsolation.Refusal&&comparedCensus!=null&&comparedExpected!=null
                    &&!Boolean.TRUE.equals(proof.get("down_attempted"))){
                try{proof.put("refused_input_census",new JSONObject(InputChannelIsolation.refusalEvidence(
                        comparedCensus,comparedExpected,((InputChannelIsolation.Refusal)firstFailure).code,
                        comparisonStage,comparedElapsed,deadline)));}
                catch(Throwable unavailable){
                    // Best-effort short marker only; never mask the original failure.
                    try{
                        java.util.Map<String,Object> absent=new java.util.LinkedHashMap<String,Object>();
                        absent.put("schema","hepta.input-channel-refusal-census.v1");
                        absent.put("complete",false);absent.put("status","UNAVAILABLE");
                        absent.put("unavailable_reason","DIAGNOSTIC_JSON_PUBLICATION_FAILED");
                        absent.put("grants_dispatch",false);proof.put("refused_input_census",absent);
                    }catch(Throwable ignored){/* Original refusal remains decisive. */}
                }
            }
            calendarDateEvidence=new JSONObject(proof);
        }
        if(firstFailure!=null){if(firstFailure instanceof Exception)throw (Exception)firstFailure;throw new IllegalStateException(firstFailure);}
        if(!pairAccepted||capture==null||!capture.locallyDrained())
            throw new BrokerProtocol.Refusal("CALENDAR_DATE_INPUT_OR_DRAIN_UNKNOWN");
        if(SystemClock.elapsedRealtime()>=deadline)throw new BrokerProtocol.Refusal("CALENDAR_DATE_DEADLINE");
        return true; // Transport acknowledgement only; fresh FORM date proof remains mandatory.
    }

    private static int calendarPlatformInt(Class<?> type,String name)throws Exception{
        java.lang.reflect.Field f=type.getField(name);int modifiers=f.getModifiers();
        if(f.getType()!=Integer.TYPE||!java.lang.reflect.Modifier.isStatic(modifiers)
                ||!java.lang.reflect.Modifier.isFinal(modifiers))
            throw new BrokerProtocol.Refusal("CALENDAR_PLATFORM_CONSTANT_UNAVAILABLE");
        return f.getInt(null);
    }

    private MotionEvent calendarMotion(long downTime,long when,int action,double[] point,int flags,
            Method setDisplay,Method getDisplay)throws Exception{
        if(displayId<=1||point==null||point.length!=2||!Double.isFinite(point[0])||!Double.isFinite(point[1])
                ||(action!=MotionEvent.ACTION_DOWN&&action!=MotionEvent.ACTION_UP))
            throw new BrokerProtocol.Refusal("CALENDAR_MOTION_ARGUMENT_INVALID");
        MotionEvent.PointerProperties properties=new MotionEvent.PointerProperties();
        properties.id=0;properties.toolType=MotionEvent.TOOL_TYPE_FINGER;
        MotionEvent.PointerCoords coords=new MotionEvent.PointerCoords();
        coords.x=(float)point[0];coords.y=(float)point[1];coords.pressure=action==MotionEvent.ACTION_UP?0f:1f;coords.size=1f;
        MotionEvent event=MotionEvent.obtain(downTime,when,action,1,new MotionEvent.PointerProperties[]{properties},
                new MotionEvent.PointerCoords[]{coords},0,0,1f,1f,KeyCharacterMap.VIRTUAL_KEYBOARD,0,
                InputDevice.SOURCE_TOUCHSCREEN,flags);
        boolean valid=false;
        try{
            setDisplay.invoke(event,displayId);
            Object actualDisplay=getDisplay.invoke(event);
            if(!(actualDisplay instanceof Integer)||((Integer)actualDisplay).intValue()!=displayId
                    ||event.getPointerCount()!=1||event.getPointerId(0)!=0||event.getActionMasked()!=action
                    ||event.getSource()!=InputDevice.SOURCE_TOUCHSCREEN||event.getFlags()!=flags
                    ||event.getDeviceId()!=KeyCharacterMap.VIRTUAL_KEYBOARD)
                throw new BrokerProtocol.Refusal("CALENDAR_MOTION_BINDING_CHANGED");
            valid=true;return event;
        }finally{if(!valid)event.recycle();}
    }

    /** One fresh owned-window read in the current authenticated General request.
     * ProfileOwnedTask.window* already invokes the complete active broker guard
     * immediately before actual installation/tree reads and again afterwards.
     * Do not duplicate that first full read in this caller's same local phase.
     * No completed observation or guard is cached, passed across a phase, or
     * accepted from evidence. Every invocation executes both original guards. */
    private WindowOwnership readGeneralWindow(BrokerProtocol.Request r,boolean observation)throws Exception{
        long ownedWindowBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.OWNED_WINDOW);boolean ownedWindowReturned=false;
        try{
            final ProfileOwnedTask tasks=profileOwnedTask;
            requireGeneralWindowRequest(r,tasks,observation);
            final long deadline=Math.min(r.deadline,expires);
            WindowOwnership result=observation
                    ?tasks.windowForGeneralObservation(config,r.windowId,r.observedTaskId,deadline)
                    :tasks.window(r.windowId,r.observedTaskId,deadline);
            requireGeneralWindowRequest(r,tasks,observation);
            result.requireMatches(config.profileTarget,config.generation,displayId,r.windowId,r.observedTaskId,
                    SystemClock.elapsedRealtime());
            ownedWindowReturned=true;return result;
        }finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.OWNED_WINDOW,ownedWindowBegan,ownedWindowReturned);}
    }
    /** Local identity/time checks only. The owned-window implementation supplies
     * the unchanged fresh policy/PM/display guards before and after its reads. */
    private void requireGeneralWindowRequest(BrokerProtocol.Request r,ProfileOwnedTask tasks,boolean observation)throws Exception{
        if(r==null||r!=activeProfileRequest||config==null||!config.generalAppLease
                ||config.publicOwnGroupScope==null||config.profileTarget==null
                ||!config.generation.equals(r.generation)||!config.profileTarget.sha256.equals(r.profileTargetSha256)
                ||!config.publicOwnGroupScope.sha256.equals(r.displayScopeSha256)
                ||!config.profileTarget.packageName.equals(r.packageName)
                ||expires!=config.expiresElapsedMs||requestDeadline!=Math.min(r.deadline,expires)
                ||(observation?!"window".equals(r.operation):
                    !((r.generalBack!=null&&GeneralAppBackRequest.OP.equals(r.operation))
                        ||(r.generalEditCommit!=null&&GeneralAppEditCommitRequest.OP.equals(r.operation))
                        ||(r.generalVisual!=null&&!r.generalVisual.commit()
                            &&(GeneralAppVisualRequest.PREPARE.equals(r.operation)||GeneralAppVisualRequest.PANEL_PREPARE.equals(r.operation)
                                ||GeneralAppVisualRequest.ROUNDED_PREPARE.equals(r.operation))))))
            throw new BrokerProtocol.Refusal("GENERAL_WINDOW_REQUEST_BINDING_CHANGED");
        r.checkDeadline(SystemClock.elapsedRealtime(),expires);
        if(closing.get())throw new BrokerProtocol.Refusal("SESSION_CLOSING");
        if(publicAdmissionRetired.get())throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_RETIRED");
        if(!"ACTIVE".equals(state)||displayId<=1)throw new BrokerProtocol.Refusal("SESSION_NOT_ACTIVE");
        if(tasks==null||tasks!=profileOwnedTask)throw new BrokerProtocol.Refusal("PROFILE_TASK_NOT_ACTIVE");
    }

    /** General Back completes the slow identity reads before registering its
     * actual input callback. The short private handoff never renews a deadline,
     * substitutes cached arrays, or claims/replays a key pair. */
    /** Complete read phase; the response publishes the private ticket only
     * after its normal final history/framework checks have completed. */
    private static final class GeneralVisualRead {
        final BrokerProtocol.Request request;final WindowOwnership window;
        final AccessibilityWindowTokens.Read namespace;final DisplayGeometry geometry;
        GeneralVisualRead(BrokerProtocol.Request request,WindowOwnership window,
                AccessibilityWindowTokens.Read namespace,DisplayGeometry geometry){
            this.request=request;this.window=window;this.namespace=namespace;this.geometry=geometry;
        }
    }
    private void prepareGeneralVisual(BrokerProtocol.Request r)throws Exception {
        final GeneralAppVisualRequest visual=r.generalVisual;
        if(visual==null||visual.commit())throw new BrokerProtocol.Refusal("GENERAL_VISUAL_PREPARE_REQUIRED");
        visual.authenticate(config);generalVisualPreparations.reserve(visual,SystemClock.elapsedRealtime());
        final long deadline=Math.min(r.deadline,expires);
        generalVisualRequestId=r.requestId;generalVisualEvidence=new JSONObject(visual.evidence()).put("phase","complete_reads");
        WindowOwnership first=readGeneralWindow(r,false);
        visual.requireCurrent(config.profileTarget,config.generation,displayId,first,SystemClock.elapsedRealtime());
        AccessibilityWindowTokens.Read before=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
        DisplayGeometry geometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
        requireGeneralVisualGeometry(visual,geometry);
        WindowOwnership fresh=readGeneralWindow(r,false);
        visual.requireCurrent(config.profileTarget,config.generation,displayId,fresh,SystemClock.elapsedRealtime());
        if(first.parentTaskId!=fresh.parentTaskId||!first.taskTokenId.equals(fresh.taskTokenId))
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_TASK_CHANGED_DURING_READ");
        AccessibilityWindowTokens.Read after=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
        before.requireSame(after);
        DisplayGeometry actual=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
        requireGeneralVisualGeometry(visual,actual);
        if(!geometry.sameSize(actual)||geometry.rotation!=actual.rotation||!geometry.name.equals(actual.name))
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_DISPLAY_CHANGED_DURING_READ");
        generalVisualRead=new GeneralVisualRead(r,fresh,after,actual);
    }
    private void publishGeneralVisualPreparation(BrokerProtocol.Request r)throws Exception {
        GeneralVisualRead read=generalVisualRead;
        if(read==null||read.request!=r||r!=activeProfileRequest||r.generalVisual==null||r.generalVisual.commit())
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_PREPARATION_READ_CHANGED");
        synchronized(dispatchGate) {
            guard(r,true);
            if(!read.namespace.token.isBinderAlive())throw new BrokerProtocol.Refusal("GENERAL_VISUAL_NAMESPACE_DEAD");
            requireGeneralVisualGeometry(r.generalVisual,DisplayGeometry.read(displays.getDisplay(displayId),displayId));
            r.generalVisual.requireCurrent(config.profileTarget,config.generation,displayId,read.window,SystemClock.elapsedRealtime());
            GeneralAppVisualPreparation prepared=GeneralAppVisualPreparation.afterCompleteRead(r.generalVisual,
                    generalVisualPreparedState(),read.window,read.namespace.token,read.namespace.namespaceUserId,SystemClock.elapsedRealtime());
            generalVisualPreparations.publish(prepared);
            generalVisualEvidence=new JSONObject(prepared.evidence()).put("phase","prepared_no_input");
            generalVisualRead=null;
        }
    }
    private GeneralAppVisualPreparation.State generalVisualPreparedState() {
        ProfilePackages.Readback actual=profileReadback;
        // A monitor may return a new immutable Readback for the same exact
        // installation. Bind the stable configured installation after comparing
        // the actual read, rather than freezing an allocation identity.
        Object installation=actual!=null&&config.profileTarget!=null&&config.profileTarget.same(actual.target)
                ?config.profileTarget:null;
        return new GeneralAppVisualPreparation.State(profileOwnedTask,installation,virtual,publicCreateReturnedHandle,
                publicOwnGroupFramework,publicScreenLease,displayId,actual==null?-1:actual.target.fullUid,
                activeRequestPeerPid,expires,lastUnlockedCheck,config.generalAppLease&&config.publicOwnGroupScope!=null,
                frameworkReady&&publicOwnGroupDisplayReady&&serve&&"ACTIVE".equals(state),
                closing.get(),cleanupStarted.get(),publicAdmissionRetired.get());
    }
    private void requireGeneralVisualGeometry(GeneralAppVisualRequest request,DisplayGeometry actual)throws Exception {
        if(request==null||actual==null||displayId<=1||!displayName.equals(actual.name)
                ||actual.width!=request.width||actual.height!=request.height||actual.rotation!=request.rotation)
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_LIVE_DISPLAY_GEOMETRY_CHANGED");
    }
    private GeneralAppVisualPreparation requireGeneralVisualCommitEntry(BrokerProtocol.Request r)throws Exception {
        if(r==null||r!=activeProfileRequest||r.generalVisual==null||!r.generalVisual.commit())
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_COMMIT_DOMAIN_REQUIRED");
        r.checkDeadline(SystemClock.elapsedRealtime(),expires);
        synchronized(dispatchGate) {
            GeneralAppVisualPreparation prepared=generalVisualPreparations.require(r.generalVisual,
                    generalVisualPreparedState(),SystemClock.elapsedRealtime());
            requireGeneralVisualPrepared(r,prepared,null);return prepared;
        }
    }
    private void requireGeneralVisualPrepared(BrokerProtocol.Request r,GeneralAppVisualPreparation prepared,
            WindowInfosCapture listener)throws Exception {
        if(!Thread.holdsLock(dispatchGate)||r!=activeProfileRequest||r.generalVisual==null||!r.generalVisual.commit())
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_DISPATCH_BINDING_CHANGED");
        long now=SystemClock.elapsedRealtime();r.checkDeadline(now,expires);
        prepared.requireCurrent(generalVisualPreparedState(),now);prepared.requireFreshCapture(r.generalVisual,now);
        publicScreenLease.requirePreparedActive();
        if(publicOwnGroupFramework==null||!publicOwnGroupFramework.frozenIdentityMatches(displayId,displayName)
                ||!(prepared.namespaceToken instanceof IBinder)||!((IBinder)prepared.namespaceToken).isBinderAlive())
            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_LIVE_OWNER_CHANGED");
        r.generalVisual.requireCurrent(config.profileTarget,config.generation,displayId,prepared.window,SystemClock.elapsedRealtime());
        requireGeneralVisualGeometry(r.generalVisual,DisplayGeometry.read(displays.getDisplay(displayId),displayId));
        if(listener!=null&&calendarWindowCapture!=listener)throw new BrokerProtocol.Refusal("GENERAL_VISUAL_LISTENER_CHANGED");
        prepared.requireCurrent(generalVisualPreparedState(),SystemClock.elapsedRealtime());
    }
    private boolean clickGeneralVisual(BrokerProtocol.Request r)throws Exception {
        final GeneralAppVisualRequest visual=r.generalVisual;
        final GeneralAppVisualPreparation prepared;
        synchronized(dispatchGate) {
            requireGeneralVisualCommitEntry(r);
            prepared=generalVisualPreparations.claim(visual,generalVisualPreparedState(),SystemClock.elapsedRealtime());
        }
        final java.util.Map<String,Object> proof=new java.util.LinkedHashMap<String,Object>(visual.evidence());
        proof.put("phase","commit_consumed");proof.put("prepared_read",new JSONObject(prepared.evidence()));
        proof.put("attempt_consumed",true);proof.put("physical_input",false);proof.put("replay_allowed",false);
        proof.put("atomic_compare_and_dispatch",false);
        proof.put("source_pixels_full_image_equality",visual.pixelsSha256.equals(visual.freshPixelsSha256));
        if(visual.calendarPanel()){
            proof.put("calendar_panel_pixels_equal",visual.calendarPixelsSha256.equals(visual.freshCalendarPixelsSha256));
            proof.put("pixel_freshness_scope",visual.roundedCalendarPanel()?GeneralAppCalendarRoundedScope.REVISION:GeneralAppVisualRequest.PANEL_SCOPE);
        }
        generalVisualRequestId=r.requestId;generalVisualEvidence=new JSONObject(proof);
        WindowInfosCapture capture=null;MotionEvent down=null,up=null;Throwable failure=null;boolean accepted=false;
        final GeneralAppVisualRequest.Attempt attempt=new GeneralAppVisualRequest.Attempt(visual);
        try {
            final int noFocus=calendarPlatformInt(MotionEvent.class,"FLAG_NO_FOCUS_CHANGE");
            final int wait=calendarPlatformInt(Class.forName("android.hardware.input.InputManager"),"INJECT_INPUT_EVENT_MODE_WAIT_FOR_RESULT");
            if(noFocus<=0||(noFocus&(noFocus-1))!=0||wait!=1)
                throw new BrokerProtocol.Refusal("GENERAL_VISUAL_PLATFORM_INPUT_FLAGS_UNAVAILABLE");
            final Method setDisplay=MotionEvent.class.getMethod("setDisplayId",int.class);
            final Method getDisplay=MotionEvent.class.getMethod("getDisplayId");
            synchronized(dispatchGate) {
                requireGeneralVisualPrepared(r,prepared,null);
                if(calendarWindowCapture!=null)throw new BrokerProtocol.Refusal("INPUT_LISTENER_SLOT_OCCUPIED");
                capture=new WindowInfosCapture(prepared.deadline);calendarWindowCapture=capture;
            }
            final WindowInfosCapture listener=capture;
            capture.register();capture.awaitCallback();
            synchronized(dispatchGate) {
                requireGeneralVisualPrepared(r,prepared,listener);
                GeneralAppVisualChannels.Expected expected=new GeneralAppVisualChannels.Expected(config.profileTarget,
                        prepared.window,prepared.namespaceToken,prepared.namespaceUser,
                        visual.width,visual.height,visual.rotation,visual.x,visual.y,visual.calendarTop);
                final GeneralAppVisualChannels.Match first=listener.bindGeneralVisual(expected,prepared.deadline);
                if(!(first.target.inputToken instanceof IBinder)||!((IBinder)first.target.inputToken).isBinderAlive())
                    throw new BrokerProtocol.Refusal("GENERAL_VISUAL_TARGET_CHANNEL_DEAD");
                proof.put("channel_binding",new JSONObject(first.evidence()));proof.put("display_id",displayId);
                proof.put("target_uid",config.profileTarget.fullUid);proof.put("no_focus_change_platform_value",noFocus);
                proof.put("injection_mode_platform_value",wait);proof.put("dispatcher_device_id_isolation_claimed",false);
                long when=SystemClock.uptimeMillis();double[] point={first.x(),first.y()};
                down=calendarMotion(when,when,MotionEvent.ACTION_DOWN,point,noFocus,setDisplay,getDisplay);
                up=calendarMotion(when,when+1,MotionEvent.ACTION_UP,point,noFocus,setDisplay,getDisplay);
                final MotionEvent actualDown=down,actualUp=up;final int targetUid=config.profileTarget.fullUid;
                effectInFlight=true;
                try {
                    accepted=attempt.perform(()->{
                        requireGeneralVisualPrepared(r,prepared,listener);
                        GeneralAppVisualChannels.Match current=listener.requireGeneralVisualCurrent();
                        if(current.target.inputToken!=first.target.inputToken||current.target.windowToken!=first.target.windowToken
                                ||targetUid!=current.target.uid||!((IBinder)current.target.inputToken).isBinderAlive())
                            throw new BrokerProtocol.Refusal("GENERAL_VISUAL_INPUT_CHANNEL_CHANGED");
                        prepared.requireFreshCapture(visual,SystemClock.elapsedRealtime());
                    },new GeneralAppVisualRequest.Touch(){
                        public Object down()throws Exception {
                            profileRequestDispatched=true;proof.put("phase","down_entered");
                            proof.put("down_entered_elapsed_ms",SystemClock.elapsedRealtime());
                            generalVisualEvidence=new JSONObject(proof).put("touch_pair",new JSONObject(attempt.evidence()));
                            Object value=injectInput.invoke(inputManager,actualDown,wait,targetUid);
                            proof.put("down_returned_elapsed_ms",SystemClock.elapsedRealtime());return value;
                        }
                        public Object up()throws Exception {
                            profileRequestDispatched=true;proof.put("phase","up_entered");
                            proof.put("up_entered_elapsed_ms",SystemClock.elapsedRealtime());
                            generalVisualEvidence=new JSONObject(proof).put("touch_pair",new JSONObject(attempt.evidence()));
                            Object value=injectInput.invoke(inputManager,actualUp,wait,targetUid);
                            proof.put("up_returned_elapsed_ms",SystemClock.elapsedRealtime());return value;
                        }
                    });
                } finally {effectInFlight=false;}
            }
            guard(r,true);
            if(!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("GENERAL_VISUAL_RESULT_TASK_UNKNOWN");
            refreshProfileTaskEvidence();proof.put("phase","pair_returned_and_task_observed");
        } catch(Throwable error) {failure=error;proof.put("first_failure",code(error));proof.put("first_failure_phase",proof.get("phase"));}
        finally {
            if(down!=null)down.recycle();if(up!=null)up.recycle();
            if(capture!=null) {
                try{capture.unregisterAndDrain(Math.min(r.deadline,expires));}
                catch(Throwable error){proof.put("listener_close_failure",code(error));if(failure==null)failure=error;}
                proof.put("owned_window_continuity",new JSONObject(capture.generalVisualContinuityEvidence()));
                proof.put("continuity_evidence_after_listener_drain",capture.locallyDrained());
                proof.put("listener_lifecycle",new JSONObject(capture.evidence()));
                synchronized(dispatchGate){if(calendarWindowCapture==capture&&capture.locallyDrained())calendarWindowCapture=null;}
            }
            proof.put("prepared_read",new JSONObject(prepared.evidence()));proof.put("touch_pair",new JSONObject(attempt.evidence()));
            proof.put("finished_elapsed_ms",SystemClock.elapsedRealtime());proof.put("accepted",accepted);
            generalVisualEvidence=new JSONObject(proof);
        }
        if(failure!=null){if(failure instanceof Exception)throw(Exception)failure;if(failure instanceof Error)throw(Error)failure;throw new IllegalStateException(failure);}
        if(capture==null||!capture.locallyDrained()||!accepted)throw new BrokerProtocol.Refusal("GENERAL_VISUAL_RESULT_UNCONFIRMED");
        return true;
    }

    private boolean backGeneralApp(BrokerProtocol.Request r)throws Exception {
        final GeneralAppEditCommitRequest edit=r.generalEditCommit;
        final GeneralAppBackRequest back=edit==null?r.generalBack:edit.binding;
        if(back==null||!config.generalAppLease)throw new BrokerProtocol.Refusal("GENERAL_BACK_DOMAIN_REQUIRED");
        final long entered=SystemClock.elapsedRealtime(),deadline=Math.min(r.deadline,expires);
        final java.util.Map<String,Object> proof=new java.util.LinkedHashMap<String,Object>(edit==null?back.evidence():edit.evidence());
        proof.put("entered_elapsed_ms",entered);proof.put("original_deadline_elapsed_ms",deadline);
        proof.put("physical_input",false);proof.put("global_back_used",false);proof.put("attempt_consumed",false);
        proof.put("atomic_compare_and_dispatch",false);proof.put("phase","admission");
        proof.put("stages",new java.util.ArrayList<java.util.Map<String,Object>>());
        proof.put("down_entered_elapsed_ms",null);proof.put("down_returned_elapsed_ms",null);
        proof.put("up_entered_elapsed_ms",null);proof.put("up_returned_elapsed_ms",null);
        proof.put("down_return_boolean",null);proof.put("up_return_boolean",null);
        proof.put("diagnostics_grant_authority",false);
        if(edit==null)generalBackRequestId=r.requestId;else generalEditCommitRequestId=r.requestId;
        publishGeneralKeyEvidence(edit,new JSONObject(proof));
        WindowInfosCapture capture=null;GeneralAppBackRequest.Attempt attempt=null;Throwable failure=null;
        GeneralAppBackPreparation preparation=null;
        ProfileOwnedTask.GeneralBackDeparture departure=null;
        boolean accepted=false;
        try{
            generalKeyStage(edit,proof,"complete_preparation_started");
            if(edit==null)back.authenticate(config);else edit.authenticate(config);
            if(profileOwnedTask==null||displayId<=1)throw new BrokerProtocol.Refusal("GENERAL_BACK_OWNED_TASK_REQUIRED");
            generalKeyStage(edit,proof,"first_complete_window_read");
            WindowOwnership first=readGeneralWindow(r,false);
            requireGeneralKeyCurrent(r,config.profileTarget,config.generation,displayId,first,SystemClock.elapsedRealtime());
            AccessibilityWindowTokens.Read before=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);
            DisplayGeometry geometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!displayName.equals(geometry.name))throw new BrokerProtocol.Refusal("GENERAL_BACK_DISPLAY_CHANGED");
            proof.put("window_before",new JSONObject(first.evidence()));proof.put("namespace_before",new JSONObject(before.evidence()));
            generalKeyStage(edit,proof,"second_complete_window_read");
            final WindowOwnership fresh=readGeneralWindow(r,false);
            requireGeneralKeyCurrent(r,config.profileTarget,config.generation,displayId,fresh,SystemClock.elapsedRealtime());
            if(first.parentTaskId!=fresh.parentTaskId||!first.taskTokenId.equals(fresh.taskTokenId))
                throw new BrokerProtocol.Refusal("GENERAL_BACK_TASK_CHANGED_DURING_READ");
            final AccessibilityWindowTokens.Read after=AccessibilityWindowTokens.read(profilePackages,profileReadback.target,r.windowId,deadline);before.requireSame(after);
            DisplayGeometry finalGeometry=DisplayGeometry.read(displays.getDisplay(displayId),displayId);
            if(!geometry.sameSize(finalGeometry)||geometry.rotation!=finalGeometry.rotation||!geometry.name.equals(finalGeometry.name))
                throw new BrokerProtocol.Refusal("GENERAL_BACK_DISPLAY_CHANGED");
            proof.put("window_after",new JSONObject(fresh.evidence()));proof.put("namespace_after",new JSONObject(after.evidence()));
            final int waitForResult=calendarPlatformInt(Class.forName("android.hardware.input.InputManager"),"INJECT_INPUT_EVENT_MODE_WAIT_FOR_RESULT");
            if(waitForResult!=1)throw new BrokerProtocol.Refusal("GENERAL_BACK_INJECTION_MODE_UNSUPPORTED");
            final Method getKeyDisplay=KeyEvent.class.getMethod("getDisplayId");
            generalKeyStage(edit,proof,"final_complete_guard_before_listener");
            synchronized(dispatchGate){
                guard(r,true);if(calendarWindowCapture!=null)throw new BrokerProtocol.Refusal("INPUT_LISTENER_SLOT_OCCUPIED");
                final long completedFullGuard=SystemClock.elapsedRealtime();
                capture=new WindowInfosCapture(deadline);calendarWindowCapture=capture;
                preparation=GeneralAppBackPreparation.afterCompleteRead(r,generalBackPreparedState(),
                        completedFullGuard,fresh.expiresElapsedMs,SystemClock.elapsedRealtime());
            }
            final GeneralAppBackPreparation prepared=preparation;
            final WindowInfosCapture listener=capture;
            proof.put("prepared_read",new JSONObject(prepared.evidence()));
            generalKeyStage(edit,proof,"listener_register_after_complete_reads");
            capture.register();
            generalKeyStage(edit,proof,"new_framework_callback_wait");
            prepared.requireCurrent(generalBackPreparedState(),SystemClock.elapsedRealtime());
            final GeneralAppBackChannels.Match match=listener.awaitGeneralBack(
                    new GeneralAppBackChannels.Expected(profileReadback.target,fresh,after.token,after.namespaceUserId),prepared.inputDeadline());
            prepared.bindChannels(match,generalBackPreparedState(),SystemClock.elapsedRealtime());
            proof.put("prepared_read",new JSONObject(prepared.evidence()));
            final int targetUid=profileReadback.target.fullUid;
            synchronized(dispatchGate){
                generalKeyStage(edit,proof,"current_callback_channel_comparison");
                requireGeneralBackPrepared(r,prepared,listener,fresh,after);
                if(!(match.target.inputToken instanceof IBinder)||!((IBinder)match.target.inputToken).isBinderAlive())
                    throw new BrokerProtocol.Refusal("GENERAL_BACK_INPUT_TOKEN_NOT_LIVE");
                proof.put("channel_binding",new JSONObject(match.evidence()));proof.put("display_id",displayId);proof.put("target_uid",targetUid);
                final long when=SystemClock.uptimeMillis();
                final KeyEvent down=new KeyEvent(when,when,KeyEvent.ACTION_DOWN,(edit==null?KeyEvent.KEYCODE_BACK:GeneralAppEditCommitRequest.KEY_CODE),0,0,
                        KeyCharacterMap.VIRTUAL_KEYBOARD,0,KeyEvent.FLAG_FROM_SYSTEM,InputDevice.SOURCE_KEYBOARD);
                final KeyEvent up=new KeyEvent(when,when+1,KeyEvent.ACTION_UP,(edit==null?KeyEvent.KEYCODE_BACK:GeneralAppEditCommitRequest.KEY_CODE),0,0,
                        KeyCharacterMap.VIRTUAL_KEYBOARD,0,KeyEvent.FLAG_FROM_SYSTEM,InputDevice.SOURCE_KEYBOARD);
                keyDisplayId.invoke(down,displayId);keyDisplayId.invoke(up,displayId);
                if(!Integer.valueOf(displayId).equals(getKeyDisplay.invoke(down))||!Integer.valueOf(displayId).equals(getKeyDisplay.invoke(up)))
                    throw new BrokerProtocol.Refusal("GENERAL_BACK_EVENT_DISPLAY_MISMATCH");
                generalKeyStage(edit,proof,"claim_original_key_pair");
                if(edit!=null&&(generalEditCommittedFields.size()>=2||!generalEditCommittedFields.add(edit.fieldResource)))
                    throw new BrokerProtocol.Refusal("GENERAL_EDIT_COMMIT_FIELD_ALREADY_CONSUMED");
                attempt=generalBackAttempts.claim(back);proof.put("attempt_consumed",true);
                final GeneralAppBackRequest.Attempt effect=attempt;
                if(edit==null)departure=profileOwnedTask.prepareGeneralBackDeparture(config,effect,fresh);
                effectInFlight=true;
                final int[] currentChecks={0};
                try{
                    accepted=effect.perform(()->{
                        generalKeyStage(edit,proof,currentChecks[0]++==0?"fast_current_before_down":"fast_current_before_up");
                        requireGeneralBackPrepared(r,prepared,listener,fresh,after);
                        if(calendarWindowCapture!=listener||closing.get()||publicAdmissionRetired.get()||targetUid!=profileReadback.target.fullUid
                                ||SystemClock.elapsedRealtime()>=deadline||!((IBinder)match.target.inputToken).isBinderAlive())
                            throw new BrokerProtocol.Refusal("GENERAL_BACK_RETIRED_OR_CHANGED_BEFORE_EVENT");
                    },new GeneralAppBackRequest.Keys(){
                        public Object down()throws Exception{profileRequestDispatched=true;
                            proof.put("down_entered_elapsed_ms",SystemClock.elapsedRealtime());generalKeyStage(edit,proof,"down_entered");
                            publishGeneralKeyEvidence(edit,new JSONObject(proof).put("key_pair",new JSONObject(edit==null?effect.evidence():edit.pairEvidence(effect))));
                            Object result=injectInput.invoke(inputManager,down,waitForResult,targetUid);
                            proof.put("down_returned_elapsed_ms",SystemClock.elapsedRealtime());
                            proof.put("down_return_boolean",result instanceof Boolean?result:null);
                            generalKeyStage(edit,proof,"down_returned");return result;}
                        public Object up()throws Exception{profileRequestDispatched=true;
                            proof.put("up_entered_elapsed_ms",SystemClock.elapsedRealtime());generalKeyStage(edit,proof,"up_entered");
                            publishGeneralKeyEvidence(edit,new JSONObject(proof).put("key_pair",new JSONObject(edit==null?effect.evidence():edit.pairEvidence(effect))));
                            Object result=injectInput.invoke(inputManager,up,waitForResult,targetUid);
                            proof.put("up_returned_elapsed_ms",SystemClock.elapsedRealtime());
                            proof.put("up_return_boolean",result instanceof Boolean?result:null);
                            generalKeyStage(edit,proof,"up_returned");return result;}
                    });
                }finally{effectInFlight=false;proof.put("key_pair",new JSONObject(edit==null?effect.evidence():edit.pairEvidence(effect)));
                    proof.put("prepared_read",new JSONObject(prepared.evidence()));}
                if(accepted&&edit==null)profileOwnedTask.generalBackReturned(departure);
            }
            generalKeyStage(edit,proof,"post_effect_complete_guard_and_task_read");
            guard(r,true);if(!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("GENERAL_BACK_RESULT_TASK_UNKNOWN");
            if(edit==null)profileOwnedTask.generalBackObservedActive(departure);
            refreshProfileTaskEvidence();proof.put("phase","key_pair_returned_and_task_observed");
        }catch(Throwable error){failure=error;proof.put("first_failure",code(error));
            proof.put("first_failure_phase",proof.get("phase"));proof.put("first_failure_elapsed_ms",SystemClock.elapsedRealtime());}
        finally{
            if(capture!=null){
                proof.put("owned_window_continuity",new JSONObject(capture.generalBackContinuityEvidence()));
                try{capture.unregisterAndDrain(deadline);}catch(Throwable closeError){proof.put("listener_close_failure",code(closeError));if(failure==null)failure=closeError;}
                proof.put("listener_lifecycle",new JSONObject(capture.evidence()));
                proof.put("input_freshness",new JSONObject(capture.freshnessEvidence()));
                synchronized(dispatchGate){if(calendarWindowCapture==capture&&capture.locallyDrained())calendarWindowCapture=null;}
            }
            if(attempt!=null)proof.put("key_pair",new JSONObject(edit==null?attempt.evidence():edit.pairEvidence(attempt)));
            if(preparation!=null)proof.put("prepared_read",new JSONObject(preparation.evidence()));
            proof.put("finished_elapsed_ms",SystemClock.elapsedRealtime());proof.put("accepted",accepted);
            proof.put("replay_allowed",false);publishGeneralKeyEvidence(edit,new JSONObject(proof));
        }
        if(failure!=null){if(failure instanceof Exception)throw(Exception)failure;if(failure instanceof Error)throw(Error)failure;throw new IllegalStateException(failure);}
        if(capture==null||!capture.locallyDrained()||!accepted)throw new BrokerProtocol.Refusal("GENERAL_BACK_RESULT_UNCONFIRMED");
        return true;
    }

    private GeneralAppBackPreparation.State generalBackPreparedState(){
        ProfilePackages.Readback readback=profileReadback;
        return new GeneralAppBackPreparation.State(activeProfileRequest,profileOwnedTask,readback,virtual,
                publicCreateReturnedHandle,publicOwnGroupFramework,calendarWindowCapture,connection,publicScreenLease,displayId,
                readback==null?-1:readback.target.fullUid,activeRequestPeerPid,expires,requestDeadline,lastUnlockedCheck,
                config.generalAppLease&&config.publicOwnGroupScope!=null,
                frameworkReady&&publicOwnGroupDisplayReady&&serve&&"ACTIVE".equals(state),
                closing.get(),cleanupStarted.get(),publicAdmissionRetired.get());
    }

    /** Complete PM/ATM/policy reads have already returned in this original
     * request. Only their fixed short private handoff and live callback are used
     * here, so no slow full dump runs between a matched callback and DOWN/UP. */
    private void requireGeneralBackPrepared(BrokerProtocol.Request r,GeneralAppBackPreparation prepared,
            WindowInfosCapture listener,WindowOwnership fresh,
            AccessibilityWindowTokens.Read namespace)throws Exception{
        if(!Thread.holdsLock(dispatchGate))throw new BrokerProtocol.Refusal("GENERAL_BACK_DISPATCH_LOCK_REQUIRED");
        long now=SystemClock.elapsedRealtime();r.checkDeadline(now,expires);
        prepared.requireCurrent(generalBackPreparedState(),now);
        publicScreenLease.requirePreparedActive();
        if(calendarWindowCapture!=listener||publicOwnGroupFramework==null
                ||!publicOwnGroupFramework.frozenIdentityMatches(displayId,displayName)
                ||!namespace.token.isBinderAlive())throw new BrokerProtocol.Refusal("GENERAL_BACK_PREPARED_LIVE_IDENTITY_CHANGED");
        requireGeneralKeyCurrent(r,profileReadback.target,config.generation,displayId,fresh,SystemClock.elapsedRealtime());
        GeneralAppBackChannels.Match channels=listener.requireGeneralBackCurrent();
        prepared.requireChannels(channels,generalBackPreparedState(),SystemClock.elapsedRealtime());
    }

    private void requireGeneralKeyCurrent(BrokerProtocol.Request request,ProfileInstallation target,
            String generation,int display,WindowOwnership actual,long now)throws BrokerProtocol.Refusal{
        if(request.generalEditCommit!=null)request.generalEditCommit.requireCurrent(target,generation,display,actual,now);
        else if(request.generalBack!=null)request.generalBack.requireCurrent(target,generation,display,actual,now);
        else throw new BrokerProtocol.Refusal("GENERAL_KEY_TYPED_DOMAIN_REQUIRED");
    }
    private void publishGeneralKeyEvidence(GeneralAppEditCommitRequest edit,JSONObject proof){
        if(edit==null)generalBackEvidence=proof;else generalEditCommitEvidence=proof;
    }
    @SuppressWarnings("unchecked")
    private void generalKeyStage(GeneralAppEditCommitRequest edit,java.util.Map<String,Object> proof,String phase){
        if(edit==null){generalBackStage(proof,phase);return;}
        try{
            proof.put("phase",phase);
            java.util.List<java.util.Map<String,Object>> stages=(java.util.List<java.util.Map<String,Object>>)proof.get("stages");
            if(stages!=null&&stages.size()<32){
                java.util.Map<String,Object> stage=new java.util.LinkedHashMap<String,Object>();
                stage.put("phase",phase);stage.put("elapsed_ms",SystemClock.elapsedRealtime());stages.add(stage);
            }
            generalEditCommitEvidence=new JSONObject(proof);
        }catch(Throwable ignored){/* Diagnostics grant no authority. */}
    }

    @SuppressWarnings("unchecked")
    private void generalBackStage(java.util.Map<String,Object> proof,String phase){
        try{
            proof.put("phase",phase);
            java.util.List<java.util.Map<String,Object>> stages=(java.util.List<java.util.Map<String,Object>>)proof.get("stages");
            if(stages!=null&&stages.size()<32){
                java.util.Map<String,Object> stage=new java.util.LinkedHashMap<String,Object>();
                stage.put("phase",phase);stage.put("elapsed_ms",SystemClock.elapsedRealtime());stages.add(stage);
            }
            generalBackEvidence=new JSONObject(proof);
        }catch(Throwable ignored){/* Diagnostics cannot grant authority or replace the original result. */}
    }

    private boolean backProfile(BrokerProtocol.Request r)throws Exception {
        guard(r,true);
        if(profileOwnedTask==null||!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("PROFILE_BACK_TARGET_UNAVAILABLE");
        long now=SystemClock.uptimeMillis();
        KeyEvent down=new KeyEvent(now,now,KeyEvent.ACTION_DOWN,KeyEvent.KEYCODE_BACK,0,0,
                KeyCharacterMap.VIRTUAL_KEYBOARD,0,KeyEvent.FLAG_FROM_SYSTEM,InputDevice.SOURCE_KEYBOARD);
        KeyEvent up=new KeyEvent(now,now+1,KeyEvent.ACTION_UP,KeyEvent.KEYCODE_BACK,0,0,
                KeyCharacterMap.VIRTUAL_KEYBOARD,0,KeyEvent.FLAG_FROM_SYSTEM,InputDevice.SOURCE_KEYBOARD);
        keyDisplayId.invoke(down,displayId);keyDisplayId.invoke(up,displayId);
        boolean downOk,upOk;
        boolean downAttempted=false,downReturned=false,upAttempted=false,upReturned=false;
        Object downReturn=null,upReturn=null;
        int diagnosticUid=-1,diagnosticDisplay=-1;
        String injectionPhase="before_down";Throwable injectionFailure=null;
        try{
            synchronized(dispatchGate){
                guard(r,true);
                if(!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("PROFILE_BACK_TARGET_CHANGED");
                int actualUid=profileReadback.target.fullUid;
                diagnosticUid=actualUid;diagnosticDisplay=displayId;
                profileRequestDispatched=true;effectInFlight=true;
                try{
                    injectionPhase="down";downAttempted=true;
                    downReturn=injectInput.invoke(inputManager,down,1,actualUid);downReturned=true;
                    downOk=Boolean.TRUE.equals(downReturn);
                    injectionPhase="up";upAttempted=true;
                    upReturn=injectInput.invoke(inputManager,up,1,actualUid);upReturned=true;
                    upOk=Boolean.TRUE.equals(upReturn);injectionPhase="returned";
                }finally{effectInFlight=false;}
            }
        }catch(Exception|Error failure){injectionFailure=failure;throw failure;}
        finally{
            // After releasing dispatchGate. Diagnostic I/O never holds input authority.
            if(diagnosticUid>=0)profileBackInjectionDiagnostic(r,diagnosticDisplay,diagnosticUid,now,
                    downAttempted,downReturned,downReturn,upAttempted,upReturned,upReturn,injectionPhase,injectionFailure);
        }
        if(!downOk||!upOk)throw new BrokerProtocol.Refusal("PROFILE_BACK_INJECTION_NOT_CONFIRMED");
        guard(r,true);
        if(!profileOwnedTask.observe())throw new BrokerProtocol.Refusal("PROFILE_BACK_RESULT_NOT_OBSERVED");
        refreshProfileTaskEvidence();
        return true;
    }

    /** Owned merged-stream diagnostics only; neither an action receipt nor cleanup authority. */
    private void profileBackInjectionDiagnostic(BrokerProtocol.Request r,int id,int uid,long when,
            boolean downAttempted,boolean downReturned,Object downReturn,
            boolean upAttempted,boolean upReturned,Object upReturn,String phase,Throwable failure){
        try{
            Throwable cause=failure instanceof InvocationTargetException?((InvocationTargetException)failure).getTargetException():null;
            JSONObject record=new JSONObject().put("schema","hepta.profile-back-injection-diagnostic.v1")
                    .put("generation",config.generation).put("request_id",r.requestId).put("request_sha256",ProfileIdentity.sha(r.bytes))
                    .put("display_id",id).put("target_uid",uid).put("inject_mode",1)
                    .put("down_time_uptime_ms",when).put("down_event_uptime_ms",when).put("up_event_uptime_ms",when+1)
                    .put("down_attempted",downAttempted).put("down_returned",downReturned)
                    .put("down_boolean",downReturn instanceof Boolean?downReturn:JSONObject.NULL)
                    .put("down_return_class",!downReturned?JSONObject.NULL:downReturn==null?"null":downReturn.getClass().getName())
                    .put("up_attempted",upAttempted).put("up_returned",upReturned)
                    .put("up_boolean",upReturn instanceof Boolean?upReturn:JSONObject.NULL)
                    .put("up_return_class",!upReturned?JSONObject.NULL:upReturn==null?"null":upReturn.getClass().getName())
                    .put("phase",phase).put("exception_class",failure==null?JSONObject.NULL:failure.getClass().getName())
                    .put("exception_cause_class",cause==null?JSONObject.NULL:cause.getClass().getName())
                    .put("model_input",false).put("action_authority",false);
            System.err.println(record.toString());
        }catch(Throwable ignored){/* A diagnostic failure cannot change the original input result or exception. */}
    }

    private void requireUnlocked() throws BrokerProtocol.Refusal {requireUnlocked(false);}

    private PublicProfileReadGate.Permit enterPublicProfileReadGate()throws Exception{
        return publicProfileReadGate.enter(SystemClock::elapsedRealtime,()->lastUnlockedCheck,expires,
                ()->requestDeadline,()->closing.get()||publicAdmissionRetired.get());
    }
    private PublicProfileReadGate.Permit enterPublicProfileReadGate(boolean continuousMonitor)throws Exception{
        if(continuousMonitor)return publicProfileReadGate.enterContinuousGeneralMonitor(
                SystemClock::elapsedRealtime,()->lastUnlockedCheck,expires,
                ()->requestDeadline,()->closing.get()||publicAdmissionRetired.get());
        return enterPublicProfileReadGate();
    }
    private void requireUnlocked(boolean continuousMonitor) throws BrokerProtocol.Refusal {
        if(config.publicOwnGroupScope!=null&&config.profileTarget!=null&&frameworkReady){
            try(PublicProfileReadGate.Permit ignored=enterPublicProfileReadGate(continuousMonitor&&config.generalAppLease)){
                // A request may have completed its full policy read while this
                // monitor waited for the gate. Only the monitor is coalesced;
                // request/action guards never consume a timestamp as authority.
                if(continuousMonitor&&config.generalAppLease
                        &&!PublicProfileMonitorCadence.due(SystemClock.elapsedRealtime(),lastUnlockedCheck))return;
                requireUnlockedRead(continuousMonitor);return;
            }catch(BrokerProtocol.Refusal refusal){throw refusal;}
            catch(Exception unavailable){
                // The observation permit is closed before any caller enters shutdown
                // or dispatchGate. Never reverse dispatchGate -> observation-gate order.
                try{publicPolicyFailures.record(PublicPolicyFailureAudit.Phase.FRAMEWORK_SELECTION,unavailable,SystemClock.elapsedRealtime());}
                catch(Throwable diagnosticUnavailable){}
                throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_POLICY_UNAVAILABLE");
            }
        }
        requireUnlockedRead(continuousMonitor);
    }
    /** Current, read-only task census. Only a direct parser-produced mismatch
     * may discard one whole sample. The original interval, target and every
     * task-location/history/ownership check still gate the replacement. */
    interface TaskLocationRead { void read(boolean replacement,long deadline)throws Exception; }
    static void readTaskLocationCensus(boolean allowReplacement,ProfileInstallation target,long deadline,
            java.util.function.LongSupplier clock,TaskLocationRead reader,PublicPolicyFailureAudit audit)throws Exception{
        if(!allowReplacement){reader.read(false,deadline);return;}
        final long began=clock.getAsLong();
        try{reader.read(false,deadline);}
        catch(ProfileTaskFragments.CurrentReadChanged changed){
            ProfileTaskFragments.Read rejected=changed.read;long now=clock.getAsLong();
            boolean current=target!=null&&rejected!=null&&target.sha256.equals(rejected.targetSha256)
                    &&target.profile.userId==rejected.user&&target.fullUid==rejected.uid
                    &&began>=0&&rejected.started>=began&&rejected.finished>=rejected.started
                    &&rejected.deadline>rejected.started&&rejected.deadline<=deadline
                    &&now>=rejected.finished&&now>=began&&now-began<1500&&now<rejected.deadline;
            audit.recordTaskCurrentRead(changed,current);
            if(!current)throw changed;
            // The first lexical PublicTaskRead has already closed. Never borrow
            // its Binder rows, Recents, activities, target projection or proof.
            // A second mismatch (or any other refusal) escapes without replay.
            reader.read(true,rejected.deadline);
            long ended=clock.getAsLong();
            if(ended<now||ended-began>=1500||ended>=rejected.deadline)
                throw new ProfileTaskPolicy.Refusal("PROFILE_FOREGROUND_READ_DEADLINE");
        }
    }

    private void requireUnlockedRead(boolean continuousMonitor) throws BrokerProtocol.Refusal {
        if(config.publicOwnGroupScope!=null){
            if(publicAdmissionRetired.get())throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_RETIRED");
            PublicPolicyFailureAudit.Phase phase=PublicPolicyFailureAudit.Phase.FRAMEWORK_SELECTION;
            ProfileTaskPolicy.MonitorRead monitorRead=null;
            try{
                if(config.profileTarget!=null&&frameworkReady){
                    long previousCheck=lastUnlockedCheck;
                    monitorRead=continuousMonitor&&config.generalAppLease?ProfileTaskPolicy.MonitorRead.continuousGeneral(
                            SystemClock.elapsedRealtime(),previousCheck,expires,requestDeadline,frameworkReady):
                            new ProfileTaskPolicy.MonitorRead(
                            SystemClock.elapsedRealtime(),previousCheck,expires,requestDeadline,frameworkReady);
                }
                PublicOwnGroupFramework framework=publicOwnGroupFramework;
                if(framework==null)throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_FRAMEWORK_UNAVAILABLE");
                if(publicOwnGroupDisplayReady){
                    phase=PublicPolicyFailureAudit.Phase.FRAMEWORK_READ;
                    framework.read(config.generation,displayId,displayName);
                    if("ACTIVE".equals(state)){
                        phase=PublicPolicyFailureAudit.Phase.SCREEN_LEASE;
                        publicScreenLease.requireActive();
                    }
                }
                else{
                    phase=PublicPolicyFailureAudit.Phase.FRAMEWORK_PREFLIGHT;
                    framework.preflight();
                }
                // New personal mode keeps the original package-location rule on
                // fresh policy reads too; user activity in other apps stays free.
                if(config.profileTarget==null&&displayId>1){
                    phase=PublicPolicyFailureAudit.Phase.PERSONAL_TASK_LOCATION;
                    verifyLaunchedLocations(snapshot());
                }
                PublicOwnGroupTaskFence taskFence=publicTaskFence;
                if(taskFence!=null&&displayId>1){
                    phase=PublicPolicyFailureAudit.Phase.TASK_LOCATION_CENSUS;
                    if(config.profileTarget!=null){
                        java.util.function.LongSupplier currentDeadline=monitorRead==null?this::profileDeadline:monitorRead::deadline;
                        final ProfileTaskPolicy.MonitorRead originalMonitor=monitorRead;
                        readTaskLocationCensus(config.generalAppLease&&!continuousMonitor,config.profileTarget,
                                currentDeadline.getAsLong(),SystemClock::elapsedRealtime,(replacement,fixedDeadline)->{
                            if(replacement){
                                if(publicAdmissionRetired.get())throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_RETIRED");
                                if(originalMonitor!=null)originalMonitor.requireFresh(SystemClock.elapsedRealtime(),expires,requestDeadline,closing.get());
                            }
                            try(ProfileTaskPolicy.MonitorRead.Scope monitorScope=continuousMonitor&&config.generalAppLease&&originalMonitor!=null
                                    ?originalMonitor.claimScope(config.profileTarget,config.generation,config.ownerUid,
                                            SystemClock::elapsedRealtime,()->requestDeadline,()->closing.get()||publicAdmissionRetired.get()):null;
                                    BackgroundTaskOrganizer.PublicTaskRead read=BackgroundTaskOrganizer.publicTaskRead(activityTasks,
                                            ()->Math.min(fixedDeadline,currentDeadline.getAsLong()),monitorScope)){
                                PublicOwnGroupTaskFence.Census locations=read.locations();
                                if(replacement||taskFence.needsTargetIdentity(locations)){
                                    ProfileTaskFragments.LocationRead location=config.generalAppLease?
                                            ProfileTaskPlatform.generalTaskLocations(read,config.profileTarget,profileReadback.activity,taskFence,displayId):null;
                                    ProfileTaskPolicy.Snapshot target=location!=null?location.live:
                                            ProfileTaskPlatform.targetSnapshot(read,config.profileTarget,profileReadback.activity);
                                    long observed=SystemClock.elapsedRealtime();
                                    if(originalMonitor!=null)originalMonitor.requireFresh(observed,expires,requestDeadline,closing.get());
                                    if(location!=null)taskFence.observe(location,displayId,observed);
                                    else taskFence.observe(target,displayId,observed);
                                    noteGeneralStartupCensus(locations.locations.size(),target.roots.size(),target.leaves.size(),true,observed);
                                }else{
                                    long observed=SystemClock.elapsedRealtime();
                                    if(originalMonitor!=null)originalMonitor.requireFresh(observed,expires,requestDeadline,closing.get());
                                    taskFence.observe(locations,displayId,observed);
                                    noteGeneralStartupCensus(locations.locations.size(),-1,-1,false,observed);
                                }
                            }
                        },publicPolicyFailures);
                    }else{
                        PublicOwnGroupTaskFence.Census locations=BackgroundTaskOrganizer.publicTaskLocations(activityTasks);
                        long observed=SystemClock.elapsedRealtime();
                        if(monitorRead!=null)monitorRead.requireFresh(observed,expires,requestDeadline,closing.get());
                        taskFence.observe(locations,displayId,observed);
                    }
                }
                if(publicNotesCustody!=null&&publicNotesReader!=null){
                    phase=PublicPolicyFailureAudit.Phase.NOTES_FRAME_AND_CUSTODY;
                    publicNotesReader.observe(publicNotesCustody);
                }
                long checked=SystemClock.elapsedRealtime();
                if(monitorRead!=null)monitorRead.requireFresh(checked,expires,requestDeadline,closing.get());
                lastUnlockedCheck=checked;return;
            }catch(BrokerProtocol.Refusal refusal){throw refusal;}
            catch(Exception unavailable){
                // Best-effort diagnostics cannot mask the original fail-closed refusal.
                try{
                    if(continuousMonitor)publicPolicyFailures.record(phase,unavailable,SystemClock.elapsedRealtime(),monitorRead);
                    else publicPolicyFailures.record(phase,unavailable,SystemClock.elapsedRealtime());
                }
                catch(Throwable diagnosticUnavailable){/* Original policy outcome is unchanged. */}
                if(publicNotesCustody!=null)publicNotesReadFailures.runtime(unavailable,SystemClock.elapsedRealtime());
                throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_POLICY_UNAVAILABLE");
            }
        }
        KeyguardManager manager = keyguard;
        if (manager == null) throw new BrokerProtocol.Refusal("KEYGUARD_UNAVAILABLE");
        if (manager.isKeyguardLocked() || manager.isDeviceLocked()) throw new BrokerProtocol.Refusal("DEVICE_LOCKED");
        lastUnlockedCheck = SystemClock.elapsedRealtime();
    }

    private void verifyDisplay() throws Exception {
        long readStarted=SystemClock.elapsedRealtime();
        if (displayId <= 0) throw new BrokerProtocol.Refusal("DISPLAY_ID_INVALID");
        Display actual = displays.getDisplay(displayId);
        if (actual == null || !actual.isValid() || !displayName.equals(actual.getName()))
            throw new BrokerProtocol.Refusal("DISPLAY_IDENTITY_LOST");
        DisplayGeometry expected = displayGeometry;
        if (expected == null) throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_NOT_SNAPSHOTTED");
        DisplayGeometry observed = DisplayGeometry.read(actual, displayId);
        boolean matches = expected.sameSize(observed);
        displayGeometryReadback = new JSONObject(observed.evidence()).put("schema", "hepta.background-display-geometry.v1")
            .put("source", "broker_framework_readback").put("generation", config.generation)
            .put("matches_snapshot", matches);
        if (!matches) throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_CHANGED");
        int flags = actual.getFlags(); displayFlags = flags;
        if(config.publicOwnGroupScope!=null){
            publicOwnGroupLastReadback=publicOwnGroupFramework.read(config.generation,displayId,displayName);
            if("ACTIVE".equals(state))publicScreenLease.requireActive();
            publicOwnGroupDisplayReady=true;displayPolicyReadback=null;return;
        }
        if ((flags & requiredDisplayFlags) != requiredDisplayFlags || (flags & forbiddenDisplayFlags) != 0)
            throw new BrokerProtocol.Refusal("DISPLAY_FLAGS_NOT_ACCEPTED");
        Object policy = getImePolicy.invoke(windowManager, displayId);
        if (!(policy instanceof Integer) || ((Integer) policy).intValue() != imeHide)
            throw new BrokerProtocol.Refusal("IME_POLICY_NOT_ACCEPTED");
        BrokerProtocol.DisplayPolicy checked=BrokerProtocol.DisplayPolicy.checked(flags,displayFlagConstants,((Integer)policy).intValue(),imeHide);
        if(checked.requiredMask!=requiredDisplayFlags||checked.forbiddenMask!=forbiddenDisplayFlags)
            throw new BrokerProtocol.Refusal("DISPLAY_FLAG_CONSTANTS_INVALID");
        displayPolicyReadback=new JSONObject(checked.numericEvidence()).put("schema",BrokerProtocol.DisplayPolicy.SCHEMA)
            .put("source","broker_framework_readback").put("generation",config.generation)
            .put("display_id",displayId).put("display_name",displayName)
            .put("observed_started_elapsed_ms",readStarted).put("observed_ended_elapsed_ms",SystemClock.elapsedRealtime());
        requireWebDestroyMode();
    }

    /** Runs inside the existing create/cleanup dispatchGate; no release can replace
     * this exact live handle while its one scoped activation call is in progress. */
    private void activatePublicDisplay(final VirtualDisplay created,final long initializationDeadline,
            final BrokerProtocol.Request request)throws Exception{
        if(config.publicOwnGroupScope==null)return;
        if(!publicActivationEntered.compareAndSet(false,true)||!Thread.holdsLock(dispatchGate)
                ||created==null||created!=publicCreateReturnedHandle||created!=virtual||!publicOwnGroupDisplayReady
                ||publicOwnGroupLastReadback==null||!publicOwnGroupFramework.frozenIdentityMatches(displayId,displayName))
            throw new IOException("PUBLIC_ACTIVATION_CREATE_HANDLE_UNBOUND");
        final PublicOwnGroupPolicy.Scope scope=config.publicOwnGroupScope;
        final PublicOwnGroupPolicy.DisplayState original=publicOwnGroupLastReadback.display;
        final PublicOwnGroupActivation.Binding binding=new PublicOwnGroupActivation.Binding(scope.taskId,config.generation,scope.sha256,
                scope.ownerSha256,scope.appUid,scope.bootCount,new PublicOwnGroupActivation.Record(original.displayId,original.groupId,
                5,original.ownerUid,original.flags,original.removeMode,0,original.uniqueId,original.name,original.ownerPackage),expires,initializationDeadline);
        guard(request,false);
        PublicOwnGroupActivation.Census initial=publicOwnGroupFramework.activationCensus(request.requestId,displayId,displayName);
        if(PublicOwnGroupActivation.observedOnWithoutActivation(binding,initial,SystemClock.elapsedRealtime())){
            publicActivationAlreadyOn=true;return;
        }
        final PublicOwnGroupActivationJournal journal=new PublicOwnGroupActivationJournal(binding,()->publicActivationWakeCalls,
                ()->publicActivationLastCall);
        publicActivationJournal=journal;
        PublicOwnGroupActivation.Port port=new PublicOwnGroupActivation.Port(){
            @Override public void requireOriginalGuards()throws Exception{
                if(!Thread.holdsLock(dispatchGate)||created!=publicCreateReturnedHandle||created!=virtual
                        ||created.getDisplay()==null||created.getDisplay().getDisplayId()!=displayId||displayId!=binding.targetId
                        ||closing.get()||publicAdmissionRetired.get()||!"INITIAL".equals(state)
                        ||SystemClock.elapsedRealtime()>=initializationDeadline)
                    throw new IOException("PUBLIC_ACTIVATION_CREATE_HANDLE_RETIRED");
                scope.requireConfig(config.ownerUid,config.generation,expires,config.profileTarget);
                guard(request,false);
            }
            @Override public PublicOwnGroupActivation.Census readCensus()throws Exception{
                return publicOwnGroupFramework.activationCensus(request.requestId,displayId,displayName);
            }
            @Override public void wakeCreatedDisplay(PublicOwnGroupActivation.Call call)throws Exception{
                requireOriginalGuards();
                if(publicActivationWakeCalls!=0||publicPowerManager==null
                        ||shell.checkSelfPermission("android.permission.DEVICE_POWER")!=0)
                    throw new IOException("PUBLIC_ACTIVATION_SCOPED_POWER_UNAVAILABLE");
                Method wake=PowerManager.class.getMethod("wakeUp",long.class,int.class,String.class,int.class);
                if(wake.getReturnType()!=void.class||PowerManager.class.getField("WAKE_REASON_APPLICATION").getInt(null)!=2)
                    throw new IOException("PUBLIC_ACTIVATION_EXACT_API_UNAVAILABLE");
                // Permission, credential policy, entire membership and original handle are fresh
                // after the durable attempt. No default/invalid-display API or fallback exists.
                PublicOwnGroupActivation.Census current=readCensus();
                PublicOwnGroupActivation.requireCall(binding,call,current,SystemClock.elapsedRealtime(),SystemClock.uptimeMillis());
                if(closing.get()||publicAdmissionRetired.get()||created!=virtual||created!=publicCreateReturnedHandle
                        ||SystemClock.elapsedRealtime()>=initializationDeadline||SystemClock.elapsedRealtime()>=request.deadline)
                    throw new IOException("PUBLIC_ACTIVATION_RETIRED_BEFORE_API");
                publicActivationLastCall=current;publicActivationWakeCalls=1;
                wake.invoke(publicPowerManager,call.uptime,2,"HeptaOwnedStartup:"+config.generation,displayId);
            }
        };
        new PublicOwnGroupActivation(port,new PublicOwnGroupActivation.Clock(){
            public long elapsed(){return SystemClock.elapsedRealtime();}
            public long uptime(){return SystemClock.uptimeMillis();}
            public void pause(long millis)throws Exception{Thread.sleep(millis);}
        },journal,binding).activate();
        // Actual ON and a held lease remain required by the unchanged original method.
    }
    private Object publicActivationEvidence()throws Exception{
        PublicOwnGroupActivationJournal journal=publicActivationJournal;
        if(journal!=null)return new JSONObject(journal.evidence());
        if(!publicActivationAlreadyOn)return JSONObject.NULL;
        return new JSONObject().put("schema",PublicOwnGroupActivation.SCHEMA).put("generation",config.generation)
                .put("scope_sha256",config.publicOwnGroupScope.sha256).put("outcome","ALREADY_ON_NO_ACTIVATION")
                .put("actual_scoped_wake_calls",0).put("global_or_default_wake",false).put("journal_required",false)
                .put("original_lease_verified",false).put("business_success",false).put("resource_absence_proven",false);
    }
    private void acquirePublicScreenLease(final VirtualDisplay created,long initializationDeadline)throws Exception{
        if(config.publicOwnGroupScope==null)return;
        if(created==null||created!=publicCreateReturnedHandle||created!=virtual||!publicOwnGroupDisplayReady
                ||publicOwnGroupLastReadback==null||!publicOwnGroupFramework.frozenIdentityMatches(displayId,displayName))
            throw new IOException("PUBLIC_SCREEN_CREATE_HANDLE_UNBOUND");
        final PublicOwnGroupPolicy.DisplayState bound=publicOwnGroupLastReadback.display;
        publicScreenLease.acquireInitiallyOn(new PublicOwnGroupScreenLease.Port(){
            private PowerManager.WakeLock token;
            @Override public PublicOwnGroupScreenLease.Snapshot read()throws Exception{
                if(created!=publicCreateReturnedHandle||created!=virtual||created.getDisplay().getDisplayId()!=displayId
                        ||closing.get()||publicAdmissionRetired.get())throw new IOException("PUBLIC_SCREEN_CREATE_HANDLE_RETIRED");
                PublicOwnGroupScreenLease.Snapshot actual=publicOwnGroupFramework.screenSnapshot(displayId,displayName);
                if(actual.id!=bound.displayId||!actual.name.equals(bound.name)||!actual.uniqueId.equals(bound.uniqueId)
                        ||actual.group!=bound.groupId||actual.ownerUid!=bound.ownerUid||!actual.ownerPackage.equals(bound.ownerPackage)
                        ||actual.flags!=bound.flags)throw new IOException("PUBLIC_SCREEN_FROZEN_IDENTITY_CHANGED");
                return actual;
            }
            @Override public void acquire(int flags,int selected,long remaining)throws Exception{
                if(flags!=0x0000000a||selected!=displayId||selected<=1||remaining<=0||remaining>BrokerProtocol.MAX_TTL_MS
                        ||closing.get()||publicAdmissionRetired.get())throw new IOException("PUBLIC_SCREEN_ACQUIRE_SCOPE_INVALID");
                Object value=newDisplayWakeLock.invoke(publicPowerManager,flags,"HeptaBackground:"+config.generation,selected);
                if(!(value instanceof PowerManager.WakeLock))throw new IOException("PUBLIC_SCREEN_WAKE_LOCK_UNAVAILABLE");
                token=(PowerManager.WakeLock)value;token.setReferenceCounted(false);
                // No ACQUIRE_CAUSES_WAKEUP or ON_AFTER_RELEASE: a newly created display must still be ON.
                token.acquire(remaining);
            }
            @Override public boolean held(){return token!=null&&token.isHeld();}
            @Override public void release(){if(token!=null&&token.isHeld())token.release();}
        },initializationDeadline,Thread::sleep);
    }
    /** Copies existing values only; no framework query, permission or authority. */
    private void beginGeneralStartupDiagnostics(){
        try{
            if(!config.generalAppLease||config.publicOwnGroupScope==null||publicScreenLease==null
                    ||generalStartupDiagnostic!=null||displayId<=1)return;
            PublicOwnGroupPolicy.Scope scope=config.publicOwnGroupScope;
            GeneralAppStartupTrace trace=new GeneralAppStartupTrace(publicScreenLease,scope.taskId,config.generation,
                    scope.ownerSha256,config.profileTarget.sha256,config.profileTarget.packageName,displayId,
                    scope.createdElapsedMs,expires,SystemClock.elapsedRealtime(),-1,"broker");
            generalStartupDiagnostic=trace;publicScreenLease.observeStartupWith(trace);
        }catch(Throwable diagnosticUnavailable){/* Original activation/acquire behavior is unchanged. */}
    }
    private void noteGeneralStartupCensus(int locations,int roots,int leaves,boolean targetIdentity,long observed){
        try{
            GeneralAppStartupTrace trace=generalStartupDiagnostic;
            if(trace!=null)trace.taskCensus(publicScreenLease,config.publicOwnGroupScope.taskId,config.generation,
                    displayId,observed,locations,roots,leaves,targetIdentity);
        }catch(Throwable diagnosticUnavailable){/* The actual policy read and its original guard already ran. */}
    }
    private void finishGeneralStartupDiagnostics(String reason){
        try{
            GeneralAppStartupTrace trace=generalStartupDiagnostic;
            if(trace!=null)trace.finish(publicScreenLease,config.publicOwnGroupScope.taskId,config.generation,
                    displayId,SystemClock.elapsedRealtime(),reason);
        }catch(Throwable diagnosticUnavailable){/* No cleanup or request outcome is replaced. */}
    }
    private void appendGeneralStartupDiagnostics(JSONObject destination){
        try{
            GeneralAppStartupTrace trace=generalStartupDiagnostic;
            if(trace!=null)destination.put("general_startup_trace",new JSONObject(trace.evidence(publicScreenLease,
                    config.publicOwnGroupScope.taskId,config.generation,displayId)));
        }catch(Throwable diagnosticUnavailable){/* Diagnostics cannot authorize or suppress terminal output. */}
    }
    private void retirePublicScreenLease(){if(publicScreenLease!=null)publicScreenLease.retire();}

    /** Logical maximum display region, not physical panel pixels or a foreground App window. */
    static final class DisplayGeometry {
        // Admission bounds; the existing screenshot path independently retains its 16M-pixel cap.
        static final int MAX_EDGE = 4096, MIN_DENSITY = 80, MAX_DENSITY = 1000;
        static final long MAX_PIXELS = 16000000L;
        final int displayId, width, height, density, rotation;
        final String name;
        final long startedElapsed, endedElapsed;
        private DisplayGeometry(int id, String name, int width, int height, int density, int rotation,
                                long started, long ended) {
            this.displayId=id;this.name=name;this.width=width;this.height=height;
            this.density=density;this.rotation=rotation;this.startedElapsed=started;this.endedElapsed=ended;
        }
        static DisplayGeometry snapshotDefault(DisplayManager manager) throws BrokerProtocol.Refusal {
            if (manager == null) throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_UNAVAILABLE");
            // Never choose the first enumerated display: a foldable's cover display is a different ID.
            DisplayGeometry first=read(manager.getDisplay(Display.DEFAULT_DISPLAY),Display.DEFAULT_DISPLAY);
            DisplayGeometry second=read(manager.getDisplay(Display.DEFAULT_DISPLAY),Display.DEFAULT_DISPLAY);
            if (!first.sameSize(second) || first.rotation!=second.rotation || !first.name.equals(second.name)
                || second.startedElapsed<first.endedElapsed)
                throw new BrokerProtocol.Refusal("DEFAULT_DISPLAY_GEOMETRY_CHANGED");
            return new DisplayGeometry(second.displayId,second.name,second.width,second.height,second.density,
                second.rotation,first.startedElapsed,second.endedElapsed);
        }
        @SuppressWarnings("deprecation")
        static DisplayGeometry read(Display actual, int expectedId) throws BrokerProtocol.Refusal {
            long started=SystemClock.elapsedRealtime();
            if (expectedId<0 || actual==null || !actual.isValid() || actual.getDisplayId()!=expectedId)
                throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_UNAVAILABLE");
            String name=actual.getName();
            int rotation=actual.getRotation();
            DisplayMetrics metrics=new DisplayMetrics();
            // This non-Activity broker sizes a new display. getRealMetrics preserves the current
            // logical/max-bounds region, rotation and wm overrides; no Display.Mode fallback.
            actual.getRealMetrics(metrics);
            if (!actual.isValid() || actual.getDisplayId()!=expectedId || name==null || name.isEmpty()
                || name.length()>256 || !name.equals(actual.getName()) || rotation!=actual.getRotation())
                throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_CHANGED_DURING_READ");
            int width=metrics.widthPixels,height=metrics.heightPixels,density=metrics.densityDpi;
            long ended=SystemClock.elapsedRealtime();
            if (width<1 || height<1 || width>MAX_EDGE || height>MAX_EDGE || (long)width*height>MAX_PIXELS
                || density<MIN_DENSITY || density>MAX_DENSITY || rotation<0 || rotation>3
                || started<0 || ended<started)
                throw new BrokerProtocol.Refusal("DISPLAY_GEOMETRY_BOUNDS");
            return new DisplayGeometry(expectedId,name,width,height,density,rotation,started,ended);
        }
        boolean sameSize(DisplayGeometry other) {
            return other!=null && width==other.width && height==other.height && density==other.density;
        }
        java.util.Map<String,Object> evidence() {
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("metrics_source","android.view.Display.getRealMetrics");out.put("display_id",displayId);
            out.put("display_name",name);out.put("width",width);out.put("height",height);out.put("density",density);
            out.put("rotation",rotation);out.put("pixels",(long)width*height);out.put("max_pixels",MAX_PIXELS);
            out.put("observed_started_elapsed_ms",startedElapsed);out.put("observed_ended_elapsed_ms",endedElapsed);
            return out;
        }
    }

    private void ensureNameAbsent() throws BrokerProtocol.Refusal {
        for (Display d : displays.getDisplays()) if (displayName.equals(d.getName()))
            throw new BrokerProtocol.Refusal("GENERATION_DISPLAY_ALREADY_EXISTS");
    }

    private void verifyLaunchedLocations(TaskSnapshot s) throws BrokerProtocol.Refusal {
        for (String pkg : launched) s.requireNoOtherDisplay(pkg, displayId);
    }

    /** Read the actual exported component twice; a missing mode is never substituted with zero. */
    private BackgroundOwnedTaskPolicy.Activity launchActivityInfo(ComponentName component, String pkg,
                                                                  int expectedUid) throws Exception {
        if (component == null || !pkg.equals(component.getPackageName()))
            throw new BrokerProtocol.Refusal("LAUNCH_ACTIVITY_COMPONENT_CHANGED");
        ActivityInfo info = shell.getPackageManager().getActivityInfo(component, 0);
        if (info == null || info.applicationInfo == null || !pkg.equals(info.packageName)
            || !pkg.equals(info.applicationInfo.packageName)
            || !component.equals(new ComponentName(info.packageName, info.name))
            || (expectedUid >= 0 && info.applicationInfo.uid != expectedUid))
            throw new BrokerProtocol.Refusal("LAUNCH_ACTIVITY_IDENTITY_CHANGED");
        try {
            return new BackgroundOwnedTaskPolicy.Activity(info.packageName, component.flattenToString(),
                info.applicationInfo.uid, info.launchMode, info.documentLaunchMode, info.flags,
                info.enabled, info.applicationInfo.enabled, info.exported, info.targetActivity,
                info.permission, info.applicationInfo.sourceDir);
        } catch (IllegalArgumentException invalid) {
            throw new BrokerProtocol.Refusal("LAUNCH_ACTIVITY_IDENTITY_INVALID");
        }
    }

    /**
     * RootTaskInfo exposes task names plus top/base activities, not every buried activity.
     * A missing package in that metadata cannot authorize a framework task-reuse mode.
     * Keep only the supported standard/NONE fresh-task path; never migrate or clear a user task.
     */
    private static void requireIsolatedTaskLaunch(BackgroundOwnedTaskPolicy.Plan plan)
            throws BrokerProtocol.Refusal {
        if (plan == null || !plan.eligible)
            throw new BrokerProtocol.Refusal("BACKGROUND_LAUNCH_CAPABILITY_UNAVAILABLE");
    }

    private JSONObject taskLaunchPolicyEvidence(BrokerProtocol.Request request,
            BackgroundOwnedTaskPolicy.Activity activity, BackgroundOwnedTaskPolicy.Plan plan) throws Exception {
        return new JSONObject().put("schema",BackgroundOwnedTaskPolicy.SCHEMA)
            .put("request_id",request.requestId).put("generation",plan.generation)
            .put("display_id",plan.displayId).put("package",plan.packageName)
            .put("component",plan.component).put("target_uid",plan.targetUid)
            .put("activity_info_source","PackageManager.getActivityInfo")
            .put("activity_info_rechecked_before_dispatch",true)
            .put("actual_launch_mode",plan.launchMode).put("actual_document_launch_mode",plan.documentLaunchMode)
            .put("actual_activity_info_flags",plan.manifestFlags)
            .put("actual_activity_enabled",activity.enabled).put("actual_application_enabled",activity.applicationEnabled)
            .put("actual_exported",activity.exported)
            .put("actual_target_activity",activity.targetActivity==null?JSONObject.NULL:activity.targetActivity)
            .put("actual_required_permission",activity.permission==null?JSONObject.NULL:activity.permission)
            .put("actual_source_dir",activity.sourceDir)
            .put("original_intent_flags",plan.originalFlags).put("outbound_intent_flags",plan.outboundFlags)
            .put("policy_eligible",plan.eligible).put("policy_reason",plan.reason)
            .put("new_document_requested",plan.newDocumentRequested)
            .put("retain_in_recents_requested",(plan.outboundFlags&BackgroundOwnedTaskPolicy.RETAIN_IN_RECENTS)!=0)
            .put("framework_adjusted_flags_verified",plan.frameworkFlagsVerified)
            .put("new_owned_task_identity_verified",plan.taskOwnershipVerified)
            .put("recents_cleanup_verified",plan.recentsCleanupVerified)
            .put("scope","Outbound new-task Intent only; no task removal or global policy change; not a cleanup proof.");
    }

    /** Requires the privileged whole-root list, not a per-application filtered getRunningTasks view. */
    private TaskSnapshot snapshot() throws Exception {
        Object raw = allRootTasks.invoke(activityTasks);
        if (!(raw instanceof List)) throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_UNAVAILABLE");
        List<?> roots = (List<?>) raw;
        if (roots.isEmpty() || roots.size() > 256) throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_BOUNDS");
        List<TaskRow> rows = new ArrayList<TaskRow>(); int childrenCount = 0;
        for (Object root : roots) {
            if (root == null) throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_INCOMPLETE");
            Class<?> type = root.getClass();
            int id = type.getField("displayId").getInt(root);
            boolean visible = type.getField("visible").getBoolean(root);
            int activities = type.getField("numActivities").getInt(root);
            if (activities < 0 || activities > 2048)
                throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_BOUNDS");
            Set<String> packages = new LinkedHashSet<String>();
            ComponentName top = component(type.getField("topActivity").get(root));
            ComponentName base = component(type.getField("baseActivity").get(root));
            if (top != null) packages.add(top.getPackageName());
            if (base != null) packages.add(base.getPackageName());
            Object childIds = type.getField("childTaskIds").get(root);
            Object childNames = type.getField("childTaskNames").get(root);
            if (!(childIds instanceof int[]) || !(childNames instanceof String[])
                || ((int[]) childIds).length != ((String[]) childNames).length)
                throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_INCOMPLETE");
            String[] names = (String[]) childNames; childrenCount += names.length;
            if (id < 0 || childrenCount > 2048) throw new BrokerProtocol.Refusal("TASK_SNAPSHOT_BOUNDS");
            // Root TaskInfo counts non-finishing descendant activities. Empty organizer containers have
            // literal "unknown" child names; admission requires all independent fields here.
            boolean emptyContainer = activities == 0 && !visible && top == null && base == null;
            boolean ownedAnchorSeen=false;
            for (int childIndex=0;childIndex<names.length;childIndex++) {
                String name=names[childIndex];
                ComponentName child = name == null ? null : ComponentName.unflattenFromString(name);
                if (child != null) packages.add(child.getPackageName());
                else if (BrokerProtocol.packageName(name)) packages.add(name);
                else if (emptyContainer && "unknown".equals(name)) { /* Empty task metadata; never ignore a resolved app package. */ }
                else if ("unknown".equals(name) && !ownedAnchorSeen && ownedSingleTask!=null
                    && ownedSingleTask.provesEmptyAnchor(id,type.getField("taskId").getInt(root),((int[])childIds)[childIndex])) {
                    /* Only the new generation's fresh empty anchor; all other unresolved children still reject. */
                    ownedAnchorSeen=true;
                }
                else if("unknown".equals(name)&&!ownedAnchorSeen&&ownedWebTask!=null
                        &&ownedWebTask.provesEmptyAnchor(id,type.getField("taskId").getInt(root),((int[])childIds)[childIndex])){
                    ownedAnchorSeen=true;
                }
                else throw new BrokerProtocol.Refusal("TASK_COMPONENT_UNRESOLVED");
            }
            rows.add(new TaskRow(id, visible, top == null ? null : top.getPackageName(), packages));
        }
        return new TaskSnapshot(rows);
    }

    private static ComponentName component(Object value) throws BrokerProtocol.Refusal {
        if (value == null || value instanceof ComponentName) return (ComponentName) value;
        throw new BrokerProtocol.Refusal("TASK_COMPONENT_UNRESOLVED");
    }
    private static final class TaskRow {
        final int display; final boolean visible; final String top; final Set<String> packages;
        TaskRow(int display, boolean visible, String top, Set<String> packages) {
            this.display = display; this.visible = visible; this.top = top; this.packages = packages;
        }
    }
    private static final class TaskSnapshot {
        final List<TaskRow> rows;
        TaskSnapshot(List<TaskRow> rows) { this.rows = rows; }
        void requireNoOtherDisplay(String pkg, int display) throws BrokerProtocol.Refusal {
            for (TaskRow row : rows) if (row.display != display && row.packages.contains(pkg))
                throw new BrokerProtocol.Refusal(row.display == 0 ? "APP_ALREADY_ON_MAIN_DISPLAY" : "APP_ALREADY_ON_OTHER_DISPLAY");
        }
        String singleVisibleTop(int display) throws BrokerProtocol.Refusal {
            String result = null;
            for (TaskRow row : rows) if (row.display == display && row.visible && row.top != null) {
                if (result != null && !result.equals(row.top)) throw new BrokerProtocol.Refusal("AMBIGUOUS_TARGET_WINDOW");
                result = row.top;
            }
            return result;
        }
    }

    private void startWatchdog() {
        Thread watchdog = new Thread(() -> {
            while (true) {
                long now = SystemClock.elapsedRealtime();
                // PowerManager's timeout posts to the unpumped main Looper in this app_process.
                // This independent watchdog is the authoritative absolute screen-lease deadline.
                if(publicScreenLease!=null)publicScreenLease.observeDeadline(now);
                if(config.publicOwnGroupScope!=null)publicSurfaceRetirement.observeDeadline(now);
                // Closing normally stops request-deadline checks. This one
                // failed read still has its original socket deadline, with no
                // close-response grace, even if a peer stops reading mid-frame.
                PublicPreparationErrorReply failureReply=preparationErrorReply;
                if(failureReply!=null&&failureReply.expired(connection,now,preparationFailureCleanupDeadline()))
                    closeSockets();
                if (cleanupStarted.get() && now >= cleanupWatchdogDeadline() && !releasedProfileReplyMayFlush(now)) {
                    boolean known = cleanupDone.getCount() == 0 && "RELEASED".equals(state);
                    if(config.profileTarget!=null&&profileCustody.known()){
                        state=releasedState();haltAfterBootRead(0);
                    }
                    if(config.profileTarget!=null&&profileCustody.retain()){
                        quarantineProfile("cleanup_deadline");printTerminal();retainedWatchdogHoldPublished=true;return;
                    }
                    if(publicNotesCustody!=null&&publicNotesCustody.known()){
                        state=releasedState();haltAfterBootRead(0);
                    }
                    if(publicNotesCustody!=null&&publicNotesCustody.retain()){
                        quarantinePublicNotes("NOTES_CLEANUP_DEADLINE");printTerminal();return;
                    }
                    if(webScope()&&(webDisplayCustody.retain()||webRetainedReplyPending)){state="CLEANUP_UNKNOWN";printTerminal();return;}
                    if (!known) state = "CLEANUP_UNKNOWN";
                    // Bound even a stalled cleanup or a client that stops reading the close response.
                    // Process death without confirmed absence is never labeled RELEASED.
                    haltAfterBootRead(known ? 0 : 70);
                }
                if (!closing.get()) {
                    if(ownerPreselection!=null&&ownerPreselection.commit.owner.observeDeadline(now))
                        shutdown("OWNER_PRESELECTION_EXPIRED_OR_RETIRED");
                    else if (now >= expires) shutdown("SESSION_EXPIRED");
                    else if (!frameworkReady && now - started >= STARTUP_MS) shutdown("FRAMEWORK_STARTUP_DEADLINE");
                    else if (frameworkReady && now - lastUnlockedCheck > ProfileTaskPolicy.MonitorRead.watchdogGap(
                            config.generalAppLease&&config.publicOwnGroupScope!=null&&config.profileTarget!=null))
                        shutdown("KEYGUARD_MONITOR_STALLED");
                    else if (requestDeadline != 0 && now >= requestDeadline) shutdown("REQUEST_DEADLINE");
                    else if (connectionDeadline != 0 && now >= connectionDeadline) {
                        // An unauthenticated slow peer may lose its own socket, but cannot retire a session.
                        if (requestDeadline != 0) shutdown("REQUEST_DEADLINE");
                        else { LocalSocket peer = connection; if (peer != null) try { peer.close(); } catch (IOException ignored) {} }
                    }
                }
                try { Thread.sleep(50); } catch (InterruptedException ignored) { /* Not a cancellation bypass. */ }
            }
        }, "HeptaBackgroundDeadline");
        watchdog.setDaemon(true); watchdog.start();
    }

    // A GeneralApp failure may precede the normal close phase. Reserve its complete
    // bounded teardown interval once, before any cleanup effect. The authenticated
    // normal-close phase supplies its own fixed read and effect deadlines.
    private long cleanupBudgetMs(){
        return config.generalAppLease&&config.profileTarget!=null?9000:CLEANUP_MS;
    }
    private long cleanupReadDeadline(){
        ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;
        ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;
        return normal!=null?normal.readDeadline():contacts!=null&&contacts.hasClose()?contacts.readDeadline():cleanupAt+cleanupBudgetMs()-100;
    }
    private long cleanupWatchdogDeadline(){
        ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;
        ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;
        return normal!=null?normal.watchdogDeadline():contacts!=null&&contacts.hasClose()?contacts.watchdogDeadline():cleanupAt+cleanupBudgetMs();
    }
    private long preparationFailureCleanupDeadline(){
        return cleanupAt>0?cleanupWatchdogDeadline():0;
    }
    private boolean preparationFailureReplyPending(long now){
        PublicPreparationErrorReply reply=preparationErrorReply;
        return reply!=null&&reply.pending(connection,now,preparationFailureCleanupDeadline());
    }
    private boolean profileCloseReplyPending(long now){
        LocalSocket peer=authenticatedProfileClosePeer;
        return peer!=null&&peer==connection&&closing.get()&&now<requestDeadline;
    }
    private boolean releasedProfileReplyMayFlush(long now){
        // Only a verified release may flush on the original authenticated close
        // socket. A bounded normal-profile read phase does not extend that request;
        // private/Notes cleanup and an unactivated phase retain the original bound.
        return profileCloseReplyPending(now)&&cleanupDone.getCount()==0&&"RELEASED".equals(state)
                &&profileCustody.known()&&now>=cleanupAt&&now<cleanupWatchdogDeadline()+750;
    }

    private void shutdown(String reason) {
        serve = false; beginCleanup(reason); closeSockets();
    }

    private void retireBootRead() {
        try { publicBootCount.abortForDeadline(); }
        catch(Throwable failure) { bootReadRetirementFailure=failure.getClass().getName(); }
    }

    private String releasedState() {
        WindowInfosCapture capture=calendarWindowCapture;
        return bootReadRetirementFailure==null&&(capture==null||capture.locallyDrained())?"RELEASED":"CLEANUP_UNKNOWN";
    }

    private void haltAfterBootRead(int exit) {
        if(webScope()&&(webDisplayCustody.retain()||webRetainedReplyPending)){state="CLEANUP_UNKNOWN";printTerminal();return;}
        try {
            retirePublicScreenLease();
            retireBootRead();
            if(bootReadRetirementFailure!=null)state="CLEANUP_UNKNOWN";
            printTerminal();
        }
        finally { Runtime.getRuntime().halt(bootReadRetirementFailure==null?exit:70); }
    }

    private void beginCleanup(String reason) {
        if(ownerPreselection!=null)ownerPreselection.commit.owner.retire("STOP",SystemClock.elapsedRealtime());
        closing.set(true);finishGeneralStartupDiagnostics("BROKER_CLEANUP_STARTED");
        WindowInfosCapture inputCapture=calendarWindowCapture;if(inputCapture!=null)inputCapture.retire();
        retirePublicScreenLease();
        retireBootRead();
        if(publicNotesCustody!=null)publicNotesCustody.retireAdmission();
        if(config.publicOwnGroupScope!=null){publicAdmissionRetired.set(true);beginPublicSurfaceDetach();}
        if (!cleanupStarted.compareAndSet(false, true)) return;
        cleanupAt = SystemClock.elapsedRealtime(); terminalReason = reason; state = "CLOSING";
        if(config.profileTarget!=null){beginProfileCleanup();return;}
        if(publicNotesCustody!=null){beginPublicNotesCleanup();return;}
        if(webScope()){beginWebCleanup();return;}
        Thread cleanup = new Thread(() -> {
            boolean releaseCallFailed = false;
            try {
                // Mutating calls and release share one gate. If a Binder call stalls while holding it,
                // the independent watchdog records UNKNOWN and terminates the owning process.
                synchronized (dispatchGate) {
                    BackgroundOwnedSingleTask ownedTasks=ownedSingleTask;
                    if(ownedTasks!=null)try { ownedTasks.retire(); } catch(Throwable error) { releaseCallFailed=true; }
                    WebHelperOwnedTask webTasks=ownedWebTask;
                    if(webTasks!=null)try{webTasks.retire();}catch(Throwable error){releaseCallFailed=true;}
                    VirtualDisplay owned = virtual;
                    if (owned != null) try { owned.release(); } catch (Throwable error) { releaseCallFailed = true; }
                    ImageReader reader = surfaceReader;
                    if (reader != null) try { reader.close(); } catch (Throwable error) { releaseCallFailed = true; }
                    HandlerThread worker = displayThread;
                    if (worker != null) worker.quitSafely();
                }
                if (createInFlight || effectInFlight) { state = "CLEANUP_UNKNOWN"; return; }
                boolean gone = false;
                while (SystemClock.elapsedRealtime() - cleanupAt < CLEANUP_MS - 100) {
                    DisplayManager dm = displays;
                    if (dm == null) { gone = virtual == null && !createInFlight && !effectInFlight; break; }
                    boolean present = displayId > 0 && dm.getDisplay(displayId) != null;
                    for (Display d : dm.getDisplays()) if (displayName.equals(d.getName())) present = true;
                    if (!present && (ownedSingleTask==null || ownedSingleTask.absent())
                            &&(ownedWebTask==null||ownedWebTask.absent())) { gone = true; break; }
                    Thread.sleep(25);
                }
                // A release exception can still end in proven absence; the actual absence is decisive.
                state = gone && !createInFlight && !effectInFlight ? releasedState() : "CLEANUP_UNKNOWN";
                if (releaseCallFailed && !gone) terminalReason += ":release_api_failed";
            } catch (Throwable error) { state = "CLEANUP_UNKNOWN"; }
            finally { cleanupDone.countDown(); }
        }, "HeptaBackgroundCleanup");
        cleanup.setDaemon(true); cleanup.start();
    }


    private boolean webScope(){
        return config.profileTarget==null&&config.publicOwnGroupScope==null&&!config.generalAppLease
                &&config.packages.size()==1&&config.packages.contains(WebHelperOwnedTask.PACKAGE);
    }
    private void requireWebDestroyMode()throws Exception{
        if(!webScope())return;
        VirtualDisplay held=virtual;Display actual=displays==null?null:displays.getDisplay(displayId);
        if(held==null||actual==null||!actual.isValid()||displayId<=1
                ||held.getDisplay().getDisplayId()!=displayId||!displayName.equals(actual.getName()))
            throw new IOException("WEB_HELD_DISPLAY_IDENTITY_CHANGED");
        Object raw=Display.class.getMethod("getRemoveMode").invoke(actual);
        int destroy=Display.class.getField("REMOVE_MODE_DESTROY_CONTENT").getInt(null);
        if(!(raw instanceof Integer))throw new IOException("WEB_DISPLAY_REMOVE_MODE_UNAVAILABLE");
        webDisplayCustody.destroyMode(((Integer)raw).intValue(),destroy);
    }
    private long webOrganizerDeadline(long ordinary){
        Long retained=webCleanupReadDeadline.get();return retained==null?ordinary:retained.longValue();
    }
    private void requireWebCleanupIdentity(Object held,long deadline)throws Exception{
        long now=SystemClock.elapsedRealtime();
        if(!webScope()||held==null||held!=virtual||!closing.get()||!cleanupStarted.get()
                ||createInFlight||effectInFlight||now>=deadline)
            throw new IOException("WEB_CLEANUP_OWNER_OR_DEADLINE_CHANGED");
        if(webHelperPeer!=null)webHelperPeer.requireCurrent();
        TaskSnapshot actual=snapshot();actual.requireNoOtherDisplay(WebHelperOwnedTask.PACKAGE,displayId);
        Display d=displays==null?null:displays.getDisplay(displayId);
        if(d!=null){verifyDisplay();requireWebDestroyMode();}
        else if(!webDisplayAbsent())throw new IOException("WEB_CLEANUP_DISPLAY_IDENTITY_UNKNOWN");
        if(ownedWebTask==null){
            if(webTaskLaunchAttempted)throw new IOException("WEB_CLEANUP_TASK_OBJECT_MISSING");
            Object raw=Class.forName("android.app.IActivityTaskManager").getMethod("getAllRootTaskInfos").invoke(activityTasks);
            if(!(raw instanceof java.util.List)||((java.util.List<?>)raw).size()>2048)
                throw new IOException("WEB_EMPTY_DISPLAY_CENSUS_INCOMPLETE");
            for(Object row:(java.util.List<?>)raw)if(row==null||row.getClass().getField("displayId").getInt(row)==displayId)
                throw new IOException("WEB_UNHELD_DISPLAY_TASK_PRESENT");
        }
        if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("WEB_CLEANUP_DEADLINE");
    }
    private boolean webDisplayAbsent()throws Exception{
        DisplayManager manager=displays;
        if(manager==null||displayId<=1)return false;
        if(manager.getDisplay(displayId)!=null)return false;
        Display[] all=manager.getDisplays();if(all==null||all.length>256)throw new IOException("WEB_DISPLAY_CENSUS_INCOMPLETE");
        for(Display d:all)if(d==null||displayName.equals(d.getName())||d.getDisplayId()==displayId)return false;
        return true;
    }
    private boolean closeWebHeldDisplay(boolean retained,long deadline)throws Exception{
        final VirtualDisplay held=virtual;long began=SystemClock.elapsedRealtime();
        if(held==null&&!createInFlight){
            if(webTaskLaunchAttempted||ownedWebTask!=null)throw new IOException("WEB_CLEANUP_HELD_HANDLE_MISSING");
            webDisplayCustody.noCreate();return true;
        }
        if(began>=deadline)throw new IOException("WEB_CLEANUP_DEADLINE");
        webCleanupReadDeadline.set(deadline);
        try{return webDisplayCustody.close(held,ownedWebTask,began,deadline,SystemClock::elapsedRealtime,
                new WebHelperOwnedTask.DisplayCustody.Operations(){
                    public void requireIdentity(Object value,long until)throws Exception{requireWebCleanupIdentity(value,until);}
                    public boolean displayAbsent(Object value,long until)throws Exception{
                        if(value!=virtual||SystemClock.elapsedRealtime()>=until)throw new IOException("WEB_CLEANUP_HELD_HANDLE_CHANGED");
                        return webDisplayAbsent();
                    }
                    public void release(Object value)throws Exception{
                        if(value!=held||value!=virtual)throw new IOException("WEB_CLEANUP_RELEASE_HANDLE_CHANGED");
                        held.release();
                    }
                    public void closeSurface()throws Exception{
                        if(surfaceReader!=null)surfaceReader.close();if(displayThread!=null)displayThread.quitSafely();
                    }
                },retained);
        }finally{webCleanupReadDeadline.remove();}
    }
    private void beginWebCleanup(){
        Thread cleanup=new Thread(()->{
            try{synchronized(dispatchGate){
                boolean known=closeWebHeldDisplay(false,cleanupAt+CLEANUP_MS-100);
                state=known?releasedState():"CLEANUP_UNKNOWN";
            }}catch(Throwable unknown){state="CLEANUP_UNKNOWN";terminalReason+=":web_owned_cleanup_unknown";}
            finally{cleanupDone.countDown();}
        },"HeptaWebOwnedCleanup");
        cleanup.setDaemon(true);cleanup.start();
    }
    /** The original close protocol is the only accepted operation after business retirement. */
    private void startWebRetainedCloseServer(){
        if(!webScope()||!webDisplayCustody.retain()||!webRetainedServerStarted.compareAndSet(false,true))return;
        Thread serverThread=new Thread(()->{
            try(LocalServerSocket cleanupServer=new LocalServerSocket(config.socketName)){
                while(webDisplayCustody.retain()){
                    LocalSocket peer=cleanupServer.accept();final AtomicBoolean finished=new AtomicBoolean(false);
                    Thread timer=new Thread(()->{
                        try{Thread.sleep(4000);}catch(InterruptedException ignored){}
                        if(!finished.get())try{peer.close();}catch(IOException ignored){}
                    },"HeptaWebCloseTransportDeadline");timer.setDaemon(true);timer.start();
                    try{
                        peer.setSoTimeout(3500);
                        if(peer.getPeerCredentials().getUid()!=config.ownerUid)continue;
                        BrokerProtocol.Request request=BrokerProtocol.Request.parse(BrokerProtocol.readFrame(peer.getInputStream()));
                        request.authenticate(config,peer.getPeerCredentials().getUid());
                        long now=SystemClock.elapsedRealtime();
                        if(!"close".equals(request.operation)||request.deadline<=now||request.deadline-now>3500
                                ||!closing.get()||serve||cleanupDone.getCount()!=0||createInFlight||effectInFlight)
                            throw new IOException("WEB_RETAINED_CLOSE_NOT_ADMITTED");
                        byte[] reply=receipts.replay(request);
                        webRetainedReplyPending=true;
                        if(reply==null){
                            if(webDisplayCustody.inFlight())throw new IOException("WEB_RETAINED_CLOSE_IN_FLIGHT");
                            java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
                            Thread worker=new Thread(()->{
                                try{synchronized(dispatchGate){
                                    closeWebHeldDisplay(true,request.deadline);
                                    state=webDisplayCustody.known()?releasedState():"CLEANUP_UNKNOWN";
                                }}catch(Throwable unknown){state="CLEANUP_UNKNOWN";}
                                finally{done.countDown();}
                            },"HeptaWebRetainedClose");
                            worker.setDaemon(true);worker.start();
                            done.await(Math.max(1,request.deadline-SystemClock.elapsedRealtime()),TimeUnit.MILLISECONDS);
                            if(done.getCount()!=0)state="CLEANUP_UNKNOWN";
                            JSONObject result=new JSONObject(new String(response(request,"RELEASED".equals(state),
                                    "RELEASED".equals(state)?null:"WEB_RETAINED_CLEANUP_UNKNOWN",false),StandardCharsets.UTF_8));
                            result.put("web_retained_close",true).put("web_original_business_retired",true)
                                    .put("web_retained_started_elapsed_ms",now).put("web_retained_deadline_elapsed_ms",request.deadline);
                            reply=result.toString().getBytes(StandardCharsets.UTF_8);receipts.remember(request,reply);
                        }
                        BrokerProtocol.writeFrame(peer.getOutputStream(),reply);
                    }catch(Throwable unknown){
                        // The old UNKNOWN/task receipt is immutable. Invalid requests never authorize an effect.
                    }finally{
                        finished.set(true);try{peer.close();}catch(IOException ignored){}
                        webRetainedReplyPending=false;
                    }
                }
            }catch(Throwable unavailable){webRetainedServerError=code(unavailable);}
        },"HeptaWebRetainedCloseServer");
        serverThread.setDaemon(true);serverThread.start();
    }
    private void holdWebCustody(){
        while(webScope()&&(webDisplayCustody.retain()||webRetainedReplyPending)){
            startWebRetainedCloseServer();
            try{Thread.sleep(250);}catch(InterruptedException ignored){}
        }
    }

    private void beginPublicSurfaceDetach(){
        if(config.publicOwnGroupScope==null||!publicAdmissionRetired.get()||!closing.get())return;
        if(!publicSurfaceRetirement.request(SystemClock.elapsedRealtime()))return;
        startPublicSurfaceDetach(null);
    }
    private void startPublicSurfaceDetach(final VirtualDisplay lateCreated){
        if(config.publicOwnGroupScope==null||!publicAdmissionRetired.get()||!closing.get()||!publicSurfaceRetirement.retired())return;
        try{
        PublicOwnGroupSurfaceRetirement.OwnedSurface operation=new PublicOwnGroupSurfaceRetirement.OwnedSurface(){
            private VirtualDisplay exact;
            @Override public String prepare()throws Exception{
                // A create call can still be returning. Wait only for that actual in-memory handle;
                // expiry/stall keeps UNKNOWN and never invents authority from the display number.
                long until=publicSurfaceRetirement.deadlineElapsed();
                while(lateCreated==null&&publicCreateReturnedHandle==null&&createInFlight&&SystemClock.elapsedRealtime()<until)Thread.sleep(10);
                exact=lateCreated==null?publicCreateReturnedHandle:lateCreated;
                if(exact==null||exact!=virtual)throw new IOException("PUBLIC_OWNED_SURFACE_HANDLE_UNAVAILABLE");
                if(lateCreated!=null){
                    if(exact!=publicCreateReturnedHandle)throw new IOException("PUBLIC_CREATE_RETURNED_HANDLE_CHANGED");
                    return "CREATE_RETURNED_HANDLE_ONLY";
                }
                PublicOwnGroupFramework framework=publicOwnGroupFramework;
                if(framework!=null&&framework.hasFrozenIdentity()){
                    if(!framework.frozenIdentityMatches(displayId,displayName))throw new IOException("PUBLIC_FROZEN_SURFACE_IDENTITY_CHANGED");
                    return "FROZEN_FRAMEWORK_IDENTITY";
                }
                // Initializing has never admitted input/model work. The real returned Binder-owning
                // object is sufficient only for requesting this surface's shutdown, never for activation.
                return "CREATE_RETURNED_HANDLE_ONLY";
            }
            @Override public void detach(PublicOwnGroupSurfaceRetirement.ApiEntry entry)throws Exception{
                if(!publicAdmissionRetired.get()||!closing.get()||exact==null||exact!=publicCreateReturnedHandle||exact!=virtual)
                    throw new IOException("PUBLIC_OWNED_SURFACE_HANDLE_CHANGED");
                entry.beforeCall();
                exact.setSurface(null);
            }
        };
        Thread worker=new Thread(()->{
            if(lateCreated==null)publicSurfaceRetirement.run(operation,SystemClock::elapsedRealtime);
            else publicSurfaceRetirement.runLateCreated(operation,SystemClock::elapsedRealtime);
        },"HeptaPublicOwnedSurfaceDetach");
        worker.setDaemon(true);worker.start();
        }catch(Throwable unavailable){publicSurfaceRetirement.workerUnavailable(unavailable,SystemClock.elapsedRealtime());}
    }
    private JSONObject publicDetachEvidence(){return new JSONObject(publicSurfaceRetirement.evidence());}

    private void beginPublicNotesCleanup(){
        try{
        Thread cleanup=new Thread(()->{
            try{
                PublicPersonalNotesCustody custody=publicNotesCustody;
                PublicPersonalNotesRetirementAdapter retirementAdapter;
                PublicPersonalNotesRetirement retirement;
                synchronized(dispatchGate){
                    if(!custody.createAttempted()){
                        if(virtual!=null||createInFlight||effectInFlight)throw new IOException("NOTES_CREATE_STATE_UNKNOWN");
                        custody.notCreated();state=releasedState();return;
                    }
                    PublicPersonalNotesReader reader=publicNotesReader;
                    if(reader==null||virtual==null||virtual!=publicCreateReturnedHandle||createInFlight||effectInFlight)
                        throw new IOException("NOTES_OWNED_DISPLAY_OR_READER_UNKNOWN");
                    long originalDeadline=cleanupAt+CLEANUP_MS-100;
                    retirementAdapter=new PublicPersonalNotesRetirementAdapter(shell,activityTasks,windowManager,displays,
                            reader,publicOwnGroupFramework,displayId,displayName,custody.expectedUid(),originalDeadline,()->{
                        if(!closing.get()||!publicAdmissionRetired.get()||!cleanupStarted.get()||virtual==null
                                ||virtual!=publicCreateReturnedHandle||createInFlight||effectInFlight)
                            throw new IOException("NOTES_RETIRED_ORIGINAL_HANDLE_REQUIRED");
                    });
                    retirement=new PublicPersonalNotesRetirement(custody,retirementAdapter,originalDeadline);
                    retirement.retire();
                    // Only this session's actual create-returned VD handle is released.
                    // Original attached leaf tokens have two complete absences first.
                    // No detached recent, numerical task id or broad root is removed.
                    if(virtual!=publicCreateReturnedHandle)throw new IOException("NOTES_OWNED_DISPLAY_CHANGED");
                    retirement.beforeRelease(SystemClock.elapsedRealtime());
                    custody.enterRelease(SystemClock.elapsedRealtime());virtual.release();custody.releaseReturned();
                    ImageReader images=surfaceReader;if(images!=null)images.close();
                    HandlerThread worker=displayThread;if(worker!=null)worker.quitSafely();
                }
                long end=cleanupAt+CLEANUP_MS-100;
                while(SystemClock.elapsedRealtime()<end){
                    if(!publicOwnedDisplayAbsent()){Thread.sleep(25);continue;}
                    PublicPersonalNotesRetirement.Sample sample=retirementAdapter.readReleased(custody.releasedRead());
                    retirement.afterRelease(sample,SystemClock.elapsedRealtime());
                    custody.observeAbsence(sample.frame.global,sample.recents,null,publicOwnedDisplayAbsent(),
                            sample.begin,sample.end,SystemClock.elapsedRealtime());
                    if(custody.known()){state=releasedState();return;}
                    Thread.sleep(50);
                }
                throw new IOException("NOTES_CLEANUP_ABSENCE_DEADLINE");
            }catch(Throwable error){
                if(publicNotesCleanupFailure==null)publicNotesCleanupFailure=error;
                publicNotesReadFailures.cleanup(error,SystemClock.elapsedRealtime());quarantinePublicNotes(error.getMessage());
            }
            finally{cleanupDone.countDown();}
        },"HeptaPublicNotesCleanup");cleanup.setDaemon(true);cleanup.start();
        }catch(Throwable scheduling){quarantinePublicNotes("NOTES_CLEANUP_WORKER_UNAVAILABLE");cleanupDone.countDown();}
    }
    private boolean publicOwnedDisplayAbsent()throws Exception{
        return PublicPersonalNotesRetirementAdapter.displayAbsent(displayId,displayName);
    }
    private void quarantinePublicNotes(String reason){
        retirePublicScreenLease();
        PublicPersonalNotesCustody custody=publicNotesCustody;
        if(custody!=null&&!custody.known())custody.unresolved(reason);
        serve=false;state=custody!=null&&custody.known()?releasedState():"CLEANUP_UNKNOWN";
        if(terminalReason.isEmpty())terminalReason=reason==null?"NOTES_CLEANUP_UNKNOWN":reason;
        LocalServerSocket socket=server;if(socket!=null)try{socket.close();}catch(IOException ignored){}
    }
    private void holdPublicNotesCustody(){
        while(publicNotesCustody!=null&&publicNotesCustody.retain()){
            try{Thread.sleep(250);}catch(InterruptedException ignored){}
        }
    }

    private void beginProfileCleanup(){
        if(contactsReadOnlyGroup!=null){beginContactsReadOnlyCleanup();return;}
        Thread cleanup=new Thread(()->{
            final ProfileOwnedTask tasks=profileOwnedTask;
            try{
                if(config.publicOwnGroupScope!=null&&tasks!=null&&"client_close".equals(terminalReason)
                        &&authenticatedProfileClosePeer!=null&&authenticatedProfileClosePeer==connection)
                    normalProfileCleanup=tasks.beginNormalCleanup(cleanupAt,requestDeadline,
                            ()->profileCustody.normalCleanupAllowed(),config.generalAppLease);
                synchronized(dispatchGate){
                    if(config.publicOwnGroupScope!=null&&!profileCustody.normalCleanupAllowed())
                        throw new IOException("PROFILE_CUSTODY_QUARANTINED");
                    if(tasks!=null){
                        profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.TASK_RETIRE);
                        tasks.retire(cleanupReadDeadline());
                        refreshProfileTaskEvidence();
                        if(!tasks.cleanupKnown())throw new IOException("PROFILE_TASK_RETIRE_UNCONFIRMED");
                    }else{
                        profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.UNLAUNCHED_PROFILE);
                        recheckProfile(false,cleanupReadDeadline());
                        requireUnlaunchedProfileEmpty();
                        profileCleanupReadback=emptyProfileCleanup(true);
                    }
                    profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.DISPLAY_RELEASE);
                    ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;
                    if(normal!=null)tasks.prepareNormalDisplayRelease(normal);
                    profileCustody.tasksVerified();
                    // The watchdog can mark uncertainty while a Binder call is in flight. It is
                    // monotonic: an observed quarantine refuses a new release call. A release
                    // already in flight can still time out; its custodian then remains alive.
                    if(!profileCustody.mayRelease())throw new IOException("PROFILE_CUSTODY_QUARANTINED");
                    VirtualDisplay owned=virtual;
                    if(normal!=null){
                        if(owned==null||owned!=publicCreateReturnedHandle||profileDisplayReleaseAttempted)
                            throw new IOException("PROFILE_NORMAL_CLEANUP_DISPLAY_HANDLE_CHANGED");
                        publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                        normal.claimDisplay(tasks);
                    }
                    if(owned!=null){profileDisplayReleaseAttempted=true;owned.release();}
                    if(normal!=null)normal.returnedDisplay(tasks);
                    ImageReader reader=surfaceReader;if(reader!=null)reader.close();
                    HandlerThread worker=displayThread;if(worker!=null)worker.quitSafely();
                }
                profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.DISPLAY_ABSENCE);
                if(createInFlight||effectInFlight)throw new IOException("PROFILE_EFFECT_UNRESOLVED");
                boolean gone=false;
                while(SystemClock.elapsedRealtime()<cleanupReadDeadline()){
                    DisplayManager dm=displays;
                    if(dm==null){gone=virtual==null&&!createInFlight&&!effectInFlight;break;}
                    boolean present=displayId>0&&dm.getDisplay(displayId)!=null;
                    for(Display display:dm.getDisplays())if(displayName.equals(display.getName()))present=true;
                    if(!present){gone=true;break;}
                    Thread.sleep(25);
                }
                if(!gone)throw new IOException("PROFILE_DISPLAY_ABSENCE_UNCONFIRMED");
                if(publicProfileHistory!=null){
                    profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.FINAL_PROFILE_IDENTITY);
                    ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;
                    if(normal!=null)normal.beginRead(tasks);
                    recheckProfile(false,profileDeadline());
                    profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.FINAL_GLOBAL_TASKS);
                    profileTargetSnapshot().requireDedicatedEmpty(config.profileTarget);
                    profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.FINAL_PUBLIC_RECENTS);
                    long began=SystemClock.elapsedRealtime(),deadline=profileDeadline();
                    String finalRecents=BackgroundTaskOrganizer.profileRecents(()->deadline);
                    ProfileTaskPolicy.Snapshot finalGlobal=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
                    if(publicProfileHistory.currentUnassignedHistory())
                        finalGlobal=finalGlobal.withResolvedActivity(config.profileTarget,profileReadback.activity);
                    publicProfileHistory.requireCurrentTargetAbsent(finalRecents,config.profileTarget,finalGlobal,
                            began,deadline,SystemClock::elapsedRealtime);
                    if(normal!=null)normal.requireFresh(tasks);
                }
                synchronized(profileTerminalDecisionGate){
                    profileCustody.displayVerifiedAbsent();state=releasedState();
                }
            }catch(Throwable error){
                // Never release, close the surface, halt, or exit merely because retire failed.
                if(profileOwnedTask!=null)refreshProfileTaskEvidence();
                quarantineProfile(code(error));
            }finally{cleanupDone.countDown();}
        },"HeptaProfileCleanup");
        cleanup.setDaemon(true);cleanup.start();
    }
    private void beginContactsReadOnlyCleanup(){
        final ContactsReadOnlyGroup tasks=contactsReadOnlyGroup;
        Thread cleanup=new Thread(()->{
            try{
                if(tasks==null||config.generalAppLease||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION)
                    throw new IOException("CONTACTS_CLEANUP_DOMAIN");
                if("client_close".equals(terminalReason)&&authenticatedProfileClosePeer!=null&&authenticatedProfileClosePeer==connection)
                    tasks.beginClose(cleanupAt,requestDeadline,()->profileCustody.normalCleanupAllowed());
                synchronized(dispatchGate){
                    if(tasks!=contactsReadOnlyGroup||!profileCustody.normalCleanupAllowed())throw new IOException("CONTACTS_CLEANUP_RETIRED");
                    profileCleanupFailures.phase(ProfileCleanupFailureAudit.Phase.TASK_RETIRE);
                    tasks.retire(cleanupReadDeadline());refreshProfileTaskEvidence();
                    if(!tasks.cleanupKnown())throw new IOException("CONTACTS_CLEANUP_UNKNOWN");
                    tasks.prepareDisplayRelease();profileCustody.tasksVerified();
                    if(!profileCustody.mayRelease()||virtual==null||virtual!=publicCreateReturnedHandle||profileDisplayReleaseAttempted)
                        throw new IOException("CONTACTS_DISPLAY_HANDLE_CHANGED");
                    publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);tasks.claimDisplay();
                    profileDisplayReleaseAttempted=true;virtual.release();tasks.returnedDisplay();
                    ImageReader reader=surfaceReader;if(reader!=null)reader.close();
                    HandlerThread worker=displayThread;if(worker!=null)worker.quitSafely();
                }
                if(createInFlight||effectInFlight)throw new IOException("PROFILE_EFFECT_UNRESOLVED");
                boolean absent=false;
                while(SystemClock.elapsedRealtime()<cleanupReadDeadline()){
                    DisplayManager dm=displays;if(dm==null)throw new IOException("CONTACTS_DISPLAY_SERVICE_MISSING");
                    boolean present=dm.getDisplay(displayId)!=null;for(Display d:dm.getDisplays())present|=displayName.equals(d.getName());
                    if(!present){absent=true;break;}Thread.sleep(25);
                }
                if(!absent)throw new IOException("CONTACTS_DISPLAY_ABSENCE_UNCONFIRMED");
                tasks.finalAbsence();refreshProfileTaskEvidence();
                synchronized(profileTerminalDecisionGate){profileCustody.displayVerifiedAbsent();state=releasedState();}
            }catch(Throwable error){tasks.fail();refreshProfileTaskEvidence();quarantineProfile(code(error));}
            finally{cleanupDone.countDown();}
        },"HeptaContactsReadonlyCleanup");cleanup.setDaemon(true);cleanup.start();
    }
    private void refreshProfileTaskEvidence(){
        ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;
        if(contacts!=null){profileCleanupReadback=contacts.cleanupEvidence();profilePersonalAudit=contacts.personalAudit();return;}
        ProfileOwnedTask tasks=profileOwnedTask;
        if(tasks!=null){profileCleanupReadback=tasks.cleanupEvidence();profilePersonalAudit=tasks.personalAudit();}
    }
    private java.util.Map<String,Object> emptyProfileCleanup(boolean known){
        ProfileInstallation target=config.profileTarget;
        java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
        out.put("schema","hepta.profile-task-cleanup.v1");out.put("generation",config.generation);
        out.put("display_id",displayId);out.put("target_sha256",target.sha256);
        out.put("user_id",target.profile.userId);out.put("user_serial",target.profile.serial);out.put("full_uid",target.fullUid);
        out.put("cleanup_known",known);out.put("live_tasks_absent",known);out.put("recents_tasks_absent",known);
        out.put("foreign_tasks_present",false);out.put("identity_unknown",!known);
        out.put("owned_tasks",java.util.Collections.emptyList());
        if(publicProfileHistory!=null){java.util.Map<String,Object> history=publicProfileHistory.evidence();out.put("public_foreign_recent_history",history);
            out.put("recents_absence_scope",PublicProfileRecentHistory.DETACHED_CUSTODY.equals(history.get("schema"))
                    ?PublicProfileRecentHistory.DETACHED_SCOPE:publicProfileHistory.currentUnassignedHistory()
                    ?"owned_target_only_with_preserved_selected_unassigned_history":publicProfileHistory.currentDormantHistory()
                    ?"owned_target_only_with_preserved_target_dormant_history":"owned_target_only_with_foreign_history_preserved");}
        return java.util.Collections.unmodifiableMap(out);
    }
    private void quarantineProfile(String reason){
        retirePublicScreenLease();
        java.util.Map<String,Object> fallback=profileCleanupReadback;
        if(fallback==null)fallback=emptyProfileCleanup(false);
        synchronized(profileTerminalDecisionGate){
            // A completed, verified normal release must win over a late watchdog tick.
            // A distinct retained cleanup keeps its original business UNKNOWN, too.
            if(profileCustody.known())return;
            ProfileOwnedTask.CleanupPhase normal=normalProfileCleanup;if(normal!=null)normal.fail();
            ContactsReadOnlyGroup contacts=contactsReadOnlyGroup;if(contacts!=null)contacts.fail();
            // Keep the first cleanup refusal separate from the original close/Stop reason.
            // Diagnostics never change custody, deadlines, or the cleanup outcome.
            try{profileCleanupFailures.record(reason,cleanupAt,cleanupReadDeadline(),SystemClock.elapsedRealtime());}
            catch(Throwable unavailable){/* Original quarantine remains authoritative. */}
            profileCustody.unresolved();serve=false;state="CLEANUP_UNKNOWN";
            java.util.Map<String,Object> previous=profileCleanupReadback;
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>(
                    previous==null?fallback:previous);
            out.put("cleanup_known",false);out.put("live_tasks_absent",false);out.put("recents_tasks_absent",false);
            out.put("identity_unknown",true);profileCleanupReadback=java.util.Collections.unmodifiableMap(out);
            if(terminalReason.isEmpty())terminalReason=reason;
        }
        LocalServerSocket listening=server;
        if(listening!=null)try{listening.close();}catch(IOException ignored){}
    }
    private final AtomicBoolean retainedRecheckStarted=new AtomicBoolean();
    private final ThreadLocal<Long> retainedReadDeadline=new ThreadLocal<Long>();
    private volatile boolean profileDisplayReleaseAttempted,retainedWatchdogHoldPublished;
    private volatile String retainedRecheckOutcome="";
    private void recheckRetainedEmptyDisplay(){
        if(config.publicOwnGroupScope==null||publicProfileHistory==null||!publicAdmissionRetired.get()
                ||!closing.get()||serve||createInFlight||effectInFlight||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished
                ||profileDisplayReleaseAttempted||!publicSurfaceRetirement.originalDetachCompleted()
                ||!retainedRecheckStarted.compareAndSet(false,true))return;
        if(!capturedRetainedSnapshot()){retainedRecheckOutcome="ORIGINAL_SNAPSHOT_ACK_UNAVAILABLE";return;}
        final long deadline=SystemClock.elapsedRealtime()+10000;
        retainedReadDeadline.set(deadline);
        try{
            synchronized(dispatchGate){
                final ProfileOwnedTask tasks=profileOwnedTask;final VirtualDisplay exact=virtual;
                if(tasks==null||exact==null||exact!=publicCreateReturnedHandle||profileDisplayReleaseAttempted
                        ||createInFlight||effectInFlight||!publicOwnGroupFramework.hasFrozenIdentity())
                    throw new IOException("PROFILE_RETAINED_ORIGINAL_HANDLE_MISSING");
                tasks.closeRetainedEmptyDisplay(deadline,new ProfileOwnedTask.RetiredDisplay(){
                    private PublicProfileRecentHistory.Snapshot first;
                    private long initial;
                    public void requireState(boolean before)throws Exception{
                        if(SystemClock.elapsedRealtime()>=deadline||exact!=virtual||exact!=publicCreateReturnedHandle)
                            throw new IOException("PROFILE_RETAINED_ORIGINAL_HANDLE_CHANGED");
                        if(before)publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                        else if(!publicOwnedDisplayAbsent())throw new IOException("PROFILE_RETAINED_DISPLAY_STILL_PRESENT");
                        long began=SystemClock.elapsedRealtime();String raw=BackgroundTaskOrganizer.profileRecents(()->deadline);
                        ProfileTaskPolicy.Snapshot current=BackgroundTaskOrganizer.profileSnapshot(activityTasks);
                        if(publicProfileHistory.currentUnassignedHistory()){
                            recheckProfile(false,deadline);
                            current=current.withResolvedActivity(config.profileTarget,profileReadback.activity);
                        }
                        PublicProfileRecentHistory.Snapshot actual=publicProfileHistory.currentPreservedOrAbsent(
                                raw,config.profileTarget,current,began,deadline,SystemClock::elapsedRealtime);
                        long now=SystemClock.elapsedRealtime();
                        if(first==null){first=actual;initial=now;}else first.requireSame(actual,(now-initial)/1000+2);
                    }
                    public void awaitAbsent()throws Exception{
                        while(!publicOwnedDisplayAbsent()){
                            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("PROFILE_RETAINED_DISPLAY_STILL_PRESENT");
                            Thread.sleep(25);
                        }
                    }
                    public void releaseOriginalHandle()throws Exception{
                        if(profileDisplayReleaseAttempted||exact!=virtual||exact!=publicCreateReturnedHandle
                                ||createInFlight||effectInFlight||SystemClock.elapsedRealtime()>=deadline)
                            throw new IOException("PROFILE_RETAINED_RELEASE_ALREADY_ATTEMPTED");
                        profileDisplayReleaseAttempted=true;exact.release();
                        if(surfaceReader!=null)surfaceReader.close();
                        if(displayThread!=null)displayThread.quitSafely();
                    }
                });
                profileCustody.retainedObservedAbsent(tasks);refreshProfileTaskEvidence();
                retainedRecheckOutcome="RELEASED_AFTER_ORIGINAL_UNKNOWN";state=releasedState();printTerminal();
            }
        }catch(Throwable refusal){retainedRecheckOutcome=code(refusal);}
        finally{retainedReadDeadline.remove();}
    }
    private boolean capturedRetainedSnapshot(){
        byte[] expected=PublicOwnGroupPolicy.retainedSnapshotAcknowledgement(config.publicOwnGroupScope);
        byte[] actual=new byte[expected.length];long until=SystemClock.elapsedRealtime()+6000;
        try{
            // One reader, bounded wait, the original ProcessBuilder pipe only. No socket
            // is reopened and neither a serialized task id nor the pipe grants ownership.
            while(SystemClock.elapsedRealtime()<until){
                int count=System.in.available();if(count>actual.length)return false;
                if(count==actual.length){
                    new java.io.DataInputStream(System.in).readFully(actual);
                    return SystemClock.elapsedRealtime()<until&&java.util.Arrays.equals(expected,actual);
                }
                Thread.sleep(20);
            }
        }catch(Exception unavailable){return false;}
        return false;
    }
    private void holdProfileCustody(){
        // Retaining the live binder owner is intentional. DESTROY_CONTENT_ON_REMOVAL remains
        // enabled; removing that flag would allow main-display migration instead. Unexpected
        // SIGKILL, OS process death or power loss is still UNKNOWN, never a cleanup proof.
        while(config.profileTarget!=null&&profileCustody.retain()){
            if(config.retainedCleanupTokenSha256==null)recheckRetainedEmptyDisplay();
            else startRetainedCleanupServer();
            try{Thread.sleep(250);}catch(InterruptedException ignored){}
        }
    }
    private boolean generalRetiredOwnerReady(){
        return RetainedProfileCleanupAttempt.retiredOwnerReady(config.generalAppLease,config.retainedCleanupTokenSha256!=null,
                config.publicOwnGroupScope!=null,config.profileTarget!=null,publicAdmissionRetired.get(),
                closing.get(),serve,createInFlight,effectInFlight,cleanupDone.getCount()==0,
                publicSurfaceRetirement.originalDetachCompleted(),profileCustody.retain(),profileOwnedTask!=null,
                virtual!=null&&virtual==publicCreateReturnedHandle,
                publicOwnGroupFramework!=null&&publicOwnGroupFramework.hasFrozenIdentity(),
                generalProfileLaunchAttempted,contactsReadOnlyGroup!=null);
    }
    /** Only the exact retired Contacts owner may confirm a previously
     * entered display release. It grants no replay and no business admission. */
    private boolean contactsReleasedRetainedReady(){
        final ContactsReadOnlyGroup original=contactsReadOnlyGroup;
        return !config.generalAppLease&&config.protocolVersion()==BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                &&config.retainedCleanupTokenSha256!=null&&config.publicOwnGroupScope!=null&&config.profileTarget!=null
                &&contactsReadOnlyPlan!=null&&profileOwnedTask==null&&original!=null&&original.display==displayId
                &&original.plan.sha256.equals(contactsReadOnlyPlan.sha256)&&original.plan.selected.same(config.profileTarget)
                &&original.releasedRetainedReady()&&profileDisplayReleaseAttempted
                &&publicAdmissionRetired.get()&&closing.get()&&!serve&&!createInFlight&&!effectInFlight
                &&cleanupDone.getCount()==0&&retainedWatchdogHoldPublished
                &&publicSurfaceRetirement.originalDetachCompleted()&&profileCustody.unknownRetained()
                &&virtual!=null&&virtual==publicCreateReturnedHandle
                &&publicOwnGroupFramework!=null&&publicOwnGroupFramework.hasFrozenIdentity();
    }
    /** A distinct retired-state endpoint. It never sets serve, clears closing,
     * reopens the business socket, resets expiry, or prints another old terminal. */
    private void startRetainedCleanupServer(){
        // The original postlaunch gate is unchanged. Separate cleanup-only
        // owners may confirm absence without repeating an earlier VD release.
        if(!generalUnlaunchedRetainedReady()&&!generalRetiredOwnerReady()&&!contactsReleasedRetainedReady()){
        if(config.retainedCleanupTokenSha256==null||config.publicOwnGroupScope==null||config.profileTarget==null
                ||!publicAdmissionRetired.get()||!closing.get()||serve||createInFlight||effectInFlight
                ||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished||(profileDisplayReleaseAttempted&&!config.generalAppLease)
                ||!publicSurfaceRetirement.originalDetachCompleted()||!profileCustody.retain())return;
        }
        if(!retainedCleanupServerStarted.compareAndSet(false,true))return;
        Thread thread=new Thread(()->{
            try(LocalServerSocket cleanupServer=new LocalServerSocket(BrokerProtocol.retainedCleanupSocket(config.generation))){
                while(profileCustody.retain()&&!retainedEmptyDisplayAttempt.claimed()){
                    LocalSocket accepted=cleanupServer.accept();
                    try(LocalSocket peer=accepted){
                        android.net.Credentials credentials=peer.getPeerCredentials();
                        if(credentials==null||credentials.getUid()!=config.ownerUid)continue;
                        peer.setSoTimeout((int)SOCKET_MS);
                        byte[] requestBytes=BrokerProtocol.readFrame(peer.getInputStream());
                        if(retainedCleanupAttempt.claimed()){
                            serveRetainedEmptyDisplay(peer,credentials.getUid(),requestBytes);continue;
                        }
                        BrokerProtocol.RetainedCleanupRequest request;
                        BrokerProtocol.RetiredOwnerCleanupRequest retiredOwner=null;
                        try{
                            try{retiredOwner=BrokerProtocol.RetiredOwnerCleanupRequest.parse(requestBytes);}
                            catch(BrokerProtocol.Refusal otherDomain){/* The unchanged legacy parser must accept it separately. */}
                            if(retiredOwner!=null){
                                synchronized(dispatchGate){
                                    if(!generalRetiredOwnerReady())throw new IOException("RETIRED_OWNER_CUSTODY_NOT_READY");
                                    retainedCleanupAttempt.claimRetiredOwner(retiredOwner,credentials.getUid());
                                }
                                request=retiredOwner.original;
                            }else{
                                request=BrokerProtocol.RetainedCleanupRequest.parse(requestBytes);
                                retainedCleanupAttempt.claim(request,credentials.getUid());
                            }
                        }catch(Exception invalid){continue;}
                        final LocalSocket exactPeer=peer;final long deadline=request.deadline;final AtomicBoolean replyDone=new AtomicBoolean();
                        Thread closer=new Thread(()->{
                            while(SystemClock.elapsedRealtime()<deadline&&!replyDone.get()){
                                try{Thread.sleep(Math.min(50,Math.max(1,deadline-SystemClock.elapsedRealtime())));}
                                catch(InterruptedException ignored){}
                            }
                            if(!replyDone.get())try{exactPeer.close();}catch(IOException ignored){}
                        },"HeptaRetainedCleanupReplyDeadline");closer.setDaemon(true);closer.start();
                        ProfileOwnedTask original=profileOwnedTask;
                        final ContactsReadOnlyGroup originalContacts=contactsReadOnlyGroup;
                        // This separate interval can archive late normal-worker observations.
                        // It never rewrites the already captured two-line original broker output.
                        final boolean generalUnlaunched=generalRetainedAbsence!=null&&!generalProfileLaunchAttempted
                                &&profileOwnedTask==null&&profilePlatform==null;
                        final boolean unlaunchedDisplay=generalUnlaunched&&generalUnlaunchedDisplayCleanup!=null
                                &&virtual!=null&&virtual==publicCreateReturnedHandle&&!profileDisplayReleaseAttempted;
                        final boolean partialPrepare=!generalUnlaunched&&generalPartialPrepareRetainedCandidate();
                        JSONObject priorDiagnostic=generalUnlaunched||partialPrepare||originalContacts!=null?null:retainedProfileLateDiagnostic();
                        try{
                            if(retiredOwner!=null)retainedCleanupAttempt.run(this::cleanupRetiredGeneralOwner);
                            else if(unlaunchedDisplay)retainedCleanupAttempt.runUnlaunched(generalUnlaunchedDisplayCleanup,this::cleanupGeneralUnlaunchedDisplay);
                            else if(generalUnlaunched)retainedCleanupAttempt.runGeneral(this::confirmGeneralUnlaunchedAbsence);
                            else if(partialPrepare)retainedCleanupAttempt.runPartialPrepare(this::cleanupRetainedPartialPrepare);
                            else if(originalContacts!=null)retainedCleanupAttempt.runContacts(originalContacts,this::cleanupRetainedContacts);
                            else retainedCleanupAttempt.run(this::cleanupRetainedProfile);
                        }catch(Throwable refused){/* The independent reply records failure. No second attempt. */}
                        try{
                            long remaining=deadline-SystemClock.elapsedRealtime();
                            if(remaining<=0)throw new IOException("RETAINED_CLEANUP_REPLY_DEADLINE");
                            peer.setSoTimeout((int)Math.min(SOCKET_MS,remaining));
                            JSONObject evidence=new JSONObject(retainedCleanupAttempt.evidence());
                            BrokerProtocol.writeFrame(peer.getOutputStream(),generalUnlaunched||partialPrepare||retiredOwner!=null||originalContacts!=null
                                    ?evidence.toString().getBytes(StandardCharsets.UTF_8):retainedCleanupReply(evidence,priorDiagnostic));
                        }finally{
                            // Flush/close precedes custody exit, so main's original
                            // exit(70) cannot kill an otherwise complete reply.
                            try{peer.close();}catch(IOException ignored){}
                            replyDone.set(true);
                            ProfileOwnedTask.RetainedCleanupProof proof=retainedCleanupAttempt.completedProof();
                            if(proof!=null)profileCustody.retainedCleanupObservedAbsent(original,proof);
                            ContactsReadOnlyGroup.RetainedCleanupProof contactsProof=retainedCleanupAttempt.completedContactsProof();
                            if(contactsProof!=null)profileCustody.retainedContactsObservedAbsent(originalContacts,contactsProof);
                            GeneralAppRetainedAbsence.Proof generalProof=retainedCleanupAttempt.completedGeneralProof();
                            if(generalProof!=null)profileCustody.retainedGeneralObservedAbsent(generalRetainedAbsence,generalProof);
                            GeneralAppUnlaunchedDisplayCleanup.Proof unlaunchedProof=retainedCleanupAttempt.completedUnlaunchedProof();
                            if(unlaunchedProof!=null)profileCustody.retainedUnlaunchedDisplayObservedAbsent(generalUnlaunchedDisplayCleanup,unlaunchedProof);
                            ProfileOwnedTask.PartialPrepareProof partialProof=retainedCleanupAttempt.completedPartialPrepareProof();
                            if(partialProof!=null)profileCustody.retainedPartialPrepareObservedAbsent(original,partialProof);
                        }
                    }catch(Exception refused){/* Keep the original unknown state and original handles. */}
                }
            }catch(Exception unavailable){/* No fallback socket, no loss of live custody. */}
        },"HeptaRetainedCleanupOnly");thread.setDaemon(true);thread.start();
    }
    /** Distinct effectful cleanup of a never-launched General lease. No old
     * history baseline or business result is advanced by this interval. */
    private GeneralAppUnlaunchedDisplayCleanup.State generalUnlaunchedCleanupState(){
        return new GeneralAppUnlaunchedDisplayCleanup.State(generalUnlaunchedState(),
                retainedWatchdogHoldPublished,publicSurfaceRetirement.originalDetachCompleted(),
                publicOwnGroupFramework!=null&&publicOwnGroupFramework.hasFrozenIdentity(),
                virtual!=null&&virtual==publicCreateReturnedHandle);
    }
    private GeneralAppUnlaunchedDisplayCleanup.Proof cleanupGeneralUnlaunchedDisplay(
            final BrokerProtocol.RetainedCleanupRequest request)throws Exception{
        if(generalUnlaunchedDisplayCleanup==null)throw new IOException("UNLAUNCHED_CLEANUP_DOMAIN_REQUIRED");
        retainedReadDeadline.set(request.deadline);
        try{
            synchronized(dispatchGate){
                final VirtualDisplay exact=virtual;
                final PublicOwnGroupFramework framework=publicOwnGroupFramework;
                final PublicProfileRecentHistory.Baseline originalHistory=publicProfileHistory;
                final int originalDisplay=displayId;final String originalName=displayName;
                final PublicProfileRecentHistory.Snapshot[] histories=new PublicProfileRecentHistory.Snapshot[4];
                final int[] observed={0};
                return generalUnlaunchedDisplayCleanup.cleanup(request,new GeneralAppUnlaunchedDisplayCleanup.Probe(){
                    public GeneralAppUnlaunchedDisplayCleanup.State state()throws Exception{
                        if(exact==null||exact!=virtual||exact!=publicCreateReturnedHandle
                                ||framework==null||framework!=publicOwnGroupFramework
                                ||originalHistory==null||originalHistory!=publicProfileHistory
                                ||displayId!=originalDisplay||!originalName.equals(displayName))
                            throw new IOException("UNLAUNCHED_CLEANUP_ORIGINAL_OBJECT_CHANGED");
                        return generalUnlaunchedCleanupState();
                    }
                    public String originalHistorySha256()throws Exception{
                        return ProfileIdentity.sha(PublicProfileBusinessAbsenceRecovery.canonical(
                                new JSONObject(originalHistory.evidence())));
                    }
                    public JSONObject sample(long deadline,boolean after)throws Exception{
                        if(observed[0]>=histories.length||after!=(observed[0]>=2))
                            throw new IOException("UNLAUNCHED_CLEANUP_SAMPLE_REPLAY");
                        JSONObject out=generalUnlaunchedCleanupSample(deadline,histories,observed[0],after);
                        observed[0]++;return out;
                    }
                    public void requireCurrentHistoryPair(int first,int last,long age)throws Exception{
                        if(first!=0||last<1||last>=observed[0]||histories[first]==null||histories[last]==null)
                            throw new IOException("UNLAUNCHED_CLEANUP_CURRENT_HISTORY_PAIR");
                        PublicProfileRecentHistory.Baseline.requireUnlaunchedCurrentPair(histories[first],histories[last],age);
                    }
                    public void releaseOriginalHandle(long sampleStarted,long deadline,
                            GeneralAppUnlaunchedDisplayCleanup.ApiEntry entry)throws Exception{
                        if(deadline!=request.deadline||entry==null)throw new IOException("UNLAUNCHED_CLEANUP_RELEASE_CONTEXT");
                        state().require(false,false);framework.requireRetiredDestroyHandle(originalDisplay,originalName);
                        state().require(false,false);
                        long now=SystemClock.elapsedRealtime();
                        if(now<sampleStarted||now-sampleStarted>=1500||now>=deadline)
                            throw new IOException("UNLAUNCHED_CLEANUP_FINAL_CENSUS_STALE");
                        entry.beforeCall();
                        profileDisplayReleaseAttempted=true;exact.release();entry.returned();
                        if(surfaceReader!=null)surfaceReader.close();
                        if(displayThread!=null)displayThread.quitSafely();
                    }
                    public void sealAfterCurrentDisplayAbsence(long deadline)throws Exception{
                        while(true){
                            state().require(profileDisplayReleaseAttempted,false);
                            JSONObject census=generalUnlaunchedCleanupDisplayCensus(deadline);
                            if(!census.getBoolean("present"))break;
                            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_STILL_PRESENT");
                            Thread.sleep(20);
                        }
                        state().require(profileDisplayReleaseAttempted,false);
                        publicSurfaceRetirement.sealGeneralAbsence();
                        state().require(profileDisplayReleaseAttempted,true);
                    }
                    public void pause()throws Exception{Thread.sleep(20);}
                });
            }
        }finally{retainedReadDeadline.remove();}
    }
    /** Current complete reads, joined within one original 1500 ms interval.
     * The failed original history is not used as current absence evidence. */
    private JSONObject generalUnlaunchedCleanupSample(long deadline,PublicProfileRecentHistory.Snapshot[] histories,
            int index,boolean after)throws Exception{
        final long began=SystemClock.elapsedRealtime(),until=Math.min(deadline,began+1500);
        if(profilePackages==null||activityTasks==null||windowManager==null||displays==null||began>=deadline)
            throw new IOException("UNLAUNCHED_CLEANUP_PLATFORM_UNAVAILABLE");
        publicOwnGroupFramework.requireRetiredPhysicalDevices();
        ProfilePackages.Readback installed=profilePackages.readBound(config.profileTarget,true,until);
        if(!config.profileTarget.same(installed.target))throw new IOException("UNLAUNCHED_CLEANUP_INSTALLATION_CHANGED");
        ProfileTaskPolicy.Snapshot live=ProfileTaskPlatform.targetSnapshot(activityTasks,config.profileTarget,()->until);
        requireUnlaunchedCleanupEmpty(live);
        long historyBegan=SystemClock.elapsedRealtime();
        String raw=BackgroundTaskOrganizer.profileRecents(()->until);
        PublicProfileRecentHistory.Snapshot current=PublicProfileRecentHistory.currentAbsence(
                raw,config.profileTarget,live,historyBegan,until,SystemClock::elapsedRealtime);
        JSONObject display=generalUnlaunchedCleanupDisplayCensus(until);
        if(after&&display.getBoolean("present"))throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_STILL_PRESENT");
        GeneralAppPhysicalObservation physical=PublicOwnGroupPhysicalReader.readGeneralAppRecoveryObservation(
                windowManager,displays,config.profileTarget,()->until);
        ProfileTaskPolicy.Snapshot ending=ProfileTaskPlatform.targetSnapshot(activityTasks,config.profileTarget,()->until);
        requireUnlaunchedCleanupEmpty(ending);
        String firstLive=new org.json.JSONArray(live.excludingRoot(-1)).toString();
        String lastLive=new org.json.JSONArray(ending.excludingRoot(-1)).toString();
        if(!firstLive.equals(lastLive))throw new IOException("UNLAUNCHED_CLEANUP_LIVE_CENSUS_CHANGED_DURING_READ");
        ProfilePackages.Readback installedAfter=profilePackages.readBound(config.profileTarget,true,until);
        if(!installed.target.same(installedAfter.target)||!config.profileTarget.same(installedAfter.target))
            throw new IOException("UNLAUNCHED_CLEANUP_INSTALLATION_CHANGED");
        publicOwnGroupFramework.requireRetiredPhysicalDevices();
        java.util.Map<Integer,String> devices=physical.deviceIdentities();
        long ended=SystemClock.elapsedRealtime();
        if(ended<began||ended>=until)throw new IOException("UNLAUNCHED_CLEANUP_SAMPLE_STALE");
        histories[index]=current;
        return new JSONObject().put("started_elapsed_ms",began).put("finished_elapsed_ms",ended).put("complete",true)
                .put("target_sha256",installedAfter.target.sha256).put("target_user_id",installedAfter.target.profile.userId)
                .put("target_full_uid",installedAfter.target.fullUid).put("display_id",displayId)
                .put("installation_before_after_same",true).put("target_tasks_absent",true).put("target_recents_absent",true)
                .put("recorded_display_empty",true).put("physical_target_windows_absent",true)
                .put("live_root_count",live.roots.size()).put("live_leaf_count",live.leaves.size())
                .put("live_sha256",ProfileIdentity.sha(firstLive)).put("outside_live_sha256",ProfileIdentity.sha(firstLive))
                .put("recents_sha256",ProfileIdentity.sha(raw)).put("current_history_validated",true)
                .put("display_count",display.get("count")).put("display_sha256",display.get("sha256"))
                .put("outside_display_sha256",display.get("outside_sha256")).put("include_disabled_displays",true)
                .put("original_display_present",display.get("present"))
                .put("original_display_identity_sha256",display.get("identity_sha256"))
                .put("physical",new JSONObject().put("0",devices.get(0)).put("1",devices.get(1)))
                .put("physical_observation",physical.evidence());
    }
    private void requireUnlaunchedCleanupEmpty(ProfileTaskPolicy.Snapshot current)throws Exception{
        current.requireDedicatedEmpty(config.profileTarget);
        for(ProfileTaskPolicy.Root row:current.roots)if(row.display==displayId)
            throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_ROOT_PRESENT");
        for(ProfileTaskPolicy.Leaf row:current.leaves.values())if(row.display==displayId)
            throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_LEAF_PRESENT");
    }
    /** Direct include-disabled census. Only an observed original handle may be
     * present; no numeric display id is ever converted into release authority. */
    private JSONObject generalUnlaunchedCleanupDisplayCensus(long deadline)throws Exception{
        if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_DEADLINE");
        Object binder=Class.forName("android.os.ServiceManager").getMethod("getService",String.class).invoke(null,"display");
        if(!(binder instanceof IBinder))throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_SERVICE");
        Class<?> api=Class.forName("android.hardware.display.IDisplayManager"),info=Class.forName("android.view.DisplayInfo");
        Object service=Class.forName("android.hardware.display.IDisplayManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,binder);
        Method ids=api.getMethod("getDisplayIds",boolean.class),get=api.getMethod("getDisplayInfo",int.class);
        Object all=ids.invoke(service,true);
        if(!(all instanceof int[]))throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_CENSUS");
        int[] values=(int[])all;
        if(values.length<2||values.length>256)throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_BOUND");
        java.util.Map<Integer,String> rows=new java.util.TreeMap<Integer,String>(),outside=new java.util.TreeMap<Integer,String>();
        java.util.Set<String> uniqueIds=new java.util.HashSet<String>();
        String owned=null;
        for(int id:values){
            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_DEADLINE");
            Object d=get.invoke(service,id);
            if(id<0||!info.isInstance(d)||info.getField("displayId").getInt(d)!=id)
                throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_UNKNOWN");
            String name=(String)info.getField("name").get(d),unique=(String)info.getField("uniqueId").get(d);
            int type=info.getField("type").getInt(d),group=info.getField("displayGroupId").getInt(d);
            Object owner=info.getField("ownerPackageName").get(d);
            if(name==null||unique==null||name.isEmpty()||unique.isEmpty()||name.length()>512||unique.length()>1024
                    ||!uniqueIds.add(unique)||group<0||type!=(id==0||id==1?1:5)||(owner!=null&&!(owner instanceof String)))
                throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_IDENTITY");
            String row=new JSONObject().put("id",id).put("name",name).put("unique_id",unique).put("type",type)
                    .put("group",group).put("flags",info.getField("flags").getInt(d))
                    .put("owner_uid",info.getField("ownerUid").getInt(d))
                    .put("owner_package",owner==null?JSONObject.NULL:owner)
                    .put("remove_mode",info.getField("removeMode").getInt(d)).toString();
            if(rows.put(id,row)!=null)throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_DUPLICATE");
            if(id==displayId||displayName.equals(name)){
                if(id!=displayId||!displayName.equals(name)||owned!=null)
                    throw new IOException("UNLAUNCHED_CLEANUP_ORIGINAL_DISPLAY_REBOUND");
                publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);owned=row;
            }else outside.put(id,row);
        }
        Object end=ids.invoke(service,true);
        if(!rows.containsKey(0)||!rows.containsKey(1)||!(end instanceof int[])
                ||!java.util.Arrays.equals(values,(int[])end)||SystemClock.elapsedRealtime()>=deadline)
            throw new IOException("UNLAUNCHED_CLEANUP_DISPLAY_CENSUS_CHANGED");
        publicOwnGroupFramework.requireRetiredPhysicalDevices();
        return new JSONObject().put("count",rows.size()).put("sha256",ProfileIdentity.sha(rows.toString()))
                .put("outside_sha256",ProfileIdentity.sha(outside.toString())).put("present",owned!=null)
                .put("identity_sha256",owned==null?JSONObject.NULL:ProfileIdentity.sha(owned));
    }

    private GeneralAppRetainedAbsence.State generalUnlaunchedState(){
        return new GeneralAppRetainedAbsence.State(publicAdmissionRetired.get(),closing.get(),serve,createInFlight,
                effectInFlight,cleanupStarted.get()&&cleanupDone.getCount()==0,profileOwnedTask==null,
                !generalProfileLaunchAttempted,profilePlatform==null&&!profilePreparing&&!profileRequestDispatched,
                "CLEANUP_UNKNOWN".equals(state)&&profileCustody.unknownRetained(),virtual==publicCreateReturnedHandle,
                publicSurfaceRetirement.generalAbsenceMaySeal(),publicSurfaceRetirement.generalAbsenceSealed(),
                publicProfileHistory!=null,displayId,profileDisplayReleaseAttempted);
    }
    private boolean generalUnlaunchedRetainedReady(){
        if(generalRetainedAbsence==null)return false;
        try{generalUnlaunchedState().require(false);return true;}catch(IOException notReady){return false;}
    }
    private GeneralAppRetainedAbsence.Proof confirmGeneralUnlaunchedAbsence(
            final BrokerProtocol.RetainedCleanupRequest request)throws Exception{
        if(generalRetainedAbsence==null)throw new IOException("GENERAL_ABSENCE_DOMAIN_REQUIRED");
        retainedReadDeadline.set(request.deadline);
        try{
            synchronized(dispatchGate){
                final PublicProfileRecentHistory.Baseline originalHistory=publicProfileHistory;
                final PublicProfileRecentHistory.Snapshot[] histories=new PublicProfileRecentHistory.Snapshot[2];
                final int[] observed={0};
                return generalRetainedAbsence.observe(request,new GeneralAppRetainedAbsence.Probe(){
                    public GeneralAppRetainedAbsence.State state()throws Exception{
                        if(originalHistory==null||originalHistory!=publicProfileHistory)
                            throw new IOException("GENERAL_ABSENCE_HISTORY_OWNER_CHANGED");
                        return generalUnlaunchedState();
                    }
                    public String originalHistorySha256()throws Exception{
                        return ProfileIdentity.sha(PublicProfileBusinessAbsenceRecovery.canonical(
                                new JSONObject(originalHistory.evidence())));
                    }
                    public void sealAfterDisplayAbsence(long deadline)throws Exception{
                        state().require(false);
                        // No handle is released. Full current display absence
                        // precedes a seal on this original detach object.
                        generalUnlaunchedDisplayAbsence(deadline);
                        state().require(false);
                        publicSurfaceRetirement.sealGeneralAbsence();
                        state().require(true);
                    }
                    public JSONObject sample(long deadline)throws Exception{
                        state().require(true);
                        if(observed[0]>=histories.length)throw new IOException("GENERAL_ABSENCE_SAMPLE_REPLAY");
                        JSONObject result=generalUnlaunchedSample(deadline,originalHistory,histories,observed[0]);
                        observed[0]++;state().require(true);return result;
                    }
                    public void requireSameHistory()throws Exception{
                        if(observed[0]!=2||histories[0]==null||histories[1]==null)
                            throw new IOException("GENERAL_ABSENCE_HISTORY_PAIR_MISSING");
                        PublicProfileRecentHistory.Baseline.requireUnlaunchedCurrentPair(histories[0],histories[1],
                                (SystemClock.elapsedRealtime()-request.started)/1000+2);
                    }
                    public void pause()throws Exception{Thread.sleep(20);}
                });
            }
        }finally{retainedReadDeadline.remove();}
    }
    /** Actual Android reads; original journal/expected hashes never supply observations. */
    private JSONObject generalUnlaunchedSample(long deadline,PublicProfileRecentHistory.Baseline original,
            PublicProfileRecentHistory.Snapshot[] histories,int index)throws Exception{
        final long began=SystemClock.elapsedRealtime(),until=Math.min(deadline,began+1500);
        if(profilePackages==null||activityTasks==null||windowManager==null||displays==null||began>=deadline)
            throw new IOException("GENERAL_ABSENCE_PLATFORM_UNAVAILABLE");
        ProfilePackages.Readback installed=profilePackages.readBound(config.profileTarget,true,until);
        if(!config.profileTarget.same(installed.target))throw new IOException("GENERAL_ABSENCE_INSTALLATION_CHANGED");
        ProfileTaskPolicy.Snapshot live=ProfileTaskPlatform.targetSnapshot(activityTasks,config.profileTarget,()->until);
        live.requireDedicatedEmpty(config.profileTarget);
        for(ProfileTaskPolicy.Root row:live.roots)if(row.display==displayId)
            throw new IOException("GENERAL_ABSENCE_OLD_DISPLAY_TASK_PRESENT");
        for(ProfileTaskPolicy.Leaf row:live.leaves.values())if(row.display==displayId)
            throw new IOException("GENERAL_ABSENCE_OLD_DISPLAY_TASK_PRESENT");
        long historyBegan=SystemClock.elapsedRealtime();
        String raw=BackgroundTaskOrganizer.profileRecents(()->until);
        PublicProfileRecentHistory.Snapshot current=PublicProfileRecentHistory.currentAbsence(
                raw,config.profileTarget,live,historyBegan,until,SystemClock::elapsedRealtime);
        original.requireUnlaunchedRetiredAbsence(current,config.profileTarget,SystemClock.elapsedRealtime());
        JSONObject display=generalUnlaunchedDisplayAbsence(until);
        java.util.Map<Integer,String> physical=PublicOwnGroupPhysicalReader.readGeneralAppAbsence(
                windowManager,displays,config.profileTarget,()->until);
        ProfilePackages.Readback installedAfter=profilePackages.readBound(config.profileTarget,true,until);
        if(!installed.target.same(installedAfter.target)||!config.profileTarget.same(installedAfter.target))
            throw new IOException("GENERAL_ABSENCE_INSTALLATION_CHANGED");
        java.util.TreeMap<Integer,String> roots=new java.util.TreeMap<Integer,String>(),leaves=new java.util.TreeMap<Integer,String>();
        for(ProfileTaskPolicy.Root row:live.roots)roots.put(row.id,row.id+":"+row.display+":"+row.user+":"+row.activities+":"+row.visible+":"+row.base+":"+row.top);
        for(ProfileTaskPolicy.Leaf row:live.leaves.values())leaves.put(row.id,row.id+":"+row.parent+":"+row.display+":"+row.user+":"+row.name);
        StringBuilder canonical=new StringBuilder("roots\n");
        for(String row:roots.values())canonical.append(row).append('\n');canonical.append("leaves\n");
        for(String row:leaves.values())canonical.append(row).append('\n');
        JSONObject devices=new JSONObject().put("0",physical.get(0)).put("1",physical.get(1));
        long ended=SystemClock.elapsedRealtime();
        if(ended<began||ended>=until)throw new IOException("GENERAL_ABSENCE_SAMPLE_STALE");
        histories[index]=current;
        return new JSONObject().put("started_elapsed_ms",began).put("finished_elapsed_ms",ended)
                .put("complete",true).put("target_sha256",installedAfter.target.sha256)
                .put("target_user_id",installedAfter.target.profile.userId).put("target_full_uid",installedAfter.target.fullUid)
                .put("installation_before_after_same",true).put("live_root_count",roots.size()).put("live_leaf_count",leaves.size())
                .put("live_sha256",ProfileIdentity.sha(canonical.toString())).put("target_tasks_absent",true)
                .put("recents_sha256",ProfileIdentity.sha(raw)).put("target_recents_absent",true)
                .put("original_history_preserved",true).put("display_count",display.get("count"))
                .put("display_sha256",display.get("sha256")).put("include_disabled_displays",true)
                .put("exact_display_name_absent",true).put("recorded_display_id_absent",true)
                .put("physical_target_windows_absent",true).put("physical",devices);
    }
    /** Complete include-disabled census, matching the independent General checker. */
    private JSONObject generalUnlaunchedDisplayAbsence(long deadline)throws Exception{
        if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("GENERAL_ABSENCE_DISPLAY_DEADLINE");
        Object binder=Class.forName("android.os.ServiceManager").getMethod("getService",String.class).invoke(null,"display");
        if(!(binder instanceof IBinder))throw new IOException("GENERAL_ABSENCE_DISPLAY_SERVICE");
        Class<?> api=Class.forName("android.hardware.display.IDisplayManager"),info=Class.forName("android.view.DisplayInfo");
        Object service=Class.forName("android.hardware.display.IDisplayManager$Stub").getMethod("asInterface",IBinder.class).invoke(null,binder);
        Method ids=api.getMethod("getDisplayIds",boolean.class),get=api.getMethod("getDisplayInfo",int.class);
        Object all=ids.invoke(service,true);
        if(!(all instanceof int[]))throw new IOException("GENERAL_ABSENCE_DISPLAY_CENSUS");
        int[] values=(int[])all;
        if(values.length<2||values.length>256)throw new IOException("GENERAL_ABSENCE_DISPLAY_BOUND");
        java.util.Map<Integer,String> rows=new java.util.TreeMap<Integer,String>();
        for(int id:values){
            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("GENERAL_ABSENCE_DISPLAY_DEADLINE");
            Object d=get.invoke(service,id);
            if(id<0||!info.isInstance(d)||info.getField("displayId").getInt(d)!=id)
                throw new IOException("GENERAL_ABSENCE_DISPLAY_UNKNOWN");
            String name=(String)info.getField("name").get(d),unique=(String)info.getField("uniqueId").get(d);
            if(id==displayId||displayName.equals(name))throw new IOException("GENERAL_ABSENCE_DISPLAY_PRESENT");
            if(name==null||unique==null||name.length()>512||unique.length()>1024
                    ||rows.put(id,id+":"+name+":"+unique)!=null)
                throw new IOException("GENERAL_ABSENCE_DISPLAY_IDENTITY");
        }
        if(!rows.containsKey(0)||!rows.containsKey(1)||!java.util.Arrays.equals(values,(int[])ids.invoke(service,true))
                ||SystemClock.elapsedRealtime()>=deadline)throw new IOException("GENERAL_ABSENCE_DISPLAY_CENSUS_CHANGED");
        return new JSONObject().put("count",rows.size()).put("sha256",ProfileIdentity.sha(rows.toString()));
    }



    /** An owned root returned during prepare, but no launch was dispatched.
     * profilePreparing is a historical initialization flag, not a worker/drain
     * signal; its value is preserved, while actual effects and cleanup drain
     * remain mandatory below. A null/lost-ack root has no new authority. */
    private boolean generalPartialPrepareRetainedCandidate(){
        ProfileOwnedTask original=profileOwnedTask;
        return config.generalAppLease&&generalProfileLaunchAttempted&&!profileRequestDispatched
                &&original!=null&&profilePlatform!=null&&original.partialPrepareRetainedEligible(profilePlatform);
    }
    private ProfileOwnedTask.PartialPrepareProof cleanupRetainedPartialPrepare(
            final BrokerProtocol.RetainedCleanupRequest request)throws Exception{
        retainedReadDeadline.set(request.deadline);
        try{
            synchronized(dispatchGate){
                if(!generalPartialPrepareRetainedCandidate())
                    throw new IOException("PARTIAL_PREPARE_ORIGINAL_CUSTODY_UNAVAILABLE");
                final ProfileOwnedTask original=profileOwnedTask;
                final ProfileTaskPlatform originalPlatform=profilePlatform;
                final VirtualDisplay exact=virtual;
                final PublicOwnGroupFramework framework=publicOwnGroupFramework;
                final int originalDisplay=displayId;final String originalName=displayName;
                final boolean originalPreparing=profilePreparing;
                final long deadline=request.deadline;
                ProfileOwnedTask.RetiredDisplay handle=new ProfileOwnedTask.RetiredDisplay(){
                    private java.util.Map<Integer,String> physical;
                    private boolean physicalChanged,releaseEntered;
                    private void requireOriginal(boolean before)throws Exception{
                        long now=SystemClock.elapsedRealtime();
                        if(now<request.started||now>=deadline||framework==null||framework!=publicOwnGroupFramework
                                ||displayId!=originalDisplay||originalName==null||!originalName.equals(displayName)
                                ||profilePreparing!=originalPreparing)
                            throw new IOException("PARTIAL_PREPARE_ORIGINAL_CUSTODY_CHANGED");
                        new GeneralAppPartialPrepareCleanup.State(config.generalAppLease,generalProfileLaunchAttempted,
                                profileRequestDispatched,publicAdmissionRetired.get(),closing.get(),serve,
                                createInFlight,effectInFlight,cleanupStarted.get(),cleanupDone.getCount()==0,
                                retainedWatchdogHoldPublished,"CLEANUP_UNKNOWN".equals(state)&&profileCustody.unknownRetained(),
                                publicSurfaceRetirement.originalDetachCompleted(),framework.hasFrozenIdentity(),
                                original==profileOwnedTask,originalPlatform==profilePlatform,
                                exact!=null&&exact==virtual&&exact==publicCreateReturnedHandle,
                                profileDisplayReleaseAttempted,displayId).require(before);
                    }
                    public boolean physicalPresentationChanged(){return physicalChanged;}
                    public void beginFreshSample(long began,long sampleDeadline)throws Exception{
                        long now=SystemClock.elapsedRealtime();
                        if(now<began||now>=sampleDeadline||sampleDeadline>deadline||sampleDeadline-began>1500)
                            throw new IOException("PARTIAL_PREPARE_SAMPLE_DEADLINE");
                        requireOriginal(!releaseEntered);original.requirePartialPrepareRetainedOwner(originalPlatform);
                        retainedReadDeadline.set(sampleDeadline);
                    }
                    public void requireState(boolean before)throws Exception{
                        requireOriginal(before);original.requirePartialPrepareRetainedOwner(originalPlatform);
                        if(before)framework.requireRetiredDestroyHandle(originalDisplay,originalName);
                        else{
                            framework.requireRetiredPhysicalDevices();
                            if(!publicOwnedDisplayAbsent())throw new IOException("PARTIAL_PREPARE_DISPLAY_PRESENT");
                        }
                        final long readDeadline=Math.min(deadline,profileDeadline());
                        java.util.Map<Integer,String> current=PublicOwnGroupPhysicalReader.readGeneralAppAbsence(
                                windowManager,displays,config.profileTarget,()->readDeadline);
                        // Full fresh target exclusion and stable device identity
                        // remain required. A legitimate user presentation change
                        // between samples is only recorded, never a task effect.
                        if(physical!=null&&!physical.equals(current))physicalChanged=true;
                        physical=current;
                        requireOriginal(before);original.requirePartialPrepareRetainedOwner(originalPlatform);
                    }
                    public void releaseOriginalHandle()throws Exception{
                        throw new IOException("PARTIAL_PREPARE_CENSUS_START_REQUIRED");
                    }
                    public void releaseOriginalHandle(long observedStarted,long expectedDeadline)throws Exception{
                        requireOriginal(true);original.requirePartialPrepareRetainedOwner(originalPlatform);
                        if(expectedDeadline!=deadline)
                            throw new IOException("PARTIAL_PREPARE_RELEASE_DEADLINE_CHANGED");
                        framework.requireRetiredDestroyHandle(originalDisplay,originalName);
                        // This is after the last possibly blocking framework read
                        // and immediately before the only release call.
                        requireOriginal(true);original.requirePartialPrepareRetainedOwner(originalPlatform);
                        long now=SystemClock.elapsedRealtime();
                        if(now<observedStarted||now>=deadline||now-observedStarted>=1500)
                            throw new IOException("PARTIAL_PREPARE_CENSUS_STALE");
                        releaseEntered=true;profileDisplayReleaseAttempted=true;exact.release();
                        if(surfaceReader!=null)surfaceReader.close();
                        if(displayThread!=null)displayThread.quitSafely();
                    }
                    public void awaitAbsent()throws Exception{
                        while(true){
                            requireOriginal(false);
                            if(publicOwnedDisplayAbsent()){
                                requireOriginal(false);return;
                            }
                            Thread.sleep(20);
                        }
                    }
                };
                // Independent config authentication is repeated inside the same
                // original owner, before its once-only interval is claimed.
                return original.cleanupRetainedPartialPrepare(config,request,handle);
            }
        }finally{retainedReadDeadline.remove();}
    }

    /** Same held-task cleanup, admitted only after this original General owner has retired. */
    private ProfileOwnedTask.RetainedCleanupProof cleanupRetiredGeneralOwner(final long deadline)throws Exception{
        retainedReadDeadline.set(deadline);
        try{
            synchronized(dispatchGate){
                final ProfileOwnedTask original=profileOwnedTask;final VirtualDisplay exact=virtual;
                if(!generalRetiredOwnerReady()||original==null||exact==null||exact!=publicCreateReturnedHandle
                        ||SystemClock.elapsedRealtime()>=deadline)
                    throw new IOException("RETIRED_OWNER_ORIGINAL_CUSTODY_UNAVAILABLE");
                ProfileOwnedTask.RetiredDisplay handle=retainedDisplayHandle(original,exact,deadline);
                return profileDisplayReleaseAttempted?original.confirmRetainedReleased(deadline,handle):
                        original.cleanupRetained(deadline,handle);
            }
        }finally{retainedReadDeadline.remove();}
    }

    private ProfileOwnedTask.RetainedCleanupProof cleanupRetainedProfile(final long deadline)throws Exception{
        retainedReadDeadline.set(deadline);
        try{
            synchronized(dispatchGate){
                final ProfileOwnedTask original=profileOwnedTask;final VirtualDisplay exact=virtual;
                if(!publicAdmissionRetired.get()||!closing.get()||serve||createInFlight||effectInFlight
                        ||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished||!profileCustody.retain()
                        ||!publicSurfaceRetirement.originalDetachCompleted()||(profileDisplayReleaseAttempted&&!config.generalAppLease)
                        ||original==null||exact==null||exact!=publicCreateReturnedHandle||publicOwnGroupFramework==null
                        ||!publicOwnGroupFramework.hasFrozenIdentity()||SystemClock.elapsedRealtime()>=deadline)
                    throw new IOException("RETAINED_CLEANUP_ORIGINAL_CUSTODY_UNAVAILABLE");
                ProfileOwnedTask.RetiredDisplay handle=retainedDisplayHandle(original,exact,deadline);
                // A General normal cleanup may have released the handle before
                // its final proof became unknown. Never repeat that release.
                return profileDisplayReleaseAttempted?original.confirmRetainedReleased(deadline,handle):
                        original.cleanupRetained(deadline,handle);
            }
        }finally{retainedReadDeadline.remove();}
    }

    /** Contacts retains its original group, not a fabricated ProfileOwnedTask.
     * The old expiry/authentication, stopped state and one claim remain intact. */
    private ContactsReadOnlyGroup.RetainedCleanupProof cleanupRetainedContacts(
            final BrokerProtocol.RetainedCleanupRequest request)throws Exception{
        final long deadline=request.deadline;retainedReadDeadline.set(deadline);
        try{
            synchronized(dispatchGate){
                final ContactsReadOnlyGroup original=contactsReadOnlyGroup;final VirtualDisplay exact=virtual;
                if(config.generalAppLease||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                        ||config.publicOwnGroupScope==null||contactsReadOnlyPlan==null||profileOwnedTask!=null
                        ||original==null||!original.plan.sha256.equals(contactsReadOnlyPlan.sha256)
                        ||!publicAdmissionRetired.get()||!closing.get()||serve||createInFlight||effectInFlight
                        ||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished||!profileCustody.unknownRetained()
                        ||!publicSurfaceRetirement.originalDetachCompleted()
                        ||profileDisplayReleaseAttempted&&!contactsReleasedRetainedReady()
                        ||exact==null||exact!=publicCreateReturnedHandle||publicOwnGroupFramework==null
                        ||!publicOwnGroupFramework.hasFrozenIdentity()||SystemClock.elapsedRealtime()>=deadline)
                    throw new IOException("CONTACTS_RETAINED_ORIGINAL_CUSTODY_UNAVAILABLE");
                ContactsReadOnlyGroup.RetiredDisplay handle=retainedContactsDisplayHandle(original,exact,deadline);
                return profileDisplayReleaseAttempted?original.confirmRetainedReleased(config,request,handle):
                        original.cleanupRetained(config,request,handle);
            }
        }finally{retainedReadDeadline.remove();}
    }
    private ContactsReadOnlyGroup.RetiredDisplay retainedContactsDisplayHandle(final ContactsReadOnlyGroup original,
            final VirtualDisplay exact,final long deadline){
        return new ContactsReadOnlyGroup.RetiredDisplay(){
            private java.util.Map<Integer,String> physical;private boolean changed;
            public boolean physicalPresentationChanged(){return changed;}
            public void beginFreshSample(long began,long sampleDeadline)throws Exception{
                long now=SystemClock.elapsedRealtime();
                if(now<began||now>=sampleDeadline||sampleDeadline>deadline||sampleDeadline-began>1500)
                    throw new IOException("CONTACTS_RETAINED_SAMPLE_DEADLINE");
                retainedReadDeadline.set(sampleDeadline);
            }
            public void requireState(boolean before)throws Exception{
                if(SystemClock.elapsedRealtime()>=deadline||original!=contactsReadOnlyGroup||profileOwnedTask!=null
                        ||config.generalAppLease||config.protocolVersion()!=BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                        ||exact!=virtual||exact!=publicCreateReturnedHandle||!publicAdmissionRetired.get()||!closing.get()
                        ||serve||createInFlight||effectInFlight||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished
                        ||!publicSurfaceRetirement.originalDetachCompleted()||!profileCustody.unknownRetained())
                    throw new IOException("CONTACTS_RETAINED_OWNER_CHANGED");
                if(before)publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                else{
                    publicOwnGroupFramework.requireRetiredPhysicalDevices();
                    if(!publicOwnedDisplayAbsent())throw new IOException("CONTACTS_RETAINED_DISPLAY_PRESENT");
                }
                long until=Math.min(deadline,profileDeadline());profilePackages.requireContactsPlan(original.plan,false,until);
                java.util.Map<Integer,String> actual=PublicOwnGroupPhysicalReader.read(windowManager,displays,config.profileTarget,()->until);
                if(physical!=null&&!physical.equals(actual))changed=true;physical=actual;
                if(SystemClock.elapsedRealtime()>=until)throw new IOException("CONTACTS_RETAINED_SAMPLE_DEADLINE");
            }
            public void releaseOriginalHandle(long observedStarted,long expectedDeadline)throws Exception{
                if(profileDisplayReleaseAttempted||original!=contactsReadOnlyGroup||exact!=virtual
                        ||exact!=publicCreateReturnedHandle||createInFlight||effectInFlight||expectedDeadline!=deadline
                        ||SystemClock.elapsedRealtime()>=deadline)throw new IOException("CONTACTS_RETAINED_RELEASE_ALREADY_ATTEMPTED");
                publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                long now=SystemClock.elapsedRealtime();
                if(now<observedStarted||now-observedStarted>=1500||now>=deadline)throw new IOException("CONTACTS_RETAINED_CENSUS_STALE");
                profileDisplayReleaseAttempted=true;exact.release();
                if(surfaceReader!=null)surfaceReader.close();if(displayThread!=null)displayThread.quitSafely();
            }
            public void awaitAbsent()throws Exception{
                while(!publicOwnedDisplayAbsent()){
                    if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("CONTACTS_RETAINED_DISPLAY_PRESENT");
                    Thread.sleep(20);
                }
            }
        };
    }
    private void serveRetainedEmptyDisplay(LocalSocket peer,int peerUid,byte[] bytes)throws Exception{
        BrokerProtocol.RetainedEmptyDisplayRequest request=BrokerProtocol.RetainedEmptyDisplayRequest.parse(bytes);
        retainedEmptyDisplayAttempt.claim(request,peerUid);
        final long deadline=request.deadline;final AtomicBoolean replyDone=new AtomicBoolean();
        Thread closer=new Thread(()->{
            while(SystemClock.elapsedRealtime()<deadline&&!replyDone.get()){
                try{Thread.sleep(Math.min(50,Math.max(1,deadline-SystemClock.elapsedRealtime())));}
                catch(InterruptedException ignored){}
            }
            if(!replyDone.get())try{peer.close();}catch(IOException ignored){}
        },"HeptaRetainedEmptyReplyDeadline");
        closer.setDaemon(true);closer.start();
        ProfileOwnedTask original=profileOwnedTask;
        try{
            try{retainedEmptyDisplayAttempt.run(this::finalizeRetainedEmptyDisplay);}
            catch(Exception refused){/* Separate immutable attempt evidence follows. */}
            long remaining=deadline-SystemClock.elapsedRealtime();
            if(remaining<=0)throw new IOException("RETAINED_EMPTY_REPLY_DEADLINE");
            peer.setSoTimeout((int)Math.min(SOCKET_MS,remaining));
            BrokerProtocol.writeFrame(peer.getOutputStream(),new JSONObject(retainedEmptyDisplayAttempt.evidence())
                    .toString().getBytes(StandardCharsets.UTF_8));
        }finally{
            try{peer.close();}catch(IOException ignored){}
            replyDone.set(true);
            ProfileOwnedTask.RetainedEmptyDisplayProof proof=retainedEmptyDisplayAttempt.completedProof();
            if(proof!=null)profileCustody.retainedEmptyDisplayObservedAbsent(original,proof);
        }
    }
    private ProfileOwnedTask.RetainedEmptyDisplayProof finalizeRetainedEmptyDisplay(final long deadline)throws Exception{
        retainedReadDeadline.set(deadline);
        try{
            synchronized(dispatchGate){
                final ProfileOwnedTask original=profileOwnedTask;final VirtualDisplay exact=virtual;
                if(!publicAdmissionRetired.get()||!closing.get()||serve||createInFlight||effectInFlight
                        ||cleanupDone.getCount()!=0||!retainedWatchdogHoldPublished||!profileCustody.retain()
                        ||!publicSurfaceRetirement.originalDetachCompleted()||profileDisplayReleaseAttempted
                        ||original==null||exact==null||exact!=publicCreateReturnedHandle||publicOwnGroupFramework==null
                        ||!publicOwnGroupFramework.hasFrozenIdentity()||SystemClock.elapsedRealtime()>=deadline)
                    throw new IOException("RETAINED_EMPTY_ORIGINAL_CUSTODY_UNAVAILABLE");
                return original.finalizeRetainedEmptyDisplay(deadline,retainedDisplayHandle(original,exact,deadline));
            }
        }finally{retainedReadDeadline.remove();}
    }
    private ProfileOwnedTask.RetiredDisplay retainedDisplayHandle(final ProfileOwnedTask original,
            final VirtualDisplay exact,final long deadline){
        return new ProfileOwnedTask.RetiredDisplay(){
                    private java.util.Map<Integer,String> physical;private boolean physicalChanged;
                    public boolean physicalPresentationChanged(){return physicalChanged;}
                    public void beginFreshSample(long began,long sampleDeadline)throws Exception{
                        long now=SystemClock.elapsedRealtime();
                        if(now<began||now>=sampleDeadline||sampleDeadline>deadline||sampleDeadline-began>1500)
                            throw new IOException("RETAINED_CLEANUP_SAMPLE_DEADLINE");
                        retainedReadDeadline.set(sampleDeadline);
                    }
                    public void requireState(boolean before)throws Exception{requireState(before,null);}
                    public void requireState(boolean before,ProfileOwnedTask.RetainedPhysicalRead read)throws Exception{
                        if(SystemClock.elapsedRealtime()>=deadline||original!=profileOwnedTask||exact!=virtual
                                ||exact!=publicCreateReturnedHandle||!publicAdmissionRetired.get()||!closing.get()
                                ||serve||createInFlight||effectInFlight||cleanupDone.getCount()!=0)
                            throw new IOException("RETAINED_CLEANUP_OWNER_CHANGED");
                        if(before)publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                        else{
                            publicOwnGroupFramework.requireRetiredPhysicalDevices();
                            if(!publicOwnedDisplayAbsent())throw new IOException("RETAINED_CLEANUP_DISPLAY_PRESENT");
                        }
                        final long readDeadline=Math.min(deadline,profileDeadline());
                        java.util.Map<Integer,String> actual=read==null?PublicOwnGroupPhysicalReader.read(windowManager,displays,
                                config.profileTarget,()->readDeadline):PublicOwnGroupPhysicalReader.readRetainedCleanup(
                                windowManager,displays,config.profileTarget,read,()->readDeadline);
                        // The full current physical audit above still proves exclusion.
                        // Presentation changes are observations, not authority; the
                        // framework check separately preserves physical device identity.
                        if(physical!=null&&!physical.equals(actual))physicalChanged=true;
                        physical=actual;
                        if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("RETAINED_CLEANUP_DEADLINE");
                    }
                    public void releaseOriginalHandle()throws Exception{throw new IOException("RETAINED_CLEANUP_CENSUS_START_REQUIRED");}
                    public void releaseOriginalHandle(long observedStarted,long expectedDeadline)throws Exception{
                        if(profileDisplayReleaseAttempted||exact!=virtual||exact!=publicCreateReturnedHandle
                                ||original!=profileOwnedTask||createInFlight||effectInFlight||expectedDeadline!=deadline||SystemClock.elapsedRealtime()>=deadline)
                            throw new IOException("RETAINED_CLEANUP_RELEASE_ALREADY_ATTEMPTED");
                        publicOwnGroupFramework.requireRetiredDestroyHandle(displayId,displayName);
                        long now=SystemClock.elapsedRealtime();
                        if(now<observedStarted||now>=deadline||now-observedStarted>=1500)
                            throw new IOException("RETAINED_CLEANUP_CENSUS_STALE");
                        profileDisplayReleaseAttempted=true;exact.release();
                        if(surfaceReader!=null)surfaceReader.close();
                        if(displayThread!=null)displayThread.quitSafely();
                    }
                    public void awaitAbsent()throws Exception{
                        while(!publicOwnedDisplayAbsent()){
                            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("RETAINED_CLEANUP_DISPLAY_PRESENT");
                            Thread.sleep(20);
                        }
                    }
                };
    }
    private void awaitCleanup(long millis) {
        try { cleanupDone.await(Math.max(1, millis), TimeUnit.MILLISECONDS); }
        catch (InterruptedException ignored) { Thread.currentThread().interrupt(); }
    }
    private void closeSockets() {
        LocalSocket peer = connection; if (peer != null) try { peer.close(); } catch (IOException ignored) {}
        LocalServerSocket listening = server; if (listening != null) try { listening.close(); } catch (IOException ignored) {}
    }
    /** The first public prepare may straddle an already owned permission page's
     * exit after its one bootstrap launch. This enables only the existing typed
     * permission-to-target classification and a new complete physical read; the
     * live owner retains its shared one-resample budget and original deadline.
     * It grants no permission input, new launch, task or cleanup authority. */
    static boolean initializationLaunchPermissionExitRetryAllowed(String operation,boolean publicScope,
            String preparationState,boolean preparing,boolean permissionWindowRequested,
            boolean requestDispatched,boolean effectInFlight){
        return "prepare".equals(operation)&&publicScope&&preparing
                &&("PERMISSION_PENDING".equals(preparationState)||"APP_READY".equals(preparationState))
                &&!permissionWindowRequested&&requestDispatched&&!effectInFlight;
    }
    /** Final confirmation may discard one exact permission-to-target read only
     * while both readiness observations are APP_READY and no permission UI or
     * input was requested. The live owner enforces its original shared one-read
     * budget, deadline and complete Binder/cookie/UID/topology checks. This flag
     * grants no task, permission, input or cleanup authority. */
    static boolean initializationConfirmationResampleAllowed(String operation,boolean publicScope,boolean wasReady,
            String confirmationSample,boolean preparing,boolean permissionWindowRequested,boolean dispatched,
            boolean requestDispatched,boolean effectInFlight){
        return "prepare_done".equals(operation)&&publicScope&&wasReady&&"APP_READY".equals(confirmationSample)&&preparing
                &&!permissionWindowRequested&&!dispatched&&!requestDispatched&&!effectInFlight;
    }
    static boolean initializationHistoryResampleAllowed(String operation,String preparationState,boolean preparing,
            boolean permissionWindowRequested,boolean dispatched,boolean requestDispatched,boolean effectInFlight){
        return "prepare_state".equals(operation)&&"APP_READY".equals(preparationState)&&preparing
                &&!permissionWindowRequested&&!dispatched&&!requestDispatched&&!effectInFlight;
    }
    /** The physical fence follows the complete preparation sample in the same
     * authenticated request. Keep an earlier APP_READY admission, and also
     * recognize APP_READY established by that sample. This only opts into the
     * existing typed initialization/full-read replacement: the live owner keeps
     * its original deadline and shared single-use budget. No rejected read,
     * permission input, new launch or cleanup authority is admitted here. */
    static boolean initializationPhysicalResampleAllowed(String operation,boolean publicScope,
            String beforeSample,String sampledState,boolean preparing,boolean permissionWindowRequested,
            boolean dispatched,boolean requestDispatched,boolean effectInFlight){
        return publicScope&&(initializationHistoryResampleAllowed(operation,beforeSample,preparing,
                    permissionWindowRequested,dispatched,requestDispatched,effectInFlight)
                ||initializationHistoryResampleAllowed(operation,sampledState,preparing,
                    permissionWindowRequested,dispatched,requestDispatched,effectInFlight));
    }
    private byte[] response(BrokerProtocol.Request r, boolean ok, String error, boolean dispatched) throws Exception {
        DisplayGeometry geometry=displayGeometry;
        PublicOwnGroupPolicy.Readback publicReply=null;
        if(config.publicOwnGroupScope!=null&&r!=null&&ok&&"ACTIVE".equals(state)&&!closing.get()&&!publicAdmissionRetired.get()){
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_SCREEN_LEASE);
            publicScreenLease.requireActive();
            if(config.profileTarget!=null){
                publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_RECENT_HISTORY);
                long historyBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.RESPONSE_HISTORY);boolean historyReturned=false;
                try{
                    if(contactsReadOnlyGroup!=null)contactsReadOnlyGroup.verifyHistory();
                    else if(profileOwnedTask==null)requireUnlaunchedProfileEmpty();
                    else if(initializationHistoryResampleAllowed(r.operation,profilePreparationState,profilePreparing,
                            profilePermissionWindowRequested,dispatched,profileRequestDispatched,effectInFlight))
                        profileOwnedTask.verifyPublicInitializationRecentHistory(Math.min(r.deadline,expires));
                    else profileOwnedTask.verifyPublicRecentHistory();
                    historyReturned=true;
                }finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.RESPONSE_HISTORY,historyBegan,historyReturned);}
            }
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_FRAMEWORK_READ);
            long frameworkBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.RESPONSE_FRAMEWORK);boolean frameworkReturned=false;
            try{publicReply=publicOwnGroupFramework.read(r.requestId,displayId,displayName);frameworkReturned=true;}
            finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.RESPONSE_FRAMEWORK,frameworkBegan,frameworkReturned);}
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_ADMISSION_RECHECK);
            if(closing.get()||publicAdmissionRetired.get()||!"ACTIVE".equals(state))throw new BrokerProtocol.Refusal("PUBLIC_SCOPE_RETIRED_DURING_READ");
        }
        if(ok&&r!=null&&r.generalVisual!=null&&!r.generalVisual.commit())publishGeneralVisualPreparation(r);
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_FIELDS);
        long responseFieldsBegan=generalWindowRpcTiming.beginStage(GeneralAppWindowRpcTiming.RESPONSE_FIELDS);boolean responseFieldsReturned=false;
        try{
        JSONObject value = new JSONObject().put("version", config.protocolVersion())
            .put("request_id", r == null ? JSONObject.NULL : r.requestId).put("generation", config.generation)
            .put("ok", ok).put("state", state).put("display_id", displayId).put("flags", displayFlags)
            .put("width", geometry==null?JSONObject.NULL:geometry.width)
            .put("height", geometry==null?JSONObject.NULL:geometry.height)
            .put("density", geometry==null?JSONObject.NULL:geometry.density)
            .put("display_geometry_snapshot",geometry==null?JSONObject.NULL:new JSONObject(geometry.evidence()))
            .put("display_geometry_readback",displayGeometryReadback==null?JSONObject.NULL:new JSONObject(displayGeometryReadback.toString()))
            .put("dispatched", dispatched).put("display_name", displayName)
            .put("expires_elapsed_ms", expires).put("capture_secure", false).put("always_unlocked", config.publicOwnGroupScope!=null)
            .put("ime_policy", "hide")
            .put("display_policy_readback", displayPolicyReadback==null?JSONObject.NULL:new JSONObject(displayPolicyReadback.toString()));
        if(config.publicOwnGroupScope!=null){
            value.put("display_scope_sha256",config.publicOwnGroupScope.sha256)
                .put("public_own_group_readback_wire",publicReply==null?JSONObject.NULL:publicReply.wire())
                .put("public_scope_admission_retired",publicAdmissionRetired.get()).put("public_scope_closing",closing.get()).put("public_surface_detach",publicDetachEvidence())
                .put("public_display_activation",publicActivationEvidence())
                .put("public_task_location",publicTaskFence==null?JSONObject.NULL:new JSONObject(publicTaskFence.evidence()))
                .put("public_profile_recent_history",publicProfileHistory==null?JSONObject.NULL:new JSONObject(publicProfileHistory.evidence()))
                .put("public_policy_diagnostics",new JSONObject(publicPolicyFailures.evidence()))
                .put("operation_failure_diagnostics",new JSONObject(publicPolicyFailures.operationEvidence()));
        }
        if(config.generalAppLease)value.put(GeneralAppEmptyFinalization.FIELD,GeneralAppEmptyFinalization.CAPABILITY);
        if(r!=null&&r.requestId.equals(profileNotesRequest)&&profileNotesComponent!=null)
            value.put("profile_notes_component_wire",profileNotesComponent.wire());
        if(r!=null&&r.requestId.equals(calendarProbeRequest)&&calendarProbeEvidence!=null)
            value.put("calendar_window_probe",new JSONObject(calendarProbeEvidence.toString()));
        if(r!=null&&r.requestId.equals(generalBackRequestId)&&generalBackEvidence!=null)
            value.put("general_app_back_input",new JSONObject(generalBackEvidence.toString()));
        if(r!=null&&r.requestId.equals(generalEditCommitRequestId)&&generalEditCommitEvidence!=null)
            value.put("general_app_edit_commit_input",new JSONObject(generalEditCommitEvidence.toString()));
        if(r!=null&&r.requestId.equals(generalVisualRequestId)&&generalVisualEvidence!=null)
            value.put("general_app_visual_input",new JSONObject(generalVisualEvidence.toString()));
        if(r!=null&&r.requestId.equals(calendarDateRequest)&&calendarDateEvidence!=null)
            value.put("calendar_date_input",new JSONObject(calendarDateEvidence.toString()));
        if (r != null) {value.put("operation", r.operation);
            if(fixedIntentProofs.containsKey(r.requestId))value.put("fixed_intent",fixedIntentProofs.get(r.requestId));
            if(taskLaunchPolicies.containsKey(r.requestId))value.put("task_launch_policy",taskLaunchPolicies.get(r.requestId));
        }
        if(ownedSingleTask!=null)value.put("owned_single_task",new JSONObject(ownedSingleTask.evidence()));
        if(config.packages.contains(WebHelperOwnedTask.PACKAGE)){
            value.put("web_task_launch_attempted",webTaskLaunchAttempted)
                    .put("owned_web_task",ownedWebTask==null?JSONObject.NULL:new JSONObject(ownedWebTask.evidence()))
                    .put("web_display_cleanup",new JSONObject(webDisplayCustody.evidence()))
                    .put("web_retained_server_error",webRetainedServerError==null?JSONObject.NULL:webRetainedServerError);
            if(r!=null&&r.requestId.equals(webOwnedWindowRequest)&&webOwnedWindow!=null)
                value.put("web_owned_window",new JSONObject(webOwnedWindow.toString()));
        }
        if(publicNotesCustody!=null)value.put("personal_notes_cleanup",new JSONObject(publicNotesCustody.evidence()))
                .put("personal_notes_task_info_diagnostics",new JSONObject(publicNotesReadFailures.evidence()));
        if(r!=null&&r.generalPermission!=null)
            value.put("general_app_permission_preparation",new JSONObject(r.generalPermission.evidence()));
        if(permissionControllerUi!=null)value.put("permission_controller_ui",ownerPreselection==null?
                new JSONObject(permissionControllerUi.evidence()):GeneralAppOwnerPreselectionProtocol.jsonObject(permissionControllerUi.evidence()));
        if(config.publicOwnGroupScope!=null&&permissionProjectionBaseline!=null){
            value.put("profile_initialization_physical_audit",new JSONObject().put("schema","hepta.public-profile-initialization-physical-audit.v1")
                    .put("baseline",new JSONObject().put("0",permissionPhysicalBaseline.get(0)).put("1",permissionPhysicalBaseline.get(1)))
                    .put("latest_completed",new JSONObject().put("0",permissionPhysicalAudit.get(0)).put("1",permissionPhysicalAudit.get(1)))
                    .put("whole_physical_snapshot_equal",permissionPhysicalBaseline.equals(permissionPhysicalAudit))
                    .put("physical_user_activity_frozen",false).put("controls_admission",false)
                    .put("ownership_projection",new JSONObject(permissionProjectionBaseline.evidence())));
        }
        if(config.profileTarget!=null){
            publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_PROFILE_FIELDS);
            ProfilePackages.Readback actual=profileReadback;
            java.util.Map<String,Object> cleanup=profileCleanupReadback;
            if(cleanup==null)cleanup=emptyProfileCleanup(false);
            value.put("profile_target_wire",actual==null?JSONObject.NULL:actual.target.wire())
                    .put("profile_current_identity_verified",ok&&"ACTIVE".equals(state)&&actual!=null
                            &&config.profileTarget.same(actual.target))
                    .put("profile_cleanup",new JSONObject(cleanup))
                    .put("profile_cleanup_diagnostics",new JSONObject(profileCleanupFailures.evidence()))
                    .put("profile_last_leaf_validation",profileOwnedTask==null?JSONObject.NULL:
                            new JSONObject(profileOwnedTask.lastLeafValidation()))
                    .put("profile_first_root_refusal",profileOwnedTask==null?JSONObject.NULL:
                            new JSONObject(profileOwnedTask.firstRootRefusal()))
                    .put("profile_permission_first_read_mismatch",profileOwnedTask==null?JSONObject.NULL:
                            new JSONObject(profileOwnedTask.firstPermissionReadMismatch()))
                    .put("profile_personal_task_audit",profilePersonalAudit==null?JSONObject.NULL:new JSONObject(profilePersonalAudit))
                    .put("profile_cleanup_known",Boolean.TRUE.equals(cleanup.get("cleanup_known")))
                    .put("profile_custody_retained",closing.get()&&profileCustody.retain());
            if(contactsReadOnlyPlan!=null)value.put("readonly_launch_plan",new JSONObject(contactsReadOnlyPlan.evidence()));
            if(profileOwnedTask!=null&&!profileOwnedTask.initializationTaskInfoReadDiagnostics().isEmpty())
                value.put("profile_initialization_taskinfo_read_diagnostics",
                        new JSONObject(profileOwnedTask.initializationTaskInfoReadDiagnostics()));
            WindowOwnership window=profileWindow;
            if(r!=null&&window!=null&&r.requestId.equals(profileWindowRequest))value.put("window_ownership_wire",window.wire());
            value.put("profile_permission_preparing",profilePreparing).put("profile_permission_preparation_state",profilePreparationState);
            if("prepare_done".equals(r==null?null:r.operation))
                value.put("profile_confirmation_sample",profileConfirmationSample).put("profile_confirmation_deferred",profileConfirmationDeferred);
            PermissionWindowObservation permission=permissionWindow;
            if(r!=null&&permission!=null&&r.requestId.equals(permissionWindowRequest))
                value.put("permission_window_wire",permission.wire());
        }
        if (error != null) {
            value.put("error", error);
            if("PUBLIC_SCOPE_POLICY_UNAVAILABLE".equals(error)||"PUBLIC_SCOPE_POLICY_UNAVAILABLE".equals(terminalReason)){
                String explanation=publicPolicyFailures.summary();
                if(!explanation.isEmpty())value.put("message",explanation);
            }
        }
        if (!terminalReason.isEmpty()) value.put("terminal_reason", terminalReason);
        if(r!=null&&"close".equals(r.operation)){
            String frozen=retainedProfileFailureTerminal();
            if(frozen!=null){
                JSONObject decision=new JSONObject(frozen);
                for(String key:new String[]{"profile_cleanup","profile_cleanup_diagnostics","profile_last_leaf_validation",
                        "profile_first_root_refusal","profile_permission_first_read_mismatch","public_surface_detach",
                        "profile_failure_decision_snapshot"})value.put(key,decision.get(key));
                JSONObject cleanup=decision.getJSONObject("profile_cleanup");
                value.put("state","CLEANUP_UNKNOWN").put("ok",false).put("profile_custody_retained",true)
                        .put("profile_cleanup_known",cleanup.get("cleanup_known")).put("terminal_reason",decision.get("reason"));
                if(cleanup.has("public_foreign_recent_history"))
                    value.put("public_profile_recent_history",cleanup.get("public_foreign_recent_history"));
            }
        }
        publicPolicyFailures.operationPhase(PublicPolicyFailureAudit.OperationPhase.RESPONSE_SERIALIZE);
        byte[] bytes=boundedCalendarDiagnosticResponse(value);responseFieldsReturned=true;return bytes;
        }finally{generalWindowRpcTiming.endStage(GeneralAppWindowRpcTiming.RESPONSE_FIELDS,responseFieldsBegan,responseFieldsReturned);}
    }

    /** Optional post-refusal bytes must not change the existing wire limit or
     * displace an original failure/cleanup field. The complete payload is kept
     * only when the entire ordinary reply fits. No truncated census is emitted. */
    private static byte[] boundedCalendarDiagnosticResponse(JSONObject value)throws Exception{
        byte[] raw=value.toString().getBytes(StandardCharsets.UTF_8);
        JSONObject calendar=value.optJSONObject("calendar_date_input");
        JSONObject diagnostic=calendar==null?null:calendar.optJSONObject("refused_input_census");
        if(raw.length<=BrokerProtocol.MAX_RESPONSE||diagnostic==null)return raw;
        diagnostic.remove("canonical_census_gzip_base64");
        diagnostic.put("complete",false).put("status","UNAVAILABLE")
                .put("unavailable_reason","COMPLETE_REPLY_EXCEEDS_ORIGINAL_WIRE_LIMIT");
        diagnostic.remove("omitted_window_count");diagnostic.remove("omitted_display_count");
        diagnostic.remove("omitted_region_rectangle_count");
        raw=value.toString().getBytes(StandardCharsets.UTF_8);
        if(raw.length<=BrokerProtocol.MAX_RESPONSE)return raw;
        calendar.remove("refused_input_census");
        calendar.put("refused_input_census_omitted_for_reply_budget",true);
        raw=value.toString().getBytes(StandardCharsets.UTF_8);
        if(raw.length<=BrokerProtocol.MAX_RESPONSE)return raw;
        calendar.remove("refused_input_census_omitted_for_reply_budget");
        return value.toString().getBytes(StandardCharsets.UTF_8);
    }
    /** Materialize the original evidence fields; no new task refresh or native read. */
    private JSONObject terminalRecord()throws Exception {
        JSONObject terminal=new JSONObject().put("schema", "hepta.background-broker-terminal.v1")
            .put("generation", config.generation).put("state", state).put("display_id", displayId)
            .put("reason", terminalReason).put("release_confirmed", "RELEASED".equals(state))
            .put("boot_count_read_retirement_failure",bootReadRetirementFailure==null?JSONObject.NULL:bootReadRetirementFailure)
            .put("owned_single_task",ownedSingleTask==null?JSONObject.NULL:new JSONObject(ownedSingleTask.evidence()))
            .put("profile_cleanup",config.profileTarget==null?JSONObject.NULL:new JSONObject(
                    profileCleanupReadback==null?emptyProfileCleanup(false):profileCleanupReadback))
            .put("profile_cleanup_diagnostics",new JSONObject(profileCleanupFailures.evidence()))
            .put("profile_last_leaf_validation",profileOwnedTask==null?JSONObject.NULL:
                    new JSONObject(profileOwnedTask.lastLeafValidation()))
            .put("profile_first_root_refusal",profileOwnedTask==null?JSONObject.NULL:
                    new JSONObject(profileOwnedTask.firstRootRefusal()))
            .put("profile_permission_first_read_mismatch",profileOwnedTask==null?JSONObject.NULL:
                    new JSONObject(profileOwnedTask.firstPermissionReadMismatch()))
            .put("profile_custody_retained",config.profileTarget!=null&&profileCustody.retain());
            if(contactsReadOnlyPlan!=null)terminal.put("readonly_launch_plan",new JSONObject(contactsReadOnlyPlan.evidence()));
            if(profileOwnedTask!=null&&!profileOwnedTask.initializationTaskInfoReadDiagnostics().isEmpty())
                terminal.put("profile_initialization_taskinfo_read_diagnostics",
                        new JSONObject(profileOwnedTask.initializationTaskInfoReadDiagnostics()));
            if(config.publicOwnGroupScope!=null)terminal.put("display_scope_sha256",config.publicOwnGroupScope.sha256)
                    .put("public_scope_admission_retired",publicAdmissionRetired.get()).put("public_surface_detach",publicDetachEvidence())
                    .put("public_screen_lease",new JSONObject(publicScreenLease.evidence()))
                    .put("public_display_activation",publicActivationEvidence())
                    .put("public_policy_diagnostics",new JSONObject(publicPolicyFailures.evidence()))
                .put("operation_failure_diagnostics",new JSONObject(publicPolicyFailures.operationEvidence()));
            // Preserve the original Back stages and partial key facts even if its
            // socket reply was lost. This diagnostic is never an action receipt.
            JSONObject originalVisual=generalVisualEvidence;
            if(originalVisual!=null)terminal.put("general_app_visual_input",new JSONObject(originalVisual.toString()));
            JSONObject originalBack=generalBackEvidence;
            if(originalBack!=null)terminal.put("general_app_back_input",new JSONObject(originalBack.toString()));
            if(!retainedRecheckOutcome.isEmpty())terminal.put("profile_retained_recheck_outcome",retainedRecheckOutcome);
            if(publicNotesCustody!=null)terminal.put("personal_notes_cleanup",new JSONObject(publicNotesCustody.evidence()))
                    .put("personal_notes_task_info_diagnostics",new JSONObject(publicNotesReadFailures.evidence()));
            if(config.publicOwnGroupScope!=null)appendNotesHistoryDiagnostic(terminal,publicNotesCleanupFailure,
                    config.publicOwnGroupScope.taskId,config.generation,config.publicOwnGroupScope.sha256,displayId);
            if(config.publicOwnGroupScope!=null&&publicProfileHistory!=null)appendProfileHistoryDiagnostic(terminal,publicProfileHistory,
                    config.publicOwnGroupScope.taskId,config.generation,config.publicOwnGroupScope.sha256,displayId);
            if(config.publicOwnGroupScope!=null&&publicProfileHistory!=null)appendProfileInitializationHistoryDiagnostic(
                    terminal,publicProfileHistory,config.publicOwnGroupScope.taskId,config.generation,
                    config.publicOwnGroupScope.sha256,displayId);
            if(config.publicOwnGroupScope!=null)appendOwnedRecentRejectionDiagnostic(terminal,publicPolicyFailures,
                    config.publicOwnGroupScope.taskId,config.generation,config.publicOwnGroupScope.sha256,displayId);
        appendOwnedPermissionRecentReread(terminal);
        appendGeneralStartupDiagnostics(terminal);
        appendGeneralWindowRpcTiming(terminal);
        return terminal;
    }
    /** Read diagnostics only. The original admission and terminal budget remain decisive. */
    private void appendOwnedPermissionRecentReread(JSONObject terminal){
        try{
            java.util.Map<String,Object> detail=ownedPermissionRecentReread;
            if(detail.isEmpty())return;
            JSONObject value=new JSONObject(detail);
            JSONObject candidate=new JSONObject(terminal.toString()).put("owned_permission_recent_reread",value);
            if(value.toString().getBytes(StandardCharsets.UTF_8).length<=4096
                    &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=BrokerProtocol.MAX_RESPONSE/2-1024)
                terminal.put("owned_permission_recent_reread",value);
        }catch(Throwable diagnosticUnavailable){/* Never substitutes for an action or cleanup receipt. */}
    }
    /** Completed samples only, through the existing terminal channel and its original bound. */
    private void appendGeneralWindowRpcTiming(JSONObject terminal){
        try{
            if(!config.generalAppLease||config.publicOwnGroupScope==null||config.profileTarget==null)return;
            java.util.Map<String,Object> completed=generalWindowRpcTiming.evidence();
            if(Boolean.TRUE.equals(completed.get("active_sample_pending"))
                    ||((Number)completed.get("completed_requests")).longValue()==0)return;
            JSONObject timing=new JSONObject(completed);
            int terminalLimit=Math.min(32767,BrokerProtocol.MAX_RESPONSE/2-1024);
            JSONObject candidate=new JSONObject(terminal.toString()).put("general_app_window_rpc_timing",timing);
            if(timing.toString().getBytes(StandardCharsets.UTF_8).length>8192
                    ||candidate.toString().getBytes(StandardCharsets.UTF_8).length>terminalLimit){
                timing.remove("samples");timing.put("detailed_samples_omitted_for_original_terminal_budget",true);
                candidate=new JSONObject(terminal.toString()).put("general_app_window_rpc_timing",timing);
            }
            if(timing.toString().getBytes(StandardCharsets.UTF_8).length<=8192
                    &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=terminalLimit)
                terminal.put("general_app_window_rpc_timing",timing);
        }catch(Throwable ignored){/* Timing never changes the original outcome or terminal evidence. */}
    }
    private boolean retainedProfileFailureScope(){
        return config.publicOwnGroupScope!=null&&config.profileTarget!=null&&cleanupStarted.get()&&closing.get()
                &&publicAdmissionRetired.get()&&!serve&&"client_close".equals(terminalReason)
                &&"CLEANUP_UNKNOWN".equals(state)&&profileCustody.retain();
    }
    /** Freeze an actual failure decision, not a claim that the worker has drained.
     * Both original publish sites still emit: their byte-identical pair is the
     * acknowledgement contract. A later independently verified release bypasses it. */
    private String retainedProfileFailureTerminal()throws Exception{
        synchronized(profileTerminalDecisionGate){
            if(!retainedProfileFailureScope())return null;
            if(frozenRetainedProfileTerminal!=null)return frozenRetainedProfileTerminal;
        }
        long began=SystemClock.elapsedRealtime();JSONObject observed=terminalRecord();
        boolean drained=cleanupDone.getCount()==0;long ended=SystemClock.elapsedRealtime();
        observed.put("profile_failure_decision_snapshot",new JSONObject()
                .put("schema","hepta.profile-failure-decision-snapshot.v1")
                .put("capture_started_elapsed_ms",began).put("capture_ended_elapsed_ms",ended)
                .put("normal_cleanup_worker_drained",drained).put("complete_final_worker_diagnostic",false)
                .put("provides_cleanup_proof",false).put("allows_input_or_model_resumption",false));
        String frozen=observed.toString();
        if(frozen.getBytes(StandardCharsets.UTF_8).length+1>BrokerProtocol.MAX_RESPONSE/2)
            throw new IOException("PROFILE_FAILURE_SNAPSHOT_BOUND");
        synchronized(profileTerminalDecisionGate){
            if(!retainedProfileFailureScope())return null;
            if(frozenRetainedProfileTerminal==null)frozenRetainedProfileTerminal=frozen;
            return frozenRetainedProfileTerminal;
        }
    }
    /** Optional, bounded diagnostic only. The existing cleanup client archives
     * the full reply in its separate receipt; no validator uses this as authority.
     * Without a later request/reply this observation remains in the live custodian. */
    private JSONObject retainedProfileLateDiagnostic(){
        String original=frozenRetainedProfileTerminal;if(original==null)return null;
        JSONObject out=new JSONObject();
        try{
            out.put("schema","hepta.profile-late-normal-cleanup-diagnostic.v1")
                    .put("capture_interval","before_retained_cleanup_attempt")
                    .put("observation_scope","cached_profile_cleanup_and_normal_phase")
                    .put("complete_final_worker_diagnostic",false)
                    .put("original_terminal_line_sha256",ProfileIdentity.sha((original+"\n").getBytes(StandardCharsets.UTF_8)))
                    .put("normal_cleanup_worker_drained",cleanupDone.getCount()==0)
                    .put("provides_cleanup_proof",false).put("business_admission_restored",false)
                    .put("old_failure_rewritten",false);
            // Do not call terminalRecord, platform evidence getters, or any task
            // monitor in this claimed interval. These are published cached fields;
            // CleanupPhase.evidence only reads its immutable/volatile members.
            java.util.Map<String,Object> cached=profileCleanupReadback;
            ProfileOwnedTask.CleanupPhase phase=normalProfileCleanup;
            JSONObject observed=new JSONObject()
                    .put("profile_cleanup",cached==null?JSONObject.NULL:new JSONObject(cached))
                    .put("normal_cleanup_phase",phase==null?JSONObject.NULL:new JSONObject(phase.evidence()));
            byte[] bytes=observed.toString().getBytes(StandardCharsets.UTF_8);
            out.put("observed_elapsed_ms",SystemClock.elapsedRealtime()).put("observation_bytes",bytes.length)
                    .put("observation_sha256",ProfileIdentity.sha(bytes)).put("observation",observed).put("complete",true);
            if(out.toString().getBytes(StandardCharsets.UTF_8).length>BrokerProtocol.MAX_RESPONSE/2)
                out.put("observation",JSONObject.NULL).put("complete",false).put("omission_reason","bounded_diagnostic_size");
        }catch(Throwable unavailable){
            try{out.put("observation",JSONObject.NULL).put("complete",false)
                    .put("omission_reason","diagnostic_capture_unavailable");}catch(Throwable ignored){return null;}
        }
        return out;
    }
    /** Diagnostics cannot displace or invalidate an otherwise sendable attempt
     * reply. The original frame limit and attempt bytes remain decisive. Absence
     * of this optional field never means late diagnostics were persisted. */
    private byte[] retainedCleanupReply(JSONObject original,JSONObject diagnostic)throws Exception{
        byte[] baseline=original.toString().getBytes(StandardCharsets.UTF_8);
        if(diagnostic==null)return baseline;
        JSONObject reply=new JSONObject(new String(baseline,StandardCharsets.UTF_8));
        reply.put("prior_normal_cleanup_diagnostic",diagnostic);
        byte[] expanded=reply.toString().getBytes(StandardCharsets.UTF_8);
        if(expanded.length<=BrokerProtocol.MAX_RESPONSE)return expanded;
        JSONObject omitted=new JSONObject(diagnostic.toString()).put("observation",JSONObject.NULL)
                .put("complete",false).put("omission_reason","original_reply_frame_limit");
        reply.put("prior_normal_cleanup_diagnostic",omitted);
        byte[] bounded=reply.toString().getBytes(StandardCharsets.UTF_8);
        return bounded.length<=BrokerProtocol.MAX_RESPONSE?bounded:baseline;
    }
    private void printTerminal() {
        try {
            String frozen=retainedProfileFailureTerminal();
            System.out.println(frozen==null?terminalRecord().toString():frozen);
        }
        catch (Throwable ignored) { System.err.println("terminal_receipt_unavailable"); }
    }
    /** Optional first-rejection metadata belongs only to the private terminal.
     * The immutable first sample is reused; no framework read, input, retry or
     * cleanup authority is added, and an unavailable diagnostic changes nothing. */
    static void appendOwnedRecentRejectionDiagnostic(JSONObject terminal,PublicPolicyFailureAudit audit,
            String task,String generation,String scope,int display){
        try{
            if(terminal==null||audit==null||terminal.has("first_failure_owned_recent_rejection"))return;
            java.util.Map<String,Object> detail=audit.ownedRecentRejectionEvidence();
            if(detail==null)return;
            int terminalLimit=BrokerProtocol.MAX_RESPONSE/2-1024;
            JSONObject value=new JSONObject(detail).put("task_id",task).put("generation",generation)
                    .put("scope_sha256",scope).put("display_id",display).put("diagnostic_limit_bytes",8192)
                    .put("terminal_record_limit_bytes",terminalLimit).put("persistence_scope","private_task_broker_output");
            if(value.toString().getBytes(StandardCharsets.UTF_8).length>8192)return;
            JSONObject candidate=new JSONObject(terminal.toString()).put("first_failure_owned_recent_rejection",value);
            if(candidate.toString().getBytes(StandardCharsets.UTF_8).length<=terminalLimit)
                terminal.put("first_failure_owned_recent_rejection",value);
        }catch(Throwable ignored){/* Original refusal, terminal and cleanup remain decisive. */}
    }
    /** Diagnostic-only augmentation of the original single terminal object.
     * No protocol/journal fields or cleanup decisions consume this field. */
    static void appendNotesHistoryDiagnostic(JSONObject terminal,Throwable error,String task,String generation,String scope,int display){
        try{
            java.util.Map<String,Object> detail=PublicPersonalNotesRetirement.historyDiagnostic(error);
            if(detail==null)return;
            JSONObject value=new JSONObject(detail).put("task_id",task).put("generation",generation)
                    .put("scope_sha256",scope).put("display_id",display).put("diagnostic_limit_bytes",4608)
                    .put("terminal_record_limit_bytes",32767);
            if(value.toString().getBytes(StandardCharsets.UTF_8).length>4608){
                value.remove("raw_pair");value.put("raw_pair_complete",false)
                        .put("raw_pair_omission_reason","serialized_diagnostic_bound");
            }
            JSONObject candidate=new JSONObject(terminal.toString()).put("personal_notes_history_diagnostic",value);
            if(candidate.toString().getBytes(StandardCharsets.UTF_8).length>32767){
                value.remove("raw_pair");value.put("raw_pair_complete",false)
                        .put("raw_pair_omission_reason","serialized_terminal_bound");
                candidate.put("personal_notes_history_diagnostic",value);
            }
            // The private diagnostic has its own smaller bound; no old bundle,
            // output, protocol or original-terminal bound is increased.
            if(value.toString().getBytes(StandardCharsets.UTF_8).length<=4608
                    &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=32767)
                terminal.put("personal_notes_history_diagnostic",value);
        }catch(Throwable ignored){/* Original refusal, terminal and custody stay decisive. */}
    }
    /** Private terminal-only diagnostics. No response, prompt, owner or cleanup
     * reader consumes this field. Preserve the original terminal when it cannot fit. */
    static void appendProfileHistoryDiagnostic(JSONObject terminal,PublicProfileRecentHistory.Baseline history,
            String task,String generation,String scope,int display){
        try{
            if(history==null)return;String original=history.firstRefusalDiagnostic();if(original==null)return;
            JSONObject value=new JSONObject(original).put("task_id",task).put("generation",generation)
                    .put("scope_sha256",scope).put("display_id",display)
                    .put("terminal_record_limit_bytes",BrokerProtocol.MAX_RESPONSE/2-1024)
                    .put("persistence_scope","private_task_broker_output");
            JSONObject candidate=new JSONObject(terminal.toString()).put("public_profile_first_history_refusal",value);
            for(String name:new String[]{"comparison_before","rejected"}){
                if(value.toString().getBytes(StandardCharsets.UTF_8).length<=PublicProfileRecentHistory.Baseline.FIRST_REFUSAL_DIAGNOSTIC_LIMIT
                        &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=BrokerProtocol.MAX_RESPONSE/2-1024)break;
                PublicProfileRecentHistory.Baseline.discardFirstRefusalRaw(value,name,"serialized_terminal_bound");
                candidate.put("public_profile_first_history_refusal",value);
            }
            // Leave room for the existing frozen-decision metadata. No existing
            // output bound, protocol frame or original failure is enlarged/replaced.
            if(value.toString().getBytes(StandardCharsets.UTF_8).length<=PublicProfileRecentHistory.Baseline.FIRST_REFUSAL_DIAGNOSTIC_LIMIT
                    &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=BrokerProtocol.MAX_RESPONSE/2-1024)
                terminal.put("public_profile_first_history_refusal",value);
        }catch(Throwable ignored){/* Original terminal, custody and refusal stay decisive. */}
    }
    private static int fields(Class<?> type, String... names) throws Exception {
        int result = 0; for (String name : names) result |= type.getField(name).getInt(null); return result;
    }
    /** First cleanup failure only; fixed phases and bounded codes are diagnostic, never authority. */
    static final class ProfileCleanupFailureAudit {
        enum Phase {NOT_STARTED,TASK_RETIRE,UNLAUNCHED_PROFILE,DISPLAY_RELEASE,DISPLAY_ABSENCE,
            FINAL_PROFILE_IDENTITY,FINAL_GLOBAL_TASKS,FINAL_PUBLIC_RECENTS}
        private volatile Phase phase=Phase.NOT_STARTED;
        private java.util.Map<String,Object> first;
        void phase(Phase value){phase=value==null?Phase.NOT_STARTED:value;}
        synchronized void record(String reason,long started,long deadline,long now){
            if(first!=null)return;
            String code="cleanup_deadline".equals(reason)?"PROFILE_CLEANUP_DEADLINE":reason;
            if(code==null||!code.matches("[A-Z][A-Z0-9_]{0,127}"))code="PROFILE_CLEANUP_FAILURE_UNCLASSIFIED";
            java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>();
            row.put("phase",phase.name());row.put("code",code);row.put("observed_elapsed_ms",now);
            row.put("cleanup_started_elapsed_ms",started);row.put("task_reads_deadline_elapsed_ms",deadline);
            first=java.util.Collections.unmodifiableMap(row);
        }
        synchronized java.util.Map<String,Object> evidence(){
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.profile-cleanup-diagnostics.v1");out.put("first_failure",first);
            out.put("diagnostics_grant_authority",false);out.put("provides_cleanup_proof",false);
            out.put("allows_input_or_model_resumption",false);
            return java.util.Collections.unmodifiableMap(out);
        }
    }

    /** Keep the first rejected preparation read even when a later strict read
     * succeeds. Raw data is private terminal-only and never grants authority. */
    static void appendProfileInitializationHistoryDiagnostic(JSONObject terminal,PublicProfileRecentHistory.Baseline history,
            String task,String generation,String scope,int display){
        try{
            if(history==null)return;String original=history.firstInitializationReadDiagnostic();if(original==null)return;
            JSONObject value=new JSONObject(original).put("task_id",task).put("generation",generation)
                    .put("scope_sha256",scope).put("display_id",display)
                    .put("terminal_record_limit_bytes",BrokerProtocol.MAX_RESPONSE/2-1024)
                    .put("persistence_scope","private_task_broker_output");
            JSONObject candidate=new JSONObject(terminal.toString()).put("public_profile_initialization_history_read",value);
            for(String name:new String[]{"comparison_before","rejected"}){
                if(value.toString().getBytes(StandardCharsets.UTF_8).length<=PublicProfileRecentHistory.Baseline.FIRST_REFUSAL_DIAGNOSTIC_LIMIT
                        &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=BrokerProtocol.MAX_RESPONSE/2-1024)break;
                PublicProfileRecentHistory.Baseline.discardFirstRefusalRaw(value,name,"serialized_terminal_bound");
                candidate.put("public_profile_initialization_history_read",value);
            }
            if(value.toString().getBytes(StandardCharsets.UTF_8).length<=PublicProfileRecentHistory.Baseline.FIRST_REFUSAL_DIAGNOSTIC_LIMIT
                    &&candidate.toString().getBytes(StandardCharsets.UTF_8).length<=BrokerProtocol.MAX_RESPONSE/2-1024)
                terminal.put("public_profile_initialization_history_read",value);
        }catch(Throwable ignored){/* Original terminal and ordinary history refusal remain decisive. */}
    }

    /** First unexpected policy failure only. This evidence never changes admission or cleanup. */
    static final class PublicPolicyFailureAudit {
        /** Fixed stages only; no arbitrary exception message, stack, prompt or private path. */
        enum OperationPhase {
            NOT_STARTED,PERFORM_ENTRY,PREPARE_GUARD,PREPARE_CONTROLLER_BIND,PREPARE_PHYSICAL_BASELINE,
            PREPARE_STATE_ENTRY_GUARD,PREPARE_STATE_ACTIVE_GUARD,PREPARE_STATE_SAMPLE,PREPARE_STATE_PHYSICAL_FENCE,PREPARE_STATE_REFRESH,
            PERMISSION_WINDOW_ENTRY_GUARD,PERMISSION_WINDOW_ACTIVE_GUARD,PERMISSION_WINDOW_PHYSICAL_BEFORE,PERMISSION_WINDOW_OWNED_READ,
            PERMISSION_WINDOW_PHYSICAL_AFTER,PERMISSION_WINDOW_FINAL_GUARD,PERMISSION_WINDOW_PROJECTION,PERMISSION_WINDOW_REFRESH,
            PREPARE_DONE_ENTRY_GUARD,PREPARE_DONE_ACTIVE_GUARD,PREPARE_DONE_SAMPLE,PREPARE_DONE_PHYSICAL_BEFORE,PREPARE_DONE_CONFIRM,
            PREPARE_DONE_PHYSICAL_AFTER,PREPARE_DONE_FINAL_GUARD,PREPARE_DONE_STATE_CHECK,PREPARE_DONE_REFRESH,
            PROFILE_LAUNCH_GUARD,PROFILE_INTENT_AND_OPTIONS,PROFILE_EMPTY_TASK_GUARD,PROFILE_ROOT_PREPARE,
            PROFILE_BEFORE_DISPATCH,PROFILE_START_ACTIVITY,PROFILE_START_ACCEPTED,PROFILE_WAIT_GUARD,
            PROFILE_INITIALIZATION_READ,PROFILE_PHYSICAL_AFTER_LAUNCH,PROFILE_REFRESH_EVIDENCE,
            FINAL_OPERATION_GUARD,RESPONSE_SCREEN_LEASE,RESPONSE_RECENT_HISTORY,RESPONSE_FRAMEWORK_READ,
            RESPONSE_ADMISSION_RECHECK,RESPONSE_FIELDS,RESPONSE_PROFILE_FIELDS,RESPONSE_SERIALIZE
        }
        private volatile OperationPhase operationPhase=OperationPhase.NOT_STARTED;
        private final GeneralAppPrepareStageTiming prepareTiming=GeneralAppPrepareStageTiming.create();
        void beginPrepare(boolean selected,String request,long deadline,long now){
            if(prepareTiming!=null)prepareTiming.begin(selected,request,deadline,now);
        }
        void finishPrepare(String request,long now){
            if(prepareTiming!=null)prepareTiming.finish(request,now);
        }
        private java.util.Map<String,Object> firstOperation;
        private java.util.Map<String,Object> firstOperationSourceLocations;
        private java.util.Map<String,Object> firstOperationOwnedRecent;
        private java.util.Map<String,Object> firstOperationOwnedGlobal;
        static OperationPhase entryPhase(String operation){
            if("prepare_state".equals(operation))return OperationPhase.PREPARE_STATE_ENTRY_GUARD;
            if("permission_window".equals(operation))return OperationPhase.PERMISSION_WINDOW_ENTRY_GUARD;
            if("prepare_done".equals(operation))return OperationPhase.PREPARE_DONE_ENTRY_GUARD;
            return OperationPhase.PERFORM_ENTRY;
        }
        void operationPhase(OperationPhase value){
            operationPhase=value==null?OperationPhase.NOT_STARTED:value;
            if(prepareTiming!=null)prepareTiming.phase(operationPhase.name(),SystemClock.elapsedRealtime());
        }
        static boolean preserveOriginalFailure(Object ok,String error){
            return Boolean.FALSE.equals(ok)&&error!=null&&!error.isEmpty();
        }
        synchronized void recordOperation(String operation,String request,String code,Throwable error,long now){
            if(firstOperation!=null)return;
            if(prepareTiming!=null)prepareTiming.failure(now);
            java.util.IdentityHashMap<Throwable,Boolean> seen=new java.util.IdentityHashMap<Throwable,Boolean>();
            java.util.List<String> types=new java.util.ArrayList<String>();
            Throwable cause=error,last=error;boolean cycle=false,truncated=false;
            while(cause!=null){
                if(seen.containsKey(cause)){cycle=true;break;}
                if(types.size()==8){truncated=true;break;}
                seen.put(cause,Boolean.TRUE);types.add(className(cause));last=cause;
                cause=cause instanceof InvocationTargetException?
                        ((InvocationTargetException)cause).getTargetException():cause.getCause();
            }
            java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>();
            row.put("phase",operationPhase.name());row.put("observed_elapsed_ms",now);
            row.put("operation",operation!=null&&operation.matches("[a-z_]{1,40}")?operation:"UNKNOWN");
            row.put("request_id",request!=null&&request.matches("[A-Za-z0-9_-]{1,96}")?request:"UNKNOWN");
            row.put("code",code!=null&&code.matches("[A-Z][A-Z0-9_]{0,127}")?code:"FRAMEWORK_OPERATION_FAILED");
            row.put("exception_class",className(error));row.put("cause_class",className(last));
            row.put("cause_classes",java.util.Collections.unmodifiableList(types));
            row.put("cause_chain_cycle",cycle);row.put("cause_chain_truncated",truncated);
            row.put("category",last instanceof Error?"FRAMEWORK_ERROR":category(last));
            // Fixed diagnostic labels only; the original outward code and all
            // admission, deadline and cleanup decisions remain unchanged.
            String bootCode=bootReadFailureCode(error);
            if(bootCode==null)bootCode=bootReadFailureCode(last);
            if(bootCode!=null)row.put("boot_read_failure_code",bootCode);
            if(operationPhase==OperationPhase.PREPARE_STATE_PHYSICAL_FENCE&&"prepare_state".equals(operation))
                firstOperationOwnedGlobal=PublicDormantRecentRead.ownedGlobalFailureDiagnostic(error);
            firstOperationSourceLocations=sourceLocations(error,last,firstOperationOwnedGlobal==null?4:32);
            firstOperation=java.util.Collections.unmodifiableMap(row);
            if(operationPhase==OperationPhase.PREPARE_STATE_PHYSICAL_FENCE&&"prepare_state".equals(operation)
                    &&"FRAMEWORK_OPERATION_FAILED".equals(code))
                firstOperationOwnedRecent=OwnedRecentRejectionDiagnostic.fromFailure(error);
        }
        synchronized java.util.Map<String,Object> operationEvidence(){
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.broker-operation-first-failure.v1");out.put("first_failure",firstOperation);
            out.put("first_failure_source_locations",firstOperationSourceLocations);
            if(prepareTiming!=null){
                java.util.Map<String,Object> timing=prepareTiming.evidence();
                if(!timing.isEmpty())out.put("prepare_stage_timing",timing);
            }
            if(firstOperationOwnedGlobal!=null)out.put("first_owned_global_pair_read",firstOperationOwnedGlobal);
            out.put("diagnostics_grant_authority",false);out.put("provides_cleanup_proof",false);
            out.put("allows_input_or_model_resumption",false);out.put("exception_messages_recorded",false);
            return java.util.Collections.unmodifiableMap(out);
        }
        synchronized java.util.Map<String,Object> ownedRecentRejectionEvidence(){
            if(firstOperationOwnedRecent==null)return null;
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.broker-first-owned-recent-rejection.v1");
            out.put("first_failure",firstOperation);out.put("first_failure_source_locations",firstOperationSourceLocations);
            out.put("sample",firstOperationOwnedRecent);out.put("diagnostics_grant_authority",false);
            out.put("changes_admission_retry_deadline_or_cleanup",false);
            return java.util.Collections.unmodifiableMap(out);
        }
        // A fixed allow-list taken from the already compiled production classes.
        // A source location is diagnostic data, never a task, permission or input capability.
        private static final String[] SOURCE_METHODS = {
            "org.trillionnium.hepta.background.PublicDormantRecentRead|readSelected|readSelectedIfPresent|readPhysicalSelectedIfPresent|detectSelectedForRead|parseRetainedBracket|",
            "org.trillionnium.hepta.background.ProfileOwnedTask|readPublicInitializationWithChainRetry|readCurrentRecents|currentRecentsOnce|requireInitializationChainPair|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalReader|readInitializationOnce|lambda$readInitializationOnce$2|lambda$readInitialization$1|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence|ownedInitializationPair|ownedInitializationHistoryPair|captureCurrentInitializationPresentation|requireCurrentOwnedRecent|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker|publicPermissionPhysicalFence|acceptPermissionPreparationRead|generalPermissionPairResampleAllowed|",
            "org.trillionnium.hepta.background.ProfileRecoveryBootCount|remaining|start|abortForDeadline|read|retire|parse|",
            "org.trillionnium.hepta.background.ProfileRecoveryBootCount$Capture|run|",
            "org.trillionnium.hepta.background.PublicOwnGroupBootIdentity|requireCurrent|",
            "org.trillionnium.hepta.background.PublicProfileReadGate|enter|enterContinuousGeneralMonitor|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$MonitorRead|<init>|continuousGeneral|requireFresh|",
            "org.trillionnium.hepta.background.PublicRetiredForeignReader|<init>|need|field|number|flag|component|owner|taskRows|displays|dump|read|",
            "org.trillionnium.hepta.background.PublicRetiredForeignObservation|<init>|need|canonical|integer|number|bool|nullable|clock|arrayInteger|component|pkg|hint|uidHint|rows|recordedRows|rowData|possible|required|candidates|headers|candidateDisplays|detachedCandidates|noDetachedBinder|displays|stable|recent|sameRecents|snapshot|physicalWindows|fingerprint|noHomeReference|noHomeBinder|homeIdentity|homeCandidates|live|recorded|",
            "org.trillionnium.hepta.background.PublicRetiredForeignObservation$Read|<init>|fresh|requireSnapshot|scoped|observed|detached|secondaryHome|hidden|requireAttached|emptyFragmentHeader|requireActivities|taskIdentity|outsideOwned|same|evidence|",
            "org.trillionnium.hepta.background.BoundedFrameworkDump|read|drain|retire|",
            "org.trillionnium.hepta.background.BoundedFrameworkDump$Writer|run|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$PublicRecentHistory|requiresCurrentRead|",
            "org.trillionnium.hepta.background.ProfileTargetForeground|activities|component|foreignDormant|foreignIdentity|foreignPhysical|identity|matchesName|need|number|pkg|scope|targetText|",
            "org.trillionnium.hepta.background.ProfileTargetForeground$Activity|<init>|key|",
            "org.trillionnium.hepta.background.ProfileTargetForeground$Scope|<init>|exempts|identity|",
            "org.trillionnium.hepta.background.ProfileTaskFragments|finish|n|need|one|optional|parse|recorded|replay|required|resolve|resolveCurrent|uid|",
            "org.trillionnium.hepta.background.ProfileTaskFragments$Census|<init>|",
            "org.trillionnium.hepta.background.ProfileTaskFragments$Fragment|<init>|data|parent|",
            "org.trillionnium.hepta.background.ProfileTaskFragments$Proof|<init>|activities|",
            "org.trillionnium.hepta.background.ProfileTaskFragments$Read|<init>|evidence|require|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Snapshot|forCurrentTargetPhysical|readPhysicalActivities|readRetained|withPhysicalActivityReader|",
            "org.trillionnium.hepta.background.PublicDormantRecentRead|claim|close|evidence|finish|physicalScope|read|readPhysical|requireCensus|requireDormant|requireFresh|requireScopeLiveRow|",
            "org.trillionnium.hepta.background.PublicProfileRecentHistory|absence|canonical|currentAbsence|currentTargetHistory|fragmentNumber|need|replayAbsence|requireSameEvidence|requireSameRecoveryEvidence|",
            "org.trillionnium.hepta.background.PublicProfileRecentHistory$Baseline|currentDormantHistory|observe|observeCurrentParsed|observeHistory|requireCurrentTargetAbsent|requiresCurrentRead|",
            "org.trillionnium.hepta.background.PublicProfileRecentHistory$Snapshot|<init>|evidence|requireForeign|sameProtectedHistory|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$1|<init>|acquire|held|read|release|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$2|<init>|detach|prepare|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$3|<init>|awaitAbsent|lambda$requireState$0|releaseOriginalHandle|requireState|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$4|<init>|awaitAbsent|beginFreshSample|lambda$requireState$0|releaseOriginalHandle|requireState|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$DisplayGeometry|<init>|evidence|read|sameSize|snapshotDefault|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$ProfileCleanupFailureAudit$Phase|$values|<clinit>|<init>|valueOf|values|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$ProfileCleanupFailureAudit|<init>|evidence|phase|record|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$PublicPolicyFailureAudit$OperationPhase|$values|<clinit>|<init>|valueOf|values|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$PublicPolicyFailureAudit$Phase|$values|<clinit>|<init>|valueOf|values|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$PublicPolicyFailureAudit|<init>|category|className|evidence|operationEvidence|operationPhase|preserveOriginalFailure|record|recordOperation|summary|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$TaskRow|<init>|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker$TaskSnapshot|<init>|requireNoOtherDisplay|singleVisibleTop|",
            "org.trillionnium.hepta.background.BackgroundDisplayBroker|<init>|access$000|access$100|access$1000|access$1100|access$1200|access$1300|access$1302|access$1400|access$1500|access$1600|access$1700|access$1800|access$1900|access$200|access$2000|access$2100|access$2200|access$2300|access$300|access$400|access$500|access$600|access$700|access$800|access$900|acquirePublicScreenLease|appendNotesHistoryDiagnostic|appendProfileHistoryDiagnostic|appendProfileInitializationHistoryDiagnostic|awaitCleanup|backProfile|beginCleanup|beginProfileCleanup|beginPublicNotesCleanup|beginPublicSurfaceDetach|calendarMotion|calendarPlatformInt|capturedRetainedSnapshot|checkOwnerPackages|cleanupReadDeadline|cleanupRetainedProfile|cleanupWatchdogDeadline|closeSockets|code|component|dispatchCalendarDate|dispatchProfileNotes|emptyProfileCleanup|ensureNameAbsent|fields|guard|haltAfterBootRead|holdProfileCustody|holdPublicNotesCustody|initializationHistoryResampleAllowed|initializationPhysicalResampleAllowed|initializeFramework|lambda$beginCleanup$21|lambda$beginProfileCleanup$25|lambda$beginProfileCleanup$27|lambda$beginPublicNotesCleanup$23|lambda$beginPublicNotesCleanup$24|lambda$dispatchProfileNotes$19|lambda$initializeFramework$1|lambda$initializeFramework$2|lambda$launchProfile$17|lambda$main$0|lambda$perform$3|lambda$perform$4|lambda$perform$5|lambda$perform$6|lambda$perform$7|lambda$perform$8|lambda$profilePreflight$10|lambda$profileTargetSnapshot$9|lambda$startPublicSurfaceDetach$22|lambda$startRetainedCleanupServer$28|lambda$startRetainedCleanupServer$29|lambda$startWatchdog$20|launchActivityInfo|launchProfile|listen|main|perform|permissionPhysicalFence|printTerminal|probeCalendarWindow|prepareGeneralProfileDispatch|requireGeneralProfileDispatch|profileActiveGuard|profileBackInjectionDiagnostic|profileCloseReplyPending|profileDeadline|profilePreflight|profileTargetSnapshot|publicDetachEvidence|publicOwnedDisplayAbsent|quarantineProfile|quarantinePublicNotes|recheckProfile|recheckRetainedEmptyDisplay|refreshProfileTaskEvidence|releasedProfileReplyMayFlush|releasedState|requireIsolatedTaskLaunch|requirePermissionPhysicalUnchanged|requirePermissionPreparing|requireUnlaunchedProfileEmpty|requireUnlocked|response|retainedCleanupReply|retainedProfileFailureScope|retainedProfileFailureTerminal|retainedProfileLateDiagnostic|retireBootRead|retirePublicScreenLease|shutdown|snapshot|startPublicSurfaceDetach|startRetainedCleanupServer|startWatchdog|taskLaunchPolicyEvidence|terminalRecord|verifyDisplay|verifyLaunchedLocations|",
            "org.trillionnium.hepta.background.BackgroundTaskOrganizer$Check|check|",
            "org.trillionnium.hepta.background.BackgroundTaskOrganizer$ReadOnlyRootCensus|<init>|",
            "org.trillionnium.hepta.background.BackgroundTaskOrganizer|<init>|activitiesDump|bindLaunch|bindProfileNotesLeaf|bindProfileRoot|bool|children|component|createRoot|deleteOwnedContainer|dump|field|guard|integer|lambda$dump$1|lambda$profileRecents$0|liveLeafTaskIds|liveTaskIds|nativeHome|newCookie|profileRecents|profileSnapshot|profileSnapshotRows|publicTaskLocationRows|publicTaskLocations|readControllerTaskRow|readOnlyControllerTask|readOnlyRootCensus|recentsDump|recheckHome|registeredHome|removeOwnedLeaf|reparentEmpty|roots|rows|taskIds|wrapper|",
            "org.trillionnium.hepta.background.PermissionWindowObservation$PublicInitialization|<init>|access$100|access$200|encode|evidence|fromReadback|fromWire|requirePermission|requireReadback|same|wire|",
            "org.trillionnium.hepta.background.PermissionWindowObservation|<init>|access$000|encode|evidence|fromLive|fromWire|label|physicalEvidence|requireFresh|requireMatches|requireMode|sameOwnedTask|samePhysicalScope|sameRequest|wire|",
            "org.trillionnium.hepta.background.ProfileIdentity|<init>|evidence|hash|need|same|sha|uuid|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$CleanupEffectCheck|check|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$CleanupPhase|<init>|access$2300|access$2400|access$2800|access$2900|beginRead|claimDisplay|claimLeaf|claimRoot|evidence|fail|freshNow|ioDeadline|mayAwait|readDeadline|requireFresh|requireOwner|returnedDisplay|returnedLeaf|returnedRoot|watchdogDeadline|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$InitializationRecentReadChanged|<init>|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$NotesLaunch|<init>|access$1200|access$1300|access$1302|access$1400|access$1402|access$1500|access$1600|access$1700|access$1800|access$1802|access$1900|access$1902|access$2002|evidence|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$NotesOptionsBinding|bind|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$PermissionRead|<init>|evidence|requireFresh|sameOwnedTask|sameRequest|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$Platform|bindRoot|children|createRoot|deleteRoot|guard|newCookie|now|pause|permissionReadMismatchEvidence|permissionTransient|publicRecentsDump|recents|recheck|removeLeaf|roots|snapshot|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$PublicInitializationAudit|read|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$PublicRecentHistory|beginRetainedCleanup|evidence|observe|observeInitializationOwnedParsed|observeOwnedParsed|observeParsed|observedIds|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$RetainedCleanupProof|<init>|access$2600|evidence|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$RetainedRecentHistory|evidence|observe|observedIds|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$RetainedSample|<init>|leafAbsent|tasksAbsent|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$RetiredDisplay|awaitAbsent|beginFreshSample|releaseOriginalHandle|requireState|",
            "org.trillionnium.hepta.background.ProfileOwnedTask$VerifiedPermissionPending|<init>|",
            "org.trillionnium.hepta.background.ProfileOwnedTask|<init>|absent|accepted|access$000|access$100|access$1000|access$200|access$2200|access$300|access$400|access$500|access$600|access$800|access$900|actual|beforeDispatch|beforeGeneralDispatch|beginNormalCleanup|beginNormalRead|checked|claimNotes|cleanupEvidence|cleanupKnown|cleanupRetained|closeRetainedEmptyDisplay|confirmInitializationReady|confirmNotes|evidence|firstPermissionReadMismatch|firstRootRefusal|inPackage|initializationState|lambda$retire$0|lambda$retire$1|lastLeafValidation|need|normalCleanupFinalPair|notesReturned|observe|observeStateSample|observeStateUntil|observeTree|observeTreeSample|ownsRetainedCleanupProof|permissionForInitialization|permissionForOwnedPair|personalAudit|prepare|prepareNormalDisplayRelease|prepareNotes|readPublicInitializationAudit|readRecents|recentIds|requireLeaf|requireNormalFresh|requireNotesWindow|requirePermissionLeafIdentity|requirePrepared|requireRecentEmpty|requireRecentOnlyOwned|requireRetainedFresh|requireRoot|requireRootActivity|requireRootIdentity|retainedAbsenceVerified|retainedCleanupFinalPair|retainedCleanupSample|retainedEmptySample|retire|retirementReadDeadline|rootRefusalTask|sameTask|started|verifiedPermissionDuringConfirmation|verifyPublicInitializationRecentHistory|verifyPublicRecentHistory|window|",
            "org.trillionnium.hepta.background.ProfilePackages$CachedApk|<init>|",
            "org.trillionnium.hepta.background.ProfilePackages$Readback|<init>|",
            "org.trillionnium.hepta.background.ProfilePackages|<init>|addPath|bool|checkTime|handle|hashApk|identity|integer|launchIntent|need|notesComponent|notesTarget|paths|permissionController|read|requireParentCurrent|sameStat|selectableUsers|signers|statKey|timespec|userState|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$Activity|<init>|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$Authority|<init>|same|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$Proof|<init>|evidence|requireMatches|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$ReadChanged|<init>|readyConfirmationExit|requireAttempt|requireLeaf|requireRoot|sameReadyTaskAfterLaunchCookieExit|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$RecoveryObservation|<init>|evidence|requireMatches|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient$TaskRow|<init>|",
            "org.trillionnium.hepta.background.ProfilePermissionTransient|<clinit>|<init>|access$000|access$100|access$200|boundedReadText|component|knownReadPresentation|matches|mayReadCookieExitLeaf|need|number|observeRecovery|one|permissionToTarget|permittedReadState|readDifference|readMismatch|readSummary|requireCookieExitRead|requireProcess|requireSameRead|sameReadIdentity|sameTaskCapability|sameTaskInfo|targetComponent|verify|verifyChain|",
            "org.trillionnium.hepta.background.ProfileTaskPlatform|<init>|bindNotesLeaf|bindRoot|children|createRoot|deleteRoot|guard|lambda$new$0|lambda$preflight$1|lambda$removeLeaf$3|newCookie|now|pause|permissionReadMismatchEvidence|permissionTransient|preflight|publicPreflight|publicRecentsDump|readback|recents|recheck|recordPermissionMismatch|removeLeaf|requireSamePermissionPair|roots|snapshot|targetSnapshot|targetSnapshotRows|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Activity|<init>|requireEligible|same|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Leaf|<init>|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Recent|<init>|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Recents$Observation|<init>|claim|close|requireActive|result|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Recents|<init>|parse|parseObservation|recentUid|requireDedicatedEmpty|requireOnlyOwned|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Refusal|<init>|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Root|<init>|access$200|access$300|access$400|access$500|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy$Snapshot|<init>|excludingRoot|forTargetPhysical|foreignPhysical|personalAudit|personalTargets|requireDedicatedEmpty|requireOnlyOwned|",
            "org.trillionnium.hepta.background.ProfileTaskPolicy|<init>|access$000|access$100|access$600|access$700|access$900|inPackage|inPackageName|need|parseInt|validComponent|validName|",
            "org.trillionnium.hepta.background.PublicOwnGroupFramework|<init>|bits|bool|credentials|display|field|freeze|frozenIdentityMatches|hasFrozenIdentity|info|integer|need|physicalIdentities|preflight|privileges|read|requireRetiredDestroyHandle|screenSnapshot|text|user|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$Activity|<init>|data|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$DisplayFacts|<init>|data|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$FinishingOwnedRecentRead|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$Hierarchy|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$OwnedPair|<init>|access$1000|requireRow|targetComponent|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$PersonalMain|<init>|activity|app|ime|task|window|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$Recent|<init>|data|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$RecentCensus|<init>|access$1200|historyExcept|presentationFact|protectedRuntimeHistoryExcept|recentsPresentation|requirePhysicalIdentities|unrelatedPhysicalHistory|unrelatedPhysicalIds|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$RecentFact|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$RecentRecord|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence$SelectedPhysical|<init>|activity|app|complete|ime|node|task|window|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalFence|<init>|access$000|access$100|access$200|access$500|access$700|activities|append|businessRecoveryWindows|capture|captureBootstrapRecovery|captureBusinessRecovery|captureControllerInitialization|captureOwnedInitialization|checked|component|controllerTask|foreignControllerWindow|inspectOwnedRecents|inspectRecents|intent|label|matches|n|need|omittedVisibleRow|one|optional|ownedPair|recents|recoveryOwnedPair|uid|visibleRecentHeaders|windows|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalReader$InitializationRead|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPhysicalReader|<init>|displayFacts|dump|lambda$dump$1|lambda$readInitialization$0|read|readBusinessRecovery|readControllerInitialization|readInitialization|requireDevices|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$AppDisplay|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$Credentials|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$DisplayState|<init>|access$400|same|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$LiveLease|<init>|cross|current|owner|refreshRequired|registerRootRpc|requireAdmission|retire|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$PhysicalDisplays|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$Privileges|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$Readback|<init>|encode|fromWire|requireFresh|sameLifetimeIdentity|wire|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$Scope|<init>|encode|fromWire|requireConfig|wire|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy$UserState|<init>|",
            "org.trillionnium.hepta.background.PublicOwnGroupPolicy|<init>|access$000|access$100|access$200|access$300|decode|label|need|retainedSnapshotAcknowledgement|wire|",
            "org.trillionnium.hepta.background.PublicPermissionControllerUi$Bound|<init>|activityRow|display|evidence|ownedDisplay|recheck|requireActual|requirePeer|requireValid|rootTask|task|taskRow|uid|",
            "org.trillionnium.hepta.background.PublicPermissionControllerUi$Locator|<init>|fromWire|wire|",
            "org.trillionnium.hepta.background.PublicPermissionControllerUi$Session|<init>|",
            "org.trillionnium.hepta.background.PublicPermissionControllerUi$Task|<init>|",
            "org.trillionnium.hepta.background.PublicPermissionControllerUi|<init>|access$000|bind|fromMainActivityButton|need|"
        };
        private static boolean compiledSourceMethod(String type,String method){
            if(type==null||method==null)return false;
            String prefix=type+"|",member="|"+method+"|";
            for(String row:SOURCE_METHODS)if(row.startsWith(prefix)&&row.contains(member))return true;
            return false;
        }
        private static java.util.Map<String,Object> sourceLocations(Throwable error,Throwable last){
            return sourceLocations(error,last,4);
        }
        private static java.util.Map<String,Object> sourceLocations(Throwable error,Throwable last,int frameLimit){
            final int scanLimit=frameLimit==32?64:32;
            java.util.List<java.util.Map<String,Object>> frames=new java.util.ArrayList<java.util.Map<String,Object>>();
            java.util.Set<String> seen=new java.util.LinkedHashSet<String>();
            boolean readFailed=false,scanTruncated=false;
            Throwable[] originals=last==error?new Throwable[]{error}:new Throwable[]{last,error};
            for(int which=0;which<originals.length&&frames.size()<frameLimit;which++){
                Throwable original=originals[which];if(original==null)continue;
                StackTraceElement[] stack;
                try{stack=original.getStackTrace();}catch(Throwable unavailable){readFailed=true;continue;}
                if(stack==null){readFailed=true;continue;}
                scanTruncated|=stack.length>scanLimit;
                for(int i=0;i<stack.length&&i<scanLimit&&frames.size()<frameLimit;i++){
                    StackTraceElement frame=stack[i];if(frame==null)continue;
                    String type=frame.getClassName(),method=frame.getMethodName();int line=frame.getLineNumber();
                    if(!compiledSourceMethod(type,method)||line<=0||line>100000)continue;
                    String identity=type+"|"+method+"|"+line;if(!seen.add(identity))continue;
                    java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>();
                    row.put("class",type);row.put("method",method);row.put("line",line);
                    row.put("exception_role",original==error?"first_exception":"last_bounded_cause");
                    frames.add(java.util.Collections.unmodifiableMap(row));
                }
            }
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.broker-operation-source-locations.v1");
            out.put("frames",java.util.Collections.unmodifiableList(frames));
            out.put("frame_limit",frameLimit);out.put("scan_limit_per_exception",scanLimit);
            out.put("frame_limit_reached",frames.size()==frameLimit);out.put("scan_truncated",scanTruncated);
            out.put("source_frame_read_failed",readFailed);out.put("compiled_source_methods_only",true);
            out.put("raw_stack_recorded",false);out.put("exception_messages_recorded",false);
            out.put("file_paths_recorded",false);out.put("grants_authority",false);
            return java.util.Collections.unmodifiableMap(out);
        }

        enum Phase {
            FRAMEWORK_SELECTION, FRAMEWORK_PREFLIGHT, FRAMEWORK_READ,
            SCREEN_LEASE, PERSONAL_TASK_LOCATION, TASK_LOCATION_CENSUS, NOTES_FRAME_AND_CUSTODY
        }
        private java.util.Map<String,Object> first;
        private java.util.Map<String,Object> firstReadSourceLocations;
        private java.util.Map<String,Object> firstTaskCurrentRead;
        /** Fixed scalar/hash fields and at most sixteen numeric task IDs. No
         * exception message, raw tree, user text or serialized capability. */
        synchronized void recordTaskCurrentRead(ProfileTaskFragments.CurrentReadChanged changed,boolean replacementStarted){
            if(firstTaskCurrentRead!=null)return;
            java.util.Map<String,Object> source=changed.evidence();
            java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>();
            row.put("schema","hepta.task-location-current-read-rejection.v1");
            for(String name:new String[]{"recents_sha256","activity_sha256","started_elapsed_ms",
                    "finished_elapsed_ms","original_deadline_elapsed_ms"})row.put(name,source.get(name));
            java.util.List<?> ids=(java.util.List<?>)source.get("changed_task_ids");
            row.put("changed_task_count",ids.size());
            row.put("changed_task_ids",java.util.Collections.unmodifiableList(new java.util.ArrayList<Object>(ids.subList(0,Math.min(16,ids.size())))));
            row.put("task_id_limit",16);row.put("task_ids_truncated",ids.size()>16);
            row.put("one_complete_replacement_started",replacementStarted);
            row.put("replacement_result_claimed",false);row.put("sample_admitted",false);
            row.put("input_replayed",false);row.put("deadline_extended",false);
            row.put("grants_input_or_cleanup_authority",false);
            firstTaskCurrentRead=java.util.Collections.unmodifiableMap(row);
        }

        /** Fixed labels already emitted by the unchanged owned boot reader.
         * This diagnostic is never an identity, action or cleanup proof. */
        private static String bootReadFailureCode(Throwable failure){
            if(!(failure instanceof IOException))return null;
            String code=failure.getMessage();if(code==null)return null;
            switch(code){
                case "RECOVERY_BOOT_DEADLINE":
                case "RECOVERY_BOOT_OWNER_UNAVAILABLE":
                case "RECOVERY_BOOT_PROCESS_MISSING":
                case "RECOVERY_BOOT_EXIT":
                case "RECOVERY_BOOT_OUTPUT_INCOMPLETE":
                case "RECOVERY_BOOT_OUTPUT_FAILED":
                case "RECOVERY_BOOT_CHILD_EXIT_UNKNOWN":
                case "RECOVERY_BOOT_OWNER_CHANGED":
                case "RECOVERY_BOOT_INTEGER":
                case "RECOVERY_BOOT_INTEGER_RANGE":
                case "RECOVERY_BOOT_OUTPUT_BOUND":return code;
                default:return null;
            }
        }
        /** Typed fixed refusals from the unchanged observational read gate.
         * No arbitrary message is parsed and no authority is supplied. */
        private static String profilePolicyRefusalCode(Throwable failure){
            if(!(failure instanceof ProfileTaskPolicy.Refusal))return null;
            String code=((ProfileTaskPolicy.Refusal)failure).code;
            if(code==null)return null;
            switch(code){
                case "PROFILE_READ_GATE_BINDING":
                case "PROFILE_MONITOR_NOT_READY":
                case "PROFILE_MONITOR_CLOCK_INVALID":
                case "PROFILE_MONITOR_THREAD_CHANGED":
                case "PROFILE_MONITOR_LIFETIME_CHANGED":
                case "PROFILE_MONITOR_READ_DEADLINE":return code;
                default:return null;
            }
        }
        /** A closed vocabulary only; no arbitrary exception message is retained. */
        private static String frameworkReadCode(Throwable failure){
            if(!(failure instanceof IOException))return null;
            String code=failure.getMessage();if(code==null)return null;
            switch(code){
                case "FRAMEWORK_DUMP_SLOT_DEADLINE":
                case "PUBLIC_TASK_LOCATION_ROOT_QUERY_INCOMPLETE":
                case "PUBLIC_TASK_LOCATION_CHILD_ARRAYS_UNAVAILABLE":
                case "PUBLIC_TASK_LOCATION_CHILD_BOUNDS_UNAVAILABLE":
                case "PROFILE_ROOT_QUERY_INCOMPLETE":
                case "PROFILE_CHILD_ARRAYS_UNAVAILABLE":
                case "PROFILE_CHILD_BOUNDS_UNAVAILABLE":
                case "OWNED_TASK_FIELD_NOT_INTEGER":
                case "PROFILE_RECENTS_DEADLINE":
                case "PROFILE_ACTIVITIES_DEADLINE":return code;
                default:return null;
            }
        }
        synchronized void record(Phase phase,Exception error,long now) {
            if(first!=null)return;
            if(phase==Phase.TASK_LOCATION_CENSUS&&error instanceof ProfileTaskFragments.CurrentReadChanged)
                recordTaskCurrentRead((ProfileTaskFragments.CurrentReadChanged)error,false);
            Throwable cause=error;int wrappers=0;
            while(cause instanceof InvocationTargetException&&wrappers<8){
                Throwable next=((InvocationTargetException)cause).getTargetException();
                if(next==null||next==cause)break;
                cause=next;wrappers++;
            }
            java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>();
            row.put("phase",phase==null?"UNKNOWN":phase.name());
            row.put("observed_elapsed_ms",now);
            row.put("exception_class",className(error));
            row.put("cause_class",className(cause));
            row.put("reflection_wrapper_count",wrappers);
            row.put("category",category(cause));
            // The existing phase covers both typed task rows and subsequent
            // identity dumps. Keep bounded source locations for their failures.
            Throwable last=cause;
            java.util.Set<Throwable> seen=java.util.Collections.newSetFromMap(
                    new java.util.IdentityHashMap<Throwable,Boolean>());
            seen.add(last);
            for(int depth=0;depth<8;depth++){
                Throwable next=last.getCause();
                if(next==null||!seen.add(next))break;last=next;
            }
            String readCode=frameworkReadCode(last);
            if(readCode==null)readCode=frameworkReadCode(cause);
            row.put("framework_read_failure_code",readCode);
            String policyCode=profilePolicyRefusalCode(cause);
            if(policyCode==null)policyCode=profilePolicyRefusalCode(last);
            if(policyCode!=null)row.put("profile_policy_refusal_code",policyCode);
            first=java.util.Collections.unmodifiableMap(row);
            firstReadSourceLocations=sourceLocations(error,last);
        }
        /** Typed monitor diagnostics only; no exception message or raw task body. */
        synchronized void record(Phase phase,Exception error,long now,ProfileTaskPolicy.MonitorRead monitor){
            if(first!=null)return;
            record(phase,error,now);
            java.util.Map<String,Object> row=new java.util.LinkedHashMap<String,Object>(first);
            Throwable cause=error;int wrappers=0;
            while(cause instanceof InvocationTargetException&&wrappers++<8){
                Throwable next=((InvocationTargetException)cause).getTargetException();
                if(next==null||next==cause)break;cause=next;
            }
            String typed=cause instanceof ProfileTaskPolicy.Refusal?((ProfileTaskPolicy.Refusal)cause).code:null;
            row.put("profile_refusal_code",typed!=null&&typed.matches("PROFILE_[A-Z0-9_]{1,96}")?typed:null);
            row.put("monitor_read",monitor==null?null:monitor.evidence());
            first=java.util.Collections.unmodifiableMap(row);
        }
        synchronized java.util.Map<String,Object> evidence(){
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            out.put("schema","hepta.public-policy-diagnostics.v1");
            out.put("first_failure",first);
            out.put("first_failure_source_locations",firstReadSourceLocations);
            if(firstTaskCurrentRead!=null)out.put("first_current_task_read_rejection",firstTaskCurrentRead);
            out.put("diagnostics_grant_authority",false);
            out.put("provides_cleanup_proof",false);
            return java.util.Collections.unmodifiableMap(out);
        }
        synchronized String summary(){
            if(first==null)return "";
            String phase=(String)first.get("phase"),category=(String)first.get("category");
            String stage;
            switch(phase){
                case "FRAMEWORK_PREFLIGHT":stage="后台显示启动检查";break;
                case "FRAMEWORK_READ":stage="后台显示策略读回";break;
                case "SCREEN_LEASE":stage="后台屏幕租约";break;
                case "PERSONAL_TASK_LOCATION":stage="应用任务位置检查";break;
                case "TASK_LOCATION_CENSUS":stage="后台任务隔离检查";break;
                case "NOTES_FRAME_AND_CUSTODY":stage="笔记任务读回";break;
                default:stage="后台策略检查";
            }
            String reason;
            switch(category){
                case "PUBLIC_SCREEN_NOT_ON":reason="后台屏幕未保持亮屏";break;
                case "PUBLIC_SCREEN_LEASE_NOT_HELD":reason="后台屏幕租约未持有";break;
                case "PUBLIC_SCREEN_LEASE_RETIRED":reason="后台屏幕租约已终止";break;
                case "PUBLIC_SCREEN_LIFETIME_IDENTITY_CHANGED":reason="后台屏幕身份发生变化";break;
                case "FRAMEWORK_PERMISSION_DENIED":reason="系统权限检查拒绝";break;
                case "FRAMEWORK_API_UNAVAILABLE":reason="所需系统接口不可用";break;
                case "FRAMEWORK_REFLECTION_ACCESS_DENIED":reason="系统接口访问被拒绝";break;
                case "FRAMEWORK_TIMEOUT":reason="系统读取超时";break;
                case "WRAPPED_POLICY_REFUSAL":reason="系统读回未满足隔离规则";break;
                case "IO_FAILURE":reason="系统读取失败";break;
                case "FRAMEWORK_STATE_UNAVAILABLE":reason="系统状态不可用";break;
                case "LOCAL_CHECK_REFUSED":reason="本地状态检查未通过";break;
                case "FRAMEWORK_ARGUMENT_REJECTED":reason="系统接口拒绝参数";break;
                default:reason="系统检查发生异常";
            }
            return stage+"未通过："+reason+"（"+phase+" / "+category+"）。";
        }
        private static String className(Throwable error){
            if(error==null)return "UNKNOWN";
            String name=error.getClass().getName();
            return name.length()<=192&&name.matches("[A-Za-z_$][A-Za-z0-9_$]*(\\.[A-Za-z_$][A-Za-z0-9_$]*)*")
                    ?name:"OTHER_EXCEPTION_CLASS";
        }
        /** Only fixed creation sites in the unchanged, pinned retained-read sources.
         * Unknown sites keep their original category. No message or file path is read. */
        private static boolean localCheckRefused(Throwable error){
            if(error==null||error.getClass()!=IllegalArgumentException.class)return false;
            StackTraceElement[] stack;
            try{stack=error.getStackTrace();}catch(Throwable unavailable){return false;}
            if(stack==null||stack.length==0||stack[0]==null)return false;
            StackTraceElement top=stack[0];String type=top.getClassName(),method=top.getMethodName();int line=top.getLineNumber();
            return "org.trillionnium.hepta.background.PublicRetiredForeignObservation".equals(type)
                    &&"need".equals(method)&&line==26
                    ||"org.trillionnium.hepta.background.PublicRetiredForeignReader".equals(type)
                    &&"dump".equals(method)&&(line==85||line==86);
        }
        private static String category(Throwable error){
            if(error instanceof BrokerProtocol.Refusal)return "WRAPPED_POLICY_REFUSAL";
            if(error instanceof SecurityException)return "FRAMEWORK_PERMISSION_DENIED";
            if(error instanceof NoSuchFieldException||error instanceof NoSuchMethodException||error instanceof ClassNotFoundException)
                return "FRAMEWORK_API_UNAVAILABLE";
            if(error instanceof IllegalAccessException)return "FRAMEWORK_REFLECTION_ACCESS_DENIED";
            if(error instanceof java.util.concurrent.TimeoutException)return "FRAMEWORK_TIMEOUT";
            if(error instanceof IOException){
                // Compare only fixed public policy tokens; never retain arbitrary exception text.
                String reason=error.getMessage();
                if("PUBLIC_SCREEN_NOT_ON".equals(reason))return "PUBLIC_SCREEN_NOT_ON";
                if("PUBLIC_SCREEN_LEASE_NOT_HELD".equals(reason))return "PUBLIC_SCREEN_LEASE_NOT_HELD";
                if("PUBLIC_SCREEN_LEASE_RETIRED".equals(reason))return "PUBLIC_SCREEN_LEASE_RETIRED";
                if("PUBLIC_SCREEN_LIFETIME_IDENTITY_CHANGED".equals(reason))return "PUBLIC_SCREEN_LIFETIME_IDENTITY_CHANGED";
                return "IO_FAILURE";
            }
            if(error instanceof IllegalStateException)return "FRAMEWORK_STATE_UNAVAILABLE";
            if(error instanceof IllegalArgumentException)return localCheckRefused(error)?"LOCAL_CHECK_REFUSED":"FRAMEWORK_ARGUMENT_REJECTED";
            if(error instanceof RuntimeException)return "FRAMEWORK_RUNTIME_FAILURE";
            return "FRAMEWORK_CHECKED_FAILURE";
        }
    }

    private static String code(Throwable error) {
        while (error instanceof InvocationTargetException && ((InvocationTargetException) error).getCause() != null)
            error = ((InvocationTargetException) error).getCause();
        if (error instanceof BrokerProtocol.Refusal) return ((BrokerProtocol.Refusal) error).code;
        if (error instanceof InputChannelIsolation.Refusal) return ((InputChannelIsolation.Refusal) error).code;
        if (error instanceof BackgroundOwnedSingleTask.Refusal) return ((BackgroundOwnedSingleTask.Refusal) error).code;
        if (error instanceof ProfileTaskPolicy.Refusal) return ((ProfileTaskPolicy.Refusal) error).code;
        if (error instanceof SecurityException) return "FRAMEWORK_PERMISSION_DENIED";
        if (error instanceof NoSuchFieldException || error instanceof NoSuchMethodException || error instanceof ClassNotFoundException)
            return "FRAMEWORK_API_UNAVAILABLE";
        if (error instanceof IOException) {
            String message=error.getMessage();
            if(message!=null&&message.matches("PROFILE_[A-Z0-9_]{1,96}"))return message;
            return "TRANSPORT_IO_ERROR";
        }
        return "FRAMEWORK_OPERATION_FAILED";
    }

    // Only the original explicit-readonly wire domain receives this live owner.
    private void initializeExplicitUnlaunched032(){
        if(explicitReadOnlyUnlaunchedCleanup032!=null)
            throw new IllegalStateException("EXPLICIT_UNLAUNCHED_CLEANUP_OWNER_REBOUND");
        if(!config.generalAppLease&&config.protocolVersion()==BrokerProtocol.EXPLICIT_PROFILE_READONLY_VERSION
                &&config.publicOwnGroupScope!=null&&config.profileTarget!=null
                &&config.profileTarget.profile.userId==10&&config.retainedCleanupTokenSha256!=null)
            explicitReadOnlyUnlaunchedCleanup032=new ExplicitReadOnlyUnlaunchedDisplayCleanup(config,profileCustody,SystemClock::elapsedRealtime);
    }
    private void markExplicitLaunch032(){
        if(explicitReadOnlyUnlaunchedCleanup032!=null)explicitReadOnlyProfileLaunchAttempted032=true;
    }
    private ExplicitReadOnlyUnlaunchedDisplayCleanup.State explicitUnlaunchedCleanupState032(){
        return new ExplicitReadOnlyUnlaunchedDisplayCleanup.State(
            new GeneralAppRetainedAbsence.State(publicAdmissionRetired.get(),closing.get(),serve,createInFlight,
                effectInFlight,cleanupStarted.get()&&cleanupDone.getCount()==0,
                profileOwnedTask==null&&contactsReadOnlyGroup==null,!explicitReadOnlyProfileLaunchAttempted032,
                profilePlatform==null&&!profilePreparing&&!profileRequestDispatched,
                "CLEANUP_UNKNOWN".equals(state)&&profileCustody.unknownRetained(),
                virtual==publicCreateReturnedHandle,publicSurfaceRetirement.generalAbsenceMaySeal(),
                publicSurfaceRetirement.generalAbsenceSealed(),publicProfileHistory!=null,displayId,profileDisplayReleaseAttempted),
            retainedWatchdogHoldPublished,publicSurfaceRetirement.originalDetachCompleted(),
            publicOwnGroupFramework!=null&&publicOwnGroupFramework.hasFrozenIdentity(),
            virtual!=null&&virtual==publicCreateReturnedHandle);
    }
    private static void runRetainedProfileOrExplicit032(RetainedProfileCleanupAttempt attempt,
            RetainedProfileCleanupAttempt.Work original,BackgroundDisplayBroker owner)throws Exception{
        if(attempt!=owner.retainedCleanupAttempt)throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_ATTEMPT_REBOUND");
        if(owner.explicitReadOnlyUnlaunchedCleanup032!=null&&!owner.explicitReadOnlyProfileLaunchAttempted032
                &&owner.profileOwnedTask==null&&owner.contactsReadOnlyGroup==null)
            attempt.runExplicitUnlaunched032(owner.explicitReadOnlyUnlaunchedCleanup032,owner::cleanupExplicitUnlaunchedDisplay032);
        else attempt.run(original);
    }
    private void completeExplicitUnlaunched032(){
        ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof proof=retainedCleanupAttempt.completedExplicitUnlaunchedProof032();
        if(proof!=null)profileCustody.retainedExplicitUnlaunchedObservedAbsent032(explicitReadOnlyUnlaunchedCleanup032,proof);
    }
    private ExplicitReadOnlyUnlaunchedDisplayCleanup.Proof cleanupExplicitUnlaunchedDisplay032(
            final BrokerProtocol.RetainedCleanupRequest request)throws Exception{
        if(explicitReadOnlyUnlaunchedCleanup032==null)throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_DOMAIN_REQUIRED");
        retainedReadDeadline.set(request.deadline);
        try{
            synchronized(dispatchGate){
                final VirtualDisplay exact=virtual;
                final PublicOwnGroupFramework framework=publicOwnGroupFramework;
                final PublicProfileRecentHistory.Baseline originalHistory=publicProfileHistory;
                final int originalDisplay=displayId;final String originalName=displayName;
                final PublicProfileRecentHistory.Snapshot[] histories=new PublicProfileRecentHistory.Snapshot[4];
                final int[] observed={0};
                return explicitReadOnlyUnlaunchedCleanup032.cleanup(request,new ExplicitReadOnlyUnlaunchedDisplayCleanup.Probe(){
                    public ExplicitReadOnlyUnlaunchedDisplayCleanup.State state()throws Exception{
                        if(exact==null||exact!=virtual||exact!=publicCreateReturnedHandle
                                ||framework==null||framework!=publicOwnGroupFramework
                                ||originalHistory==null||originalHistory!=publicProfileHistory
                                ||displayId!=originalDisplay||!originalName.equals(displayName))
                            throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_ORIGINAL_OBJECT_CHANGED");
                        return explicitUnlaunchedCleanupState032();
                    }
                    public String originalHistorySha256()throws Exception{
                        return ProfileIdentity.sha(PublicProfileBusinessAbsenceRecovery.canonical(
                                new JSONObject(originalHistory.evidence())));
                    }
                    public JSONObject sample(long deadline,boolean after)throws Exception{
                        if(observed[0]>=histories.length||after!=(observed[0]>=2))
                            throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_SAMPLE_REPLAY");
                        JSONObject out=generalUnlaunchedCleanupSample(deadline,histories,observed[0],after);
                        observed[0]++;return out;
                    }
                    public void requireCurrentHistoryPair(int first,int last,long age)throws Exception{
                        if(first!=0||last<1||last>=observed[0]||histories[first]==null||histories[last]==null)
                            throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_CURRENT_HISTORY_PAIR");
                        PublicProfileRecentHistory.Baseline.requireUnlaunchedCurrentPair(histories[first],histories[last],age);
                    }
                    public void releaseOriginalHandle(long sampleStarted,long deadline,
                            ExplicitReadOnlyUnlaunchedDisplayCleanup.ApiEntry entry)throws Exception{
                        if(deadline!=request.deadline||entry==null)throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_RELEASE_CONTEXT");
                        state().require(false,false);framework.requireRetiredDestroyHandle(originalDisplay,originalName);
                        state().require(false,false);
                        long now=SystemClock.elapsedRealtime();
                        if(now<sampleStarted||now-sampleStarted>=1500||now>=deadline)
                            throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_FINAL_CENSUS_STALE");
                        entry.beforeCall();
                        profileDisplayReleaseAttempted=true;exact.release();entry.returned();
                        if(surfaceReader!=null)surfaceReader.close();
                        if(displayThread!=null)displayThread.quitSafely();
                    }
                    public void sealAfterCurrentDisplayAbsence(long deadline)throws Exception{
                        while(true){
                            state().require(profileDisplayReleaseAttempted,false);
                            JSONObject census=generalUnlaunchedCleanupDisplayCensus(deadline);
                            if(!census.getBoolean("present"))break;
                            if(SystemClock.elapsedRealtime()>=deadline)throw new IOException("EXPLICIT_UNLAUNCHED_CLEANUP_DISPLAY_STILL_PRESENT");
                            Thread.sleep(20);
                        }
                        state().require(profileDisplayReleaseAttempted,false);
                        publicSurfaceRetirement.sealGeneralAbsence();
                        state().require(profileDisplayReleaseAttempted,true);
                    }
                    public void pause()throws Exception{Thread.sleep(20);}
                });
            }
        }finally{retainedReadDeadline.remove();}
    }

}
