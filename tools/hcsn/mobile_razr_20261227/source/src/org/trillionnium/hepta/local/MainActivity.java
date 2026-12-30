package org.trillionnium.hepta.local;

import org.trillionnium.hepta.background.GeneralAppBudget;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.os.Bundle;
import android.provider.Settings;
import android.graphics.Typeface;
import android.view.View;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import android.util.AtomicFile;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

/** Visible owner task UI, application-owned session, and explicit local model diagnostics. */
public class MainActivity extends Activity implements LocalTaskSession.Listener,BackgroundPermissionSession.Listener,LocalModelSettings.Listener,LocalModelImport.Listener,ExplicitAgentSession.Listener,ExplicitReadOnlySession.Listener,GeneralAppSession.Listener,ContactsModelReadSession.Listener {
    private boolean controlUiReady;
    private boolean recoveryOnlyMode;
    private GeneralAppRecoveryUi recoveryOnlyUi;
    protected boolean recoveryOnlyEntryAllowed(){return false;}
    final boolean recoveryControllerCurrent(){return recoveryOnlyMode&&recoveryOnlyEntryAllowed()&&controllerIdentityCurrent();}
    /** Entry validation creates no task, input, permission or cleanup authority. */
    protected void validateControllerEntry(Bundle state)throws Exception{}
    protected boolean controllerEntryCurrent(){return true;}
    protected boolean acceptControllerIntent(Intent intent){return true;}
    private boolean controlUiCurrent(){return !recoveryOnlyMode&&controllerIdentityCurrent();}
    private boolean controllerIdentityCurrent(){
        if(!controlUiReady)return false;
        if(controllerEntryCurrent())return true;
        controlUiReady=false;
        if(recoveryOnlyUi!=null)recoveryOnlyUi.stop();
        automaticInputChanged();detachControlUi();
        TextView message=new TextView(this);message.setText("后台控制界面的任务或显示身份已变化，请重新打开后台空间。");
        setContentView(message);return false;
    }
    @Override public boolean dispatchTouchEvent(android.view.MotionEvent event){return (recoveryOnlyMode?recoveryControllerCurrent():controlUiCurrent())?super.dispatchTouchEvent(event):true;}
    @Override public boolean dispatchGenericMotionEvent(android.view.MotionEvent event){return (recoveryOnlyMode?recoveryControllerCurrent():controlUiCurrent())?super.dispatchGenericMotionEvent(event):true;}
    @Override public boolean dispatchKeyEvent(android.view.KeyEvent event){return (recoveryOnlyMode?recoveryControllerCurrent():controlUiCurrent())?super.dispatchKeyEvent(event):true;}
    private LocalModelEngine engine;
    private LocalModelSettings modelSettings;
    private LocalModelImport modelImport;
    private Button importLocalModel,importStagedModel,cancelModelImport,cleanupMini5Staging;
    private TextView localModelImportState;
    private String pendingImportAsset;
    private static final int MODEL_FILE_REQUEST=8461;
    private Button chooseLocalModel,restoreLocalModel;
    private TextView localModelSettingsState;
    private LocalTaskSession tasks;
    private MobiMindModelEngine visualDiagnostic;
    private UiVenusModelEngine uiVenusDiagnostic;
    private Mobi048AppModelEngine mobi048Diagnostic;
    private Button runMobi048,acknowledgeMobi048;
    private TextView mobi048RecoveryState;
    private android.app.AlertDialog mobi048RecoveryDialog;
    private TextView mobi048ProbeOutput;
    private String lastShownMobi048ProbeId;
    private Qwen4AppModelEngine qwen4Diagnostic;
    private GuiOwlModelOnlySession guiOwlModelOnly;
    private LocalToolBenchmarkSession localToolBenchmark;
    private Button runLocalToolBenchmark,runLocalToolBenchmarkReverse,stopLocalToolBenchmark,recoverLocalToolBenchmark;
    private TextView localToolBenchmarkState;
    private String localToolBenchmarkFeedback;
    private Button runGuiOwlModelOnly,stopGuiOwlModelOnly;
    private TextView guiOwlModelOnlyState;
    private String guiOwlModelOnlyFeedback;
    private Button runLiteRt2k,runLiteRt4k,runLiteRt8k,stopLiteRtQualification;
    private TextView liteRtQualificationState;
    private LiteRt021ModelOnlyQualification.Handle liteRtQualification;
    private String liteRtQualificationFeedback="仅验证内置模型推理与退出，不执行应用任务。";
    private Button runQwen4,cancelQwen4,acknowledgeQwen4;
    private TextView qwen4RecoveryState,qwen4ProbeOutput;
    private android.app.AlertDialog qwen4RecoveryDialog;
    private String lastShownQwen4ProbeId;
    private BackgroundPermissionSession backgroundPermission;
    private Button prepareBackgroundPermission,openRootManager;
    private TextView backgroundPermissionState;
    private LinearLayout profilePermissionCard;
    private TextView profilePermissionMessage;
    private Button denyProfilePermission;
    private HeptaAccessibilityService profilePermissionService;
    private ProfilePermissionUiSession.Presentation shownProfilePermission;
    private final ProfilePermissionUiSession.Listener profilePermissionChanged=new ProfilePermissionUiSession.Listener(){
        public void onPermissionUiChanged(){if(accessibilityUiStarted&&!isFinishing()&&!isDestroyed())refreshProfilePermission();}
    };
    private TextView backgroundSummary,modelDiagnostics,taskDiagnostics;
    private EditText taskInput, probePrompt;
    private TextView modelIdentity, modelInfo, taskState, taskLog, taskResult, probeOutput;
    private TextView prefillDiagnosticState,prefillDiagnosticEvidence;
    private Button prefillDiagnosticDetails;
    private final java.util.List<Button> prefillDiagnosticButtons=new java.util.ArrayList<Button>();
    private boolean prefillDiagnosticPending;
    private String prefillDiagnosticFeedback="预填充数值诊断尚未运行。此区状态独立于应用任务；数值一致性尚未比较。";
    private TextView taskAuthorizationInfo;
    private boolean accessibilityUiStarted;
    private boolean ownerCleanupFeedbackPending;
    private LinearLayout recoveryCard;
    private TextView recoveryTitle,recoveryMessage;
    private String recoveryUiFeedback;
    private boolean cachedModelFilePresent;
    private final Runnable accessibilityConnectionChanged=new Runnable(){
        @Override public void run(){
            if(accessibilityUiStarted&&!isFinishing()&&!isDestroyed())refresh();
        }
    };
    private CheckBox backgroundMode,independentProfileDisplay,independentPersonalDisplay;
    private String backgroundDisplayPreferenceError;
    private Button pickBackgroundApps,pickProfileTarget,cleanupBackground;
    private boolean profileCatalogueLoading;
    private ExplicitReadOnlySession explicitReadOnly;
    private ContactsModelReadSession contactsModelRead;
    private Button runContactsModelRead,recoverContactsModelRead;
    private TextView contactsModelReadState;
    private ExplicitAgentSession explicitAgent;
    @Override protected void onPause(){if(manualCtripLoginUi!=null)manualCtripLoginUi.foreground(false);super.onPause();}
    private GeneralAppSession generalApp;
    private ManualCtripLoginUi manualCtripLoginUi;
    private GeneralAppNoteResultUi noteResults;
    private GeneralAppPreferences.Selection generalSelection;
    private CheckBox generalAppMode;
    private Button chooseGeneralApp,recoverGeneralApp,chooseGeneralBudget,showGeneralAppHistory;
    private boolean generalAppHistoryExpanded;
    private boolean generalBudgetWriteFailed;
    private final Runnable generalRecoveryExpiryRefresh=()->{
        if(accessibilityUiStarted&&controlUiCurrent()&&!isFinishing()&&!isDestroyed())refresh(false);
    };
    private TextView generalAppState,generalAppHelp,generalAppSelection;
    private LinearLayout generalTaskCard;
    private TextView generalTaskTitle,generalTaskSummary,generalTaskContext;
    private Button generalTaskDetails;
    private String generalTaskDetailText;
    private long generalChoiceEpoch;
    private final GeneralCatalogueReads generalCatalogueReads=new GeneralCatalogueReads();
    private String generalFeedback;
    private GeneralAppStartAttempt generalStartAttempt;
    private String generalAttemptFeedback;
    private AlertDialog generalConfirmationDialog;
    private GeneralAppConfirmation shownGeneralConfirmation;
    private Button runExplicitAgent,recoverExplicitAgent;
    private TextView explicitAgentState;
    private ExplicitProfilePreferences.Selection explicitSelection;
    private Button chooseExplicitApp,viewExplicitApp,recoverExplicitApp;
    private Button viewXiaomiHome;private long xiaomiHomeRequestEpoch;
    private TextView explicitAppState;
    private long explicitChoiceEpoch;
    private String explicitChoiceFeedback;
    private Spinner initialBackgroundApp;
    private TextView backgroundChoiceState,backgroundInitialLabel;
    private BackgroundUiPreferences.Selection rememberedBackgroundSelection;
    private String backgroundModePreferenceError,backgroundSelectionPreferenceError;
    private boolean backgroundInitialChoicePending;
    private CheckBox automaticTargetMode;
    private Button pickAutomaticTargets,pickAutomaticInstance;
    private BackgroundAutoTargetPreferences.Snapshot automaticTargets;
    private BackgroundAutoTargetResolver.Resolution automaticResolution;
    private String automaticTargetsError,automaticInstanceChoice,automaticStartFeedback,automaticStartDiagnostics;
    private long automaticUiEpoch;
    private AutomaticStartSession automaticStarts;
    private final java.util.Map<String,String> backgroundAppLabels=new java.util.TreeMap<String,String>();
    private final java.util.Set<String> backgroundPackages=new java.util.TreeSet<String>();
    private final java.util.List<String> backgroundInitialPackages=new java.util.ArrayList<String>();
    private TextView visualProbeOutput;
    private TextView uiVenusProbeOutput;
    private LinearLayout diagnostics;
    private Button startTask, stopTask, runText, acknowledgeInterruption, accessibility;
    private TextView startReadinessTitle,startReadinessMessage;
    private Button showStartReadiness;
    private TaskStartReadiness startReadiness;
    private View generalReadinessTarget;
    private boolean generalReadinessDiagnostics;
    private String lastShownProbeId;
    private QualificationScope.Launch scopeLaunch=QualificationScope.Launch.normal();
    private String scopeLaunchError;
    private static final String SCOPE_INTENT_CONSUMED="hepta_scope_prefill_consumed";
    private String lastShownVisualProbeId;
    private String lastShownUiVenusProbeId;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        try{
            recoveryOnlyMode=GeneralAppRecoveryUi.requested(getIntent(),state);
            validateControllerEntry(state);controlUiReady=true;
            if(recoveryOnlyMode){
                if(!recoveryOnlyEntryAllowed())throw new IllegalArgumentException("RECOVERY_BACKGROUND_ENTRY_REQUIRED");
                recoveryOnlyUi=new GeneralAppRecoveryUi(this,getIntent(),state);return;
            }
        }
        catch(Exception rejected){
            controlUiReady=false;
            TextView message=new TextView(this);message.setText("后台控制入口身份无法确认，未启动任务。");
            setContentView(message);return;
        }
        LocalProbeApplication app=(LocalProbeApplication)getApplication();
        engine=app.modelEngine();tasks=app.taskSession();visualDiagnostic=app.mobiMindDiagnostic();
        backgroundPermission=app.backgroundPermissionPreparation();modelSettings=app.modelSettings();automaticStarts=app.automaticStarts();
        uiVenusDiagnostic=app.uiVenusDiagnostic();modelImport=app.modelImport();
        mobi048Diagnostic=app.mobi048Diagnostic();
        qwen4Diagnostic=app.qwen4Diagnostic();
        guiOwlModelOnly=app.guiOwlModelOnly();
        localToolBenchmark=app.localToolBenchmark();
        explicitReadOnly=app.explicitReadOnlySession();explicitAgent=app.explicitAgentSession();generalApp=app.generalAppSession();
        contactsModelRead=app.contactsModelReadSession();
        try{generalSelection=GeneralAppPreferences.load(this);}catch(Exception invalid){generalFeedback="请重新选择通用任务的工作资料应用。";}
        try{explicitSelection=ExplicitProfilePreferences.load(this);}catch(Exception invalid){explicitChoiceFeedback="请重新选择工作资料应用。";}
        pendingImportAsset=state==null?null:state.getString("pending_model_import_asset");
        LinearLayout screen=new LinearLayout(this);screen.setOrientation(LinearLayout.VERTICAL);
        getWindow().setDecorFitsSystemWindows(false);
        getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        screen.setOnApplyWindowInsetsListener((view,insets)->{
            android.graphics.Insets safe=insets.getInsets(android.view.WindowInsets.Type.systemBars()
                    |android.view.WindowInsets.Type.displayCutout()|android.view.WindowInsets.Type.ime());
            view.setPadding(safe.left,safe.top,safe.right,safe.bottom);return insets;
        });
        ScrollView outer=new ScrollView(this);outer.setFillViewport(true);
        screen.addView(outer,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout taskControls=new LinearLayout(this);taskControls.setOrientation(LinearLayout.VERTICAL);
        taskControls.setPadding(dp(16),dp(6),dp(16),dp(8));
        screen.addView(taskControls,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);
        int pad=dp(16);page.setPadding(pad,pad,pad,pad);outer.addView(page);
        TextView title=text("Hepta",25);page.addView(title);
        page.addView(text("用手机本地模型理解指令并操作应用",15));
        LinearLayout readinessCard=new LinearLayout(this);readinessCard.setOrientation(LinearLayout.VERTICAL);
        readinessCard.setPadding(dp(12),dp(8),dp(12),dp(8));readinessCard.setBackgroundColor(0xffeef5f9);
        startReadinessTitle=text("",17);startReadinessMessage=text("",13);
        readinessCard.addView(startReadinessTitle);readinessCard.addView(startReadinessMessage);
        showStartReadiness=button("查看下一步");readinessCard.addView(showStartReadiness);
        showStartReadiness.setOnClickListener(v -> revealStartReadiness());page.addView(readinessCard);
        LinearLayout setupCard=new LinearLayout(this);setupCard.setOrientation(LinearLayout.VERTICAL);
        setupCard.setPadding(dp(12),dp(8),dp(12),dp(8));
        setupCard.addView(text("后台运行准备",16));
        setupCard.addView(text("Hepta 需要本机后台权限。通用任务使用工作资料中的应用，请保持工作资料启用，并在该资料内登录需要使用的应用。开始任务时会检查当前条件。",12));
        Button manualLogin=button("打开携程后台手动登录");setupCard.addView(manualLogin);
        manualLogin.setOnClickListener(v->{
            if(!controlUiCurrent()||!hasWindowFocus()||!manualLogin.isShown())return;
            if(manualCtripLoginUi!=null&&manualCtripLoginUi.showing())return;
            try{
                manualCtripLoginUi=new ManualCtripLoginUi(this,generalApp,()->controlUiCurrent());
                manualCtripLoginUi.open();
            }catch(Exception failure){generalFeedback="后台登录未开始："+HeptaAccessibilityService.message(failure);refresh(false);}
        });
        page.addView(setupCard);
        recoveryCard=new LinearLayout(this);recoveryCard.setOrientation(LinearLayout.VERTICAL);
        recoveryCard.setPadding(dp(12),dp(10),dp(12),dp(10));recoveryCard.setBackgroundColor(0xfffff3df);
        recoveryTitle=text("",17);recoveryMessage=text("",13);
        recoveryMessage.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_YES);
        recoveryMessage.setTextIsSelectable(true);
        recoveryCard.addView(recoveryTitle);recoveryCard.addView(recoveryMessage);
        recoveryCard.setVisibility(View.GONE);page.addView(recoveryCard);
        modelIdentity=text("",12);page.addView(modelIdentity);
        modelInfo=text("",12);page.addView(modelInfo);
        LinearLayout modelImportButtons=new LinearLayout(this);page.addView(modelImportButtons);
        importLocalModel=button("导入模型文件");modelImportButtons.addView(importLocalModel);
        chooseLocalModel=button("选择本地模型");modelImportButtons.addView(chooseLocalModel);
        cancelModelImport=button("取消导入");modelImportButtons.addView(cancelModelImport);
        chooseLocalModel.setOnClickListener(v -> chooseLocalModelFromOwnerButton());
        importLocalModel.setOnClickListener(v -> chooseModelFileFromOwnerButton());
        cancelModelImport.setOnClickListener(v -> modelImport.cancel());
        importStagedModel=button("导入已传入模型");page.addView(importStagedModel);
        importStagedModel.setOnClickListener(v -> chooseStagedModelFromOwnerButton());
        cleanupMini5Staging=button("清理 MiniCPM5 传入副本");page.addView(cleanupMini5Staging);
        cleanupMini5Staging.setOnClickListener(v -> cleanupMini5StagingFromOwnerButton());
        localModelImportState=text("",12);page.addView(localModelImportState);
        localModelSettingsState=text("",12);page.addView(localModelSettingsState);
        importLocalModel.setVisibility(View.GONE);importStagedModel.setVisibility(View.GONE);
        cleanupMini5Staging.setVisibility(View.GONE);localModelImportState.setVisibility(View.GONE);
        android.content.SharedPreferences hcsnUi=getSharedPreferences("general-app-ui-v1",MODE_PRIVATE);
        if((!hcsnUi.contains("enabled")||!hcsnUi.getBoolean("enabled",true))
                &&!hcsnUi.edit().putBoolean("enabled",true).commit())
            throw new IllegalStateException("HCSN 后台任务模式尚未持久保存，暂不启用任务界面");
        generalAppMode=checkBox();generalAppMode.setText("HCSN · 本机 GPU 操作所选后台应用");
        generalAppMode.setChecked(true);page.addView(generalAppMode);
        chooseGeneralApp=button("选择本次通用任务应用");page.addView(chooseGeneralApp);
        chooseGeneralBudget=button("任务时限："+GeneralAppBudget.STANDARD.label());page.addView(chooseGeneralBudget);
        chooseGeneralBudget.setOnClickListener(v->chooseGeneralTaskBudget());
        generalAppSelection=text("",13);page.addView(generalAppSelection);
        showGeneralAppHistory=button("任务与清理记录（展开）");page.addView(showGeneralAppHistory);
        showGeneralAppHistory.setOnClickListener(v->{
            generalAppHistoryExpanded=!generalAppHistoryExpanded;refresh(false);
        });
        generalAppState=text("",13);generalAppState.setTextIsSelectable(true);page.addView(generalAppState);
        generalAppHelp=text("选择笔记应用并输入标题和正文，HCSN 在独立后台屏幕生成操作提案，读取结果后继续。其它应用流程仍待接入。",12);page.addView(generalAppHelp);
        recoverGeneralApp=button("清理上一次通用任务");
        chooseGeneralApp.setOnClickListener(v->chooseGeneralInstalledApp());
        recoverGeneralApp.setOnClickListener(v->{
            if(!generalUiIdle(true,true))return;
            try{generalApp.recover();generalFeedback=null;}catch(Exception failure){generalFeedback="清理未开始："+HeptaAccessibilityService.message(failure);}
            refresh();
        });
        generalAppMode.setOnCheckedChangeListener((button,enabled)->{
            getSharedPreferences("general-app-ui-v1",MODE_PRIVATE).edit().putBoolean("enabled",enabled).apply();
            automaticInputChanged();if(startTask!=null)refresh(false);
        });
        taskInput=new EditText(this);taskInput.setHint(GeneralAppStartPresentation.taskHint(generalMode(),generalAutomaticMode()));
        String pendingAutomaticOwner=automaticStarts==null?null:automaticStarts.owner();
        taskInput.setText(GeneralAppStartPresentation.initialOwner(pendingAutomaticOwner));
        // Keep the composer above status/history without changing its initialization or Start binding.
        page.addView(text("指令输入（点击开始后执行）",14),page.indexOfChild(readinessCard));
        taskInput.setMinLines(3);page.addView(taskInput,page.indexOfChild(readinessCard));
        // Keep the owner recovery control reachable above long task status.
        page.addView(recoverGeneralApp,page.indexOfChild(readinessCard));
        generalTaskCard=new LinearLayout(this);generalTaskCard.setOrientation(LinearLayout.VERTICAL);
        generalTaskCard.setPadding(dp(12),dp(10),dp(12),dp(10));generalTaskCard.setBackgroundColor(0xffeef5f9);
        generalTaskTitle=text("",17);generalTaskSummary=text("",14);generalTaskContext=text("",12);
        generalTaskSummary.setTextIsSelectable(true);generalTaskContext.setTextIsSelectable(true);
        generalTaskCard.addView(generalTaskTitle);generalTaskCard.addView(generalTaskSummary);generalTaskCard.addView(generalTaskContext);
        generalTaskDetails=button("查看原始任务详情");generalTaskCard.addView(generalTaskDetails);
        generalTaskDetails.setOnClickListener(v->{
            if(!controlUiCurrent()||isFinishing()||isDestroyed()||generalTaskDetailText==null||generalTaskDetailText.isEmpty())return;
            TextView details=text(generalTaskDetailText,13);details.setTextIsSelectable(true);
            ScrollView scroll=new ScrollView(this);scroll.setPadding(dp(12),dp(8),dp(12),dp(8));scroll.addView(details);
            new AlertDialog.Builder(this).setTitle("原始任务详情").setView(scroll).setNegativeButton("关闭",null).show();
        });
        page.addView(generalTaskCard,page.indexOfChild(readinessCard)+1);
        noteResults=new GeneralAppNoteResultUi(this,()->controlUiCurrent(),()->generalUiIdle(false,false));
        page.addView(noteResults.view(),page.indexOfChild(modelInfo)+1);
        taskAuthorizationInfo=text("",12);
        taskInput.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){
                automaticInputChanged();if(startTask==null)previewTaskAuthorization();else refresh(false);
            }
            public void afterTextChanged(android.text.Editable value){}
        });
        previewTaskAuthorization();
        backgroundMode=checkBox();backgroundMode.setText("在后台空间操作");page.addView(backgroundMode);
        automaticTargetMode=checkBox();automaticTargetMode.setText("根据任务自动选择已保存的目标与模型");page.addView(automaticTargetMode);automaticTargetMode.setVisibility(View.GONE);
        pickAutomaticTargets=button("管理自动目标与首选模型");page.addView(pickAutomaticTargets);pickAutomaticTargets.setVisibility(View.GONE);
        pickAutomaticInstance=button("选择本次应用实例");page.addView(pickAutomaticInstance);pickAutomaticInstance.setVisibility(View.GONE);
        backgroundPermissionState=text("",12);setupCard.addView(backgroundPermissionState);
        backgroundSummary=text("",12);page.addView(backgroundSummary);
        backgroundChoiceState=text("",12);page.addView(backgroundChoiceState);
        Button showBackgroundPermission=button("后台权限与高级设置（展开）");
        final LinearLayout backgroundPermissionDetails=new LinearLayout(this);
        backgroundPermissionDetails.setOrientation(LinearLayout.VERTICAL);
        backgroundPermissionDetails.setVisibility(View.GONE);
        showBackgroundPermission.setOnClickListener(v -> {
            boolean expanded=backgroundPermissionDetails.getVisibility()!=View.VISIBLE;
            backgroundPermissionDetails.setVisibility(expanded?View.VISIBLE:View.GONE);
            showBackgroundPermission.setText(expanded?"后台权限与高级设置（收起）":"后台权限与高级设置（展开）");
        });
        backgroundPermissionDetails.addView(text("后台操作需要本机 root 权限。Magisk 31.1 及以上不再弹出授权请求：请在管理器的「超级用户」页点「+」，添加并允许 Hepta（org.trillionnium.hepta.local，UID "+android.os.Process.myUid()+"），然后返回核验。其它版本请按管理器界面操作。",12));
        openRootManager=button("打开 Magisk 管理器");setupCard.addView(openRootManager);
        openRootManager.setOnClickListener(v -> openRootManagerFromOwnerButton());
        prepareBackgroundPermission=button("核验后台执行权限");setupCard.addView(prepareBackgroundPermission);
        prepareBackgroundPermission.setOnClickListener(v -> {
            if(!hasWindowFocus()||isFinishing()||isDestroyed())return;
            try{app.prepareBackgroundPermissionFromOwnerButton();refresh();}
            catch(Exception error){refresh();backgroundPermissionState.setText("权限准备未开始："+HeptaAccessibilityService.message(error));}
        });
        backgroundPermissionDetails.addView(text("先选择可操作的应用范围，再选择本次任务的起始应用。任务会使用你明确选择的应用，不会自动改用网页查询工具。开始时会先打开该应用。后台任务需要本机 root 授权；应用兼容性可能影响隔离，遇到越界或锁屏会停止。",12));
        pickBackgroundApps=button("选择后台应用范围");page.addView(pickBackgroundApps);
        pickBackgroundApps.setOnClickListener(v -> chooseBackgroundApps());
        pickProfileTarget=button("选择隔离资料中的应用");page.addView(pickProfileTarget);
        pickProfileTarget.setOnClickListener(v -> chooseProfileTarget());
        TextView explicitAppTitle=text("其他工作资料应用 · 后台查看",16);page.addView(explicitAppTitle);
        TextView explicitAppHelp=text("明确选择已安装的应用，在独立后台空间读取初始画面后退出。这个入口仅查看画面。",12);page.addView(explicitAppHelp);
        chooseExplicitApp=button("选择其他工作资料应用");page.addView(chooseExplicitApp);
        viewExplicitApp=button("查看所选应用后台首页");page.addView(viewExplicitApp);
        viewXiaomiHome=button("只读查看小米商城后台首页");page.addView(viewXiaomiHome);
        viewXiaomiHome.setOnClickListener(v->beginXiaomiHomeReadOnly());
        recoverExplicitApp=button("清理所选应用后台空间");page.addView(recoverExplicitApp);
        explicitAppState=text("",12);page.addView(explicitAppState);
        runExplicitAgent=button("用本机模型执行所选应用只读任务");page.addView(runExplicitAgent);
        recoverExplicitAgent=button("清理所选应用任务");page.addView(recoverExplicitAgent);
        explicitAgentState=text("原 Qwen 应用任务入口已退役；已有任务可继续清理。",12);page.addView(explicitAgentState);
        runExplicitAgent.setOnClickListener(v->{
            rejectRetiredModelEntry("原所选应用 Qwen 入口");
    });
        recoverExplicitAgent.setOnClickListener(v->{
            if(!explicitAgentUiIdle(true,true))return;
            try{explicitAgent.recover();}catch(Exception failed){explicitChoiceFeedback="所选应用任务清理未开始："+HeptaAccessibilityService.message(failed);}
            refresh();
        });

        chooseExplicitApp.setOnClickListener(v->chooseExplicitInstalledApp());
        viewExplicitApp.setOnClickListener(v->{
            if(!explicitUiIdle(false,true))return;
            try{explicitSelection=ExplicitProfilePreferences.load(this);explicitReadOnly.start(explicitSelection);explicitChoiceFeedback=null;}
            catch(Exception error){explicitChoiceFeedback="后台查看未开始："+HeptaAccessibilityService.message(error);}
            refresh();
        });
        recoverExplicitApp.setOnClickListener(v->{
            if(!explicitUiIdle(true,true))return;
            try{explicitReadOnly.recover();explicitChoiceFeedback=null;}
            catch(Exception error){explicitChoiceFeedback="后台清理未开始："+HeptaAccessibilityService.message(error);}
            refresh();
        });
        runContactsModelRead=button("通讯录模型入口已退役");page.addView(runContactsModelRead);
        recoverContactsModelRead=button("清理通讯录模型任务");page.addView(recoverContactsModelRead);
        contactsModelReadState=text("",12);page.addView(contactsModelReadState);
        runContactsModelRead.setOnClickListener(v->{
            rejectRetiredModelEntry("原通讯录模型入口");
    });
        recoverContactsModelRead.setOnClickListener(v->{
            if(!contactsModelUiIdle(true,true))return;
            try{contactsModelRead.recover();explicitChoiceFeedback=null;}
            catch(Exception failed){explicitChoiceFeedback="通讯录模型清理未开始："+HeptaAccessibilityService.message(failed);}
            refresh();
        });
        independentProfileDisplay=checkBox();
        independentProfileDisplay.setText("独立后台显示（无锁屏密码设备的隔离资料应用）");
        page.addView(independentProfileDisplay);
        independentPersonalDisplay=checkBox();
        independentPersonalDisplay.setText("个人空间独立后台显示（备忘录、小米商城）");
        page.addView(independentPersonalDisplay);
        page.addView(text("需要所选应用没有正在使用或保留的任务。若发现既有任务会停止，不会关闭或搬动它。",12));
        page.addView(text("仅用于设备和所选资料都未设置锁屏密码的情形。每次开始都会核验实际条件；条件不满足时任务停止。",12));
        page.addView(text("资料隔离支持携程、小米商城和 Moto 笔记，需要已配置的专属工作资料；一次执行一个资料应用。工作资料笔记使用独立数据副本，个人空间已有任务和数据会保留。",12));
        initialBackgroundApp=new Spinner(this){
            @Override public boolean performClick(){backgroundInitialChoicePending=true;return super.performClick();}
        };
        initialBackgroundApp.setOnKeyListener((view,key,event) -> {
            if(event.getAction()==android.view.KeyEvent.ACTION_DOWN
                    &&(key==android.view.KeyEvent.KEYCODE_DPAD_CENTER||key==android.view.KeyEvent.KEYCODE_ENTER
                    ||key==android.view.KeyEvent.KEYCODE_SPACE||key==android.view.KeyEvent.KEYCODE_DPAD_UP
                    ||key==android.view.KeyEvent.KEYCODE_DPAD_DOWN))backgroundInitialChoicePending=true;
            return false;
        });
        backgroundInitialLabel=text("本次任务的起始应用",12);page.addView(backgroundInitialLabel);page.addView(initialBackgroundApp);
        reloadBackgroundApps();updateBackgroundSelection(null);
        cleanupBackground=button("清理上一次后台空间");
        cleanupBackground.setOnClickListener(v -> {
            recoveryUiFeedback=null;ownerCleanupFeedbackPending=true;
            try{tasks.reconcileBackgroundFromOwnerButton();}
            catch(Exception error){
                ownerCleanupFeedbackPending=false;recoveryUiFeedback="清理未开始："+HeptaAccessibilityService.message(error);refresh();
                taskState.setText(recoveryUiFeedback);revealTaskState();return;
            }
            refresh();revealTaskState();
        });
        taskState=text("",13);taskState.setMaxLines(4);taskState.setEllipsize(android.text.TextUtils.TruncateAt.END);
        taskState.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);taskControls.addView(taskState);
        LinearLayout actions=new LinearLayout(this);taskControls.addView(actions);
        startTask=button("开始任务");actions.addView(startTask,new LinearLayout.LayoutParams(0,-2,1));
        stopTask=button("停止");actions.addView(stopTask,new LinearLayout.LayoutParams(0,-2,1));
        accessibility=button("启用无障碍");actions.addView(accessibility,new LinearLayout.LayoutParams(0,-2,1));
        recoveryCard.addView(cleanupBackground);
        startTask.setOnClickListener(v -> beginTask(taskInput.getText().toString(),"user_button",null));
        stopTask.setOnClickListener(v -> {
            if(cancelAutomaticStart())return;
            // Controlled tasks cancel their captured task/handle. A diagnostic cancels one captured engine run.
            if(contactsModelRead!=null&&contactsModelRead.running())contactsModelRead.stop();
            else if(generalApp!=null&&(generalApp.running()||generalApp.catalogueCleanupPending()))generalApp.stop();
            else if(explicitAgent!=null&&explicitAgent.running())explicitAgent.stop();
            else if(explicitReadOnly!=null&&explicitReadOnly.running())explicitReadOnly.stop();
            else{boolean controlled=tasks.isRunning();tasks.stop();if(!controlled)engine.cancelActiveFromUser(tasks::modelRecoveryPresentationChanged);}
            // Explicitly ends this UI prefill only; the running task retains its immutable scope.
            scopeLaunch=QualificationScope.Launch.normal();scopeLaunchError=null;refresh(false);});
        accessibility.setOnClickListener(v -> startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS)));
        acknowledgeInterruption=button("确认中断并开始新会话");recoveryCard.addView(acknowledgeInterruption);
        acknowledgeInterruption.setOnClickListener(v -> new AlertDialog.Builder(this)
            .setTitle("保留旧任务，建立新会话")
            .setMessage("旧任务不会恢复。它仍记为中断，原进程退出与清理状态仍未知。应用会先保存原记录并核验当前可见的本应用进程；通过后只建立空闲会话，不会自动开始任务。其它诊断仍未确认退出时不能解除阻塞。")
            .setNegativeButton("暂不确认",null)
            .setPositiveButton("确认并核验",(dialog,which) -> {
                    if(!controlUiCurrent())return;
                recoveryUiFeedback=null;
                try{tasks.acknowledgeInterruptionFromOwnerButton();}
                catch(Exception error){recoveryUiFeedback="无法确认中断："+HeptaAccessibilityService.message(error);
                    refresh();taskState.setText(recoveryUiFeedback);revealTaskState();}
            }).show());
        profilePermissionCard=new LinearLayout(this);profilePermissionCard.setOrientation(LinearLayout.VERTICAL);
        profilePermissionCard.setVisibility(View.GONE);page.addView(profilePermissionCard);
        profilePermissionMessage=text("",13);profilePermissionMessage.setTextIsSelectable(true);profilePermissionCard.addView(profilePermissionMessage);
        denyProfilePermission=button("拒绝此权限");profilePermissionCard.addView(denyProfilePermission);
        denyProfilePermission.setOnClickListener(v -> {
            android.graphics.Rect visibleButton=new android.graphics.Rect();
            if(!accessibilityUiStarted||!hasWindowFocus()||isFinishing()||isDestroyed()
                    ||!denyProfilePermission.isShown()||!denyProfilePermission.isEnabled()
                    ||!denyProfilePermission.getGlobalVisibleRect(visibleButton)||visibleButton.isEmpty()
                    ||!profilePermissionMessage.isShown())return;
            HeptaAccessibilityService current=HeptaAccessibilityService.connected();
            ProfilePermissionUiSession.Presentation captured=shownProfilePermission;
            if(current!=null&&current==profilePermissionService&&permissionUiTaskCurrent(captured)){
                current.permissionUi().ownerVisibility(this,captured,true);
                current.permissionUi().denyFromOwnerButton(captured,this);
            }
            refreshProfilePermission();
        });
        ScrollView progress=new ScrollView(this);
        progress.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        progress.setLayoutParams(new LinearLayout.LayoutParams(-1,dp(150)));
        taskLog=text("",12);taskLog.setTypeface(Typeface.MONOSPACE);taskLog.setTextIsSelectable(true);progress.addView(taskLog);
        taskResult=text("",13);taskResult.setTextIsSelectable(true);taskResult.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);page.addView(taskResult);
        Button showDiagnostics=button("高级诊断");page.addView(showDiagnostics);
        diagnostics=new LinearLayout(this);diagnostics.setOrientation(LinearLayout.VERTICAL);diagnostics.setVisibility(View.GONE);page.addView(diagnostics);
        showDiagnostics.setOnClickListener(v -> {
            diagnostics.setVisibility(diagnostics.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE);
            refreshLiteRtQualificationControls();
            if(diagnostics.getVisibility()!=View.VISIBLE)return;
            // Reveal the existing control only; its original listener remains the sole Start.
            final View target=runGuiOwlModelOnly==null?diagnostics:runGuiOwlModelOnly;
            final android.view.ViewTreeObserver observer=target.getViewTreeObserver();
            if(!observer.isAlive())return;
            observer.addOnGlobalLayoutListener(new android.view.ViewTreeObserver.OnGlobalLayoutListener(){
                @Override public void onGlobalLayout(){
                    if(observer.isAlive())observer.removeOnGlobalLayoutListener(this);
                    if(controlUiCurrent()&&accessibilityUiStarted&&hasWindowFocus()&&!isFinishing()&&!isDestroyed()
                            &&diagnostics.getVisibility()==View.VISIBLE&&target.isShown()
                            &&target.getWidth()>0&&target.getHeight()>0)
                        target.requestRectangleOnScreen(new android.graphics.Rect(0,0,target.getWidth(),
                                Math.max(1,Math.min(target.getHeight(),dp(300)))),false);
                }
            });
        });
        modelDiagnostics=text("",12);diagnostics.addView(modelDiagnostics);
        LinearLayout modelSettingsButtons=new LinearLayout(this);diagnostics.addView(modelSettingsButtons);
        restoreLocalModel=button("恢复上次配置");modelSettingsButtons.addView(restoreLocalModel);
        chooseLocalModel.setOnClickListener(v -> chooseLocalModelFromOwnerButton());
        restoreLocalModel.setOnClickListener(v -> restoreLocalModelFromOwnerButton());
        diagnostics.addView(showBackgroundPermission);diagnostics.addView(backgroundPermissionDetails);
        diagnostics.addView(text("本次指令的权限与工具范围",12));diagnostics.addView(taskAuthorizationInfo);
        diagnostics.addView(text("任务记录",12));diagnostics.addView(progress);
        taskDiagnostics=text("",12);taskDiagnostics.setTextIsSelectable(true);diagnostics.addView(taskDiagnostics);
        diagnostics.addView(text("HCSN 后台任务使用当前应用的无障碍节点和固定特征。推理记录保存在手机内。",12));
        probePrompt=new EditText(this);probePrompt.setText("只输出 42。");probePrompt.setMinLines(2);diagnostics.addView(probePrompt);
        LinearLayout probes=new LinearLayout(this);diagnostics.addView(probes);
        runText=button("文本推理");probes.addView(runText);
        runText.setOnClickListener(v -> runProbe(false,128,true));
        runMobi048=button("048 Qwen 4B 诊断");diagnostics.addView(runMobi048);
        runMobi048.setOnClickListener(v -> runMobi048Probe());
        mobi048RecoveryState=text("",12);diagnostics.addView(mobi048RecoveryState);
        acknowledgeMobi048=button("确认048诊断中断");diagnostics.addView(acknowledgeMobi048);
        acknowledgeMobi048.setOnClickListener(v -> confirmMobi048Recovery());
        if(getClass()==BackgroundControlActivity.class){
            diagnostics.addView(text("旧模型数值诊断已停用。这里只保留历史结果、停止和退出核验。",12));
            prefillDiagnosticState=text(prefillDiagnosticFeedback,12);
            prefillDiagnosticState.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
            diagnostics.addView(prefillDiagnosticState);
            prefillDiagnosticDetails=button("展开诊断证据");prefillDiagnosticDetails.setEnabled(false);
            diagnostics.addView(prefillDiagnosticDetails);
            prefillDiagnosticEvidence=text("",11);prefillDiagnosticEvidence.setTypeface(Typeface.MONOSPACE);
            prefillDiagnosticEvidence.setTextIsSelectable(true);prefillDiagnosticEvidence.setVisibility(View.GONE);
            diagnostics.addView(prefillDiagnosticEvidence);
            prefillDiagnosticDetails.setOnClickListener(v->{
                if(!controlUiCurrent()||!hasWindowFocus()||isFinishing()||isDestroyed())return;
                boolean expand=prefillDiagnosticEvidence.getVisibility()!=View.VISIBLE;
                prefillDiagnosticEvidence.setVisibility(expand?View.VISIBLE:View.GONE);
                prefillDiagnosticDetails.setText(expand?"收起诊断证据":"展开诊断证据");
            });
            for(final LocalModelEngine.PrefillCase selected:LocalModelEngine.PrefillCase.values()){
                final Button diagnostic=button("预填充数值诊断 · "+selected.label);diagnostics.addView(diagnostic);
                prefillDiagnosticButtons.add(diagnostic);
                diagnostic.setOnClickListener(v->runPrefillDiagnostic(diagnostic,selected));
            }
            runLocalToolBenchmark=button("本地工具模型比较 · 正序");diagnostics.addView(runLocalToolBenchmark);
            runLocalToolBenchmarkReverse=button("本地工具模型比较 · 反序");diagnostics.addView(runLocalToolBenchmarkReverse);
            localToolBenchmarkState=text(localToolBenchmark.presentation(),12);diagnostics.addView(localToolBenchmarkState);
            stopLocalToolBenchmark=button("停止本次模型比较");diagnostics.addView(stopLocalToolBenchmark);
            recoverLocalToolBenchmark=button("核对并收尾原模型比较");diagnostics.addView(recoverLocalToolBenchmark);
            recoverLocalToolBenchmark.setOnClickListener(v->recoverLocalToolBenchmarkFromOwner());
            runLocalToolBenchmark.setOnClickListener(v->startLocalToolBenchmark(runLocalToolBenchmark,false));
            runLocalToolBenchmarkReverse.setOnClickListener(v->startLocalToolBenchmark(runLocalToolBenchmarkReverse,true));
            stopLocalToolBenchmark.setOnClickListener(v->{
                if(controlUiCurrent()&&hasWindowFocus()&&stopLocalToolBenchmark.isShown()&&stopLocalToolBenchmark.isEnabled())
                    localToolBenchmark.stopFromOwner((BackgroundControlActivity)this);
                refresh(false);
            });
            runGuiOwlModelOnly=button("GUI-Owl2B 8192 v2 只读资格");diagnostics.addView(runGuiOwlModelOnly);
            guiOwlModelOnlyState=text(guiOwlModelOnly.presentation(),12);diagnostics.addView(guiOwlModelOnlyState);
            stopGuiOwlModelOnly=button("停止 GUI-Owl2B 只读资格");diagnostics.addView(stopGuiOwlModelOnly);
            runGuiOwlModelOnly.setOnClickListener(v->{
            rejectRetiredModelEntry("GUI-Owl");
    });
            stopGuiOwlModelOnly.setOnClickListener(v->{
                if(controlUiCurrent()&&hasWindowFocus()&&stopGuiOwlModelOnly.isShown()&&stopGuiOwlModelOnly.isEnabled())
                    guiOwlModelOnly.stopFromOwner((BackgroundControlActivity)this);
                refresh(false);
            });
            runLiteRt2k=button("Gemma4 GPU 2048 内置验证");diagnostics.addView(runLiteRt2k);
            runLiteRt4k=button("Gemma4 GPU 4096 内置验证");diagnostics.addView(runLiteRt4k);
            runLiteRt8k=button("Gemma4 GPU 8192 内置验证");diagnostics.addView(runLiteRt8k);
            liteRtQualificationState=text(liteRtQualificationFeedback,12);diagnostics.addView(liteRtQualificationState);
            stopLiteRtQualification=button("停止或重查内置模型退出");diagnostics.addView(stopLiteRtQualification);
            runLiteRt2k.setOnClickListener(v->startLiteRtQualification(runLiteRt2k,2048));
            runLiteRt4k.setOnClickListener(v->startLiteRtQualification(runLiteRt4k,4096));
            runLiteRt8k.setOnClickListener(v->startLiteRtQualification(runLiteRt8k,8192));
            stopLiteRtQualification.setOnClickListener(v->{
                if(getClass()!=BackgroundControlActivity.class||!controlUiCurrent()||!hasWindowFocus()
                        ||isFinishing()||isDestroyed()||!stopLiteRtQualification.isShown()
                        ||!stopLiteRtQualification.isEnabled())return;
                try{((BackgroundControlActivity)this).startAttemptEntry();
                    if(liteRtQualification!=null)liteRtQualification.cancel();
                    engine.cancelActiveFromUser(()->runOnUiThread(()->refresh(false)));
                }catch(Exception changed){liteRtQualificationFeedback=HeptaAccessibilityService.message(changed);}
                refresh(false);
            });
        }
        diagnostics.addView(text("Qwen4 已退役；已有中断仍由原清理流程核验。",12));
        runQwen4=button("实验：Qwen4 本地文本诊断");diagnostics.addView(runQwen4);
        runQwen4.setOnClickListener(v -> runQwen4Probe());
        cancelQwen4=button("停止 Qwen4 诊断");diagnostics.addView(cancelQwen4);
        cancelQwen4.setOnClickListener(v -> {
            if(controlUiCurrent()&&hasWindowFocus()&&!isFinishing()&&!isDestroyed()&&qwen4Diagnostic.isBusy()){
                qwen4Diagnostic.cancelActive();refresh();
            }
        });
        qwen4RecoveryState=text("",12);diagnostics.addView(qwen4RecoveryState);
        acknowledgeQwen4=button("确认 Qwen4 诊断中断");diagnostics.addView(acknowledgeQwen4);
        acknowledgeQwen4.setOnClickListener(v -> confirmQwen4Recovery());
        qwen4ProbeOutput=text("",11);qwen4ProbeOutput.setTextIsSelectable(true);
        qwen4ProbeOutput.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);diagnostics.addView(qwen4ProbeOutput);
        mobi048ProbeOutput=text("",11);mobi048ProbeOutput.setTextIsSelectable(true);
        mobi048ProbeOutput.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);diagnostics.addView(mobi048ProbeOutput);
        probeOutput=text("",11);probeOutput.setTypeface(Typeface.MONOSPACE);probeOutput.setTextIsSelectable(true);
        probeOutput.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);diagnostics.addView(probeOutput);
        diagnostics.addView(text("旧视觉模型入口已退役；保留历史输出。",12));
        visualProbeOutput=text("",11);visualProbeOutput.setTypeface(Typeface.MONOSPACE);visualProbeOutput.setTextIsSelectable(true);
        visualProbeOutput.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);diagnostics.addView(visualProbeOutput);
        diagnostics.addView(text("UI-Venus 已退役；保留历史输出。",12));
        uiVenusProbeOutput=text("尚未收到已准备的私有诊断请求。",11);uiVenusProbeOutput.setTypeface(Typeface.MONOSPACE);uiVenusProbeOutput.setTextIsSelectable(true);
        uiVenusProbeOutput.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);diagnostics.addView(uiVenusProbeOutput);
        // Keep the existing readonly entry on the ordinary page, next to the current app choice.
        // Reorder the same views only: their labels, listeners, state and admission remain unchanged.
        int explicitEntryIndex=page.indexOfChild(chooseGeneralApp)+1;
        for(View control:new View[]{explicitAppTitle,explicitAppHelp,chooseExplicitApp,viewExplicitApp,
                recoverExplicitApp,explicitAppState,viewXiaomiHome,runExplicitAgent,recoverExplicitAgent,explicitAgentState,
                runContactsModelRead,recoverContactsModelRead,contactsModelReadState}){
            page.removeView(control);page.addView(control,explicitEntryIndex++);
        }
        // Keep the existing pending readonly recovery above readiness and model settings.
        page.removeView(recoverExplicitApp);
        page.addView(recoverExplicitApp,page.indexOfChild(readinessCard));
        // Keep existing task choices next to the composer, before long status/model details.
        // Move the same views only; their listeners, visibility and admission remain unchanged.
        int primaryEntryIndex=page.indexOfChild(taskInput)+1;
        // Keep the existing model chooser reachable beside the task composer.
        // Its original idle checks, selection mapping and configuration transaction still apply.
        modelImportButtons.removeView(chooseLocalModel);
        page.addView(chooseLocalModel,primaryEntryIndex++);
        for(View control:new View[]{generalAppMode,chooseGeneralApp,chooseGeneralBudget,generalAppSelection,
                explicitAppTitle,explicitAppHelp,chooseExplicitApp,viewExplicitApp,explicitAppState}){
            page.removeView(control);page.addView(control,primaryEntryIndex++);
        }
        retireLegacyModelControls();
        setContentView(screen);screen.requestApplyInsets();tasks.bind(this);refresh();
        restoreBackgroundPreferences();
        if(state==null)handleIntent(getIntent());else{restoreScopeUi(state);restoreBackgroundUi(state);}
        restoreAutomaticTargets();installAutomaticTargetListeners();installBackgroundPreferenceListeners();refresh();
    }
    private void rejectRetiredModelEntry(String name){
        String message="旧模型入口已退役："+name+"。请使用 HCSN 本地后台任务。";
        if(probeOutput!=null)probeOutput.setText(message);
        if(taskDiagnostics!=null)taskDiagnostics.setText(message);
    }
    private void retireLegacyModelControls(){
        for(Button entry:new Button[]{runText,runMobi048,runQwen4,runGuiOwlModelOnly,
                runLiteRt2k,runLiteRt4k,runLiteRt8k,runLocalToolBenchmark,runLocalToolBenchmarkReverse,
                runExplicitAgent,runContactsModelRead}){
            if(entry!=null){entry.setEnabled(false);entry.setVisibility(View.GONE);}
        }
        for(Button entry:prefillDiagnosticButtons){entry.setEnabled(false);entry.setVisibility(View.GONE);}
        if(probePrompt!=null)probePrompt.setVisibility(View.GONE);
    }
    private void startLiteRtQualification(Button source,int contextTokens){
        rejectRetiredModelEntry("LiteRT Gemma");
    }
    private void refreshLiteRtQualificationControls(){
        if(runLiteRt4k==null||recoveryOnlyMode)return;
        boolean owner=getClass()==BackgroundControlActivity.class&&controlUiCurrent()&&hasWindowFocus()
                &&!isFinishing()&&!isDestroyed();
        boolean idle=owner&&!LiteRt021ModelOnlyQualification.running()
                &&((LocalProbeApplication)getApplication()).canStartGuiOwlModelOnly();
        runLiteRt2k.setEnabled(false);runLiteRt4k.setEnabled(false);runLiteRt8k.setEnabled(false);
        stopLiteRtQualification.setEnabled(owner&&LiteRt021ModelOnlyQualification.running());
        String retained=LiteRt021ModelOnlyQualification.currentStatus();
        liteRtQualificationState.setText(liteRtQualificationFeedback+(retained.isEmpty()?"":"\n"+retained));
    }
    private void recoverLocalToolBenchmarkFromOwner(){
        if(getClass()!=BackgroundControlActivity.class||!controlUiCurrent()||!hasWindowFocus()
                ||recoverLocalToolBenchmark==null||!recoverLocalToolBenchmark.isShown()||!recoverLocalToolBenchmark.isEnabled())return;
        localToolBenchmarkFeedback=null;
        try{localToolBenchmark.recoverFromOwnerButton((BackgroundControlActivity)this,()->{
            if(!isFinishing()&&!isDestroyed())refresh(false);
        });}catch(Exception refused){localToolBenchmarkFeedback=HeptaAccessibilityService.message(refused);}
        refresh(false);
    }
    private void startLocalToolBenchmark(Button clicked,boolean reverse){
        rejectRetiredModelEntry("旧模型比较");
    }
    private int dp(int value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private TextView text(String value,int size){TextView view=new TextView(this);view.setText(value);view.setTextSize(size);view.setPadding(0,dp(5),0,dp(5));return view;}
    private Button button(String label){
        Button view=new Button(this){@Override public boolean performClick(){return controlUiCurrent()&&super.performClick();}};
        view.setText(label);return view;
    }
    private CheckBox checkBox(){return new CheckBox(this){@Override public boolean performClick(){return controlUiCurrent()&&super.performClick();}};}
    /** Normal owner navigation only; no grant, su request, task or permission-state update. */
    private void openRootManagerFromOwnerButton(){
        if(!hasWindowFocus()||isFinishing()||isDestroyed())return;
        if(!rootManagerNavigationIdle()){
            backgroundPermissionState.setText("请先结束当前任务、诊断或权限核验，再打开管理器。");return;
        }
        try{
            Intent launch=getPackageManager().getLaunchIntentForPackage("com.topjohnwu.magisk");
            if(launch==null){backgroundPermissionState.setText("未找到默认包名的 Magisk 管理器。若管理器已隐藏或改名，请从桌面手动打开；授权 Hepta 后返回核验。");return;}
            startActivity(launch);
        }catch(android.content.ActivityNotFoundException|SecurityException error){
            backgroundPermissionState.setText("无法打开 Magisk 管理器，请从桌面手动打开并授权 Hepta，然后返回核验。");
        }
    }
    private boolean rootManagerNavigationIdle(){
        return !tasks.isRunning()&&!tasks.isBlocked()&&!tasks.isRecovering()&&!tasks.hasBackgroundLease()
                &&!engine.isBusy()&&!backgroundPermission.blocksOtherWork()
                &&!visualDiagnostic.isBusy()&&!visualDiagnostic.isBlocked()
                &&!uiVenusDiagnostic.isBusy()&&!uiVenusDiagnostic.isBlocked();
    }
    private void previewTaskAuthorization(){
        if(taskAuthorizationInfo==null)return;
        try{
            String owner=taskInput.getText().toString();TaskAuthorization preview=TaskAuthorization.parse(owner);
            if(backgroundMode!=null&&backgroundMode.isChecked()&&!automaticMode()){
                BackgroundTaskTarget target=BackgroundTaskTarget.resolveExplicitSelection(owner,selectedBackgroundPackage(),backgroundPackages,selectedProfileTarget(),NativeOwnerDateClock.forOwner(owner));
                preview=preview.forExecutionSelection(new BackgroundSession.Selection(target,selectedIndependentProfileDisplay(),selectedIndependentPersonalDisplay()));
            }
            taskAuthorizationInfo.setText(preview.summary());
        }
        catch(Exception error){taskAuthorizationInfo.setText("本次限制无法识别，任务不会启动："+HeptaAccessibilityService.message(error));}
        refreshBackgroundTaskTarget();
    }

    @Override protected void onSaveInstanceState(Bundle state){
        super.onSaveInstanceState(state);
        if(recoveryOnlyMode){
            if(recoveryOnlyUi!=null)recoveryOnlyUi.save(state);else state.putBoolean(GeneralAppRecoveryUi.SAVED,true);
            return;
        }
        if(!controlUiReady)return;
        state.putString("pending_model_import_asset",pendingImportAsset);
        state.putBoolean("scope_ui_saved",true);state.putString("scope_ui_task",taskInput.getText().toString());
        state.putString("scope_ui_expected",scopeLaunch.expectedSha256);state.putString("scope_ui_owner",scopeLaunch.ownerSha256);
        state.putBoolean("scope_ui_consumed",scopeLaunch.consumed);state.putString("scope_ui_error",scopeLaunchError);
        state.putBoolean("background_mode",backgroundMode.isChecked());
        state.putStringArrayList("background_packages",new java.util.ArrayList<String>(backgroundPackages));
        state.putString("background_initial",selectedBackgroundPackage());
    }
    private void restoreScopeUi(Bundle state){
        try{
            QualificationScope.require(state.getBoolean("scope_ui_saved",false),"saved UI binding missing");
            String owner=state.getString("scope_ui_task");QualificationScope.require(owner!=null,"saved task missing");
            // Exact restoration is presentation only; a different saved owner still invokes the edit cancellation.
            if(!owner.equals(taskInput.getText().toString()))taskInput.setText(owner);
            String expected=state.getString("scope_ui_expected"),ownerSha=state.getString("scope_ui_owner");boolean consumed=state.getBoolean("scope_ui_consumed",false);
            if(expected==null){QualificationScope.require(ownerSha==null&&!consumed,"saved unscoped binding inconsistent");scopeLaunch=QualificationScope.Launch.normal();}
            else scopeLaunch=QualificationScope.Launch.restore(expected,ownerSha,consumed);
            scopeLaunchError=state.getString("scope_ui_error");
        }catch(Exception error){scopeLaunchError=HeptaAccessibilityService.message(error);}
    }
    /** Consume the restriction once. Reused Intents cannot replay or clear a pending claim. */
    private void acceptScopePrefill(Intent intent,String task,String expected,boolean hasExpected,boolean autoTask){
        // Legacy automated requests have no verified background selection. They
        // cannot replace the owner's pending task, scope claim, or display choice.
        if(autoTask||intent.getBooleanExtra(SCOPE_INTENT_CONSUMED,false)||tasks.isRunning())return;
        boolean normalEntry=Intent.ACTION_MAIN.equals(intent.getAction())&&intent.hasCategory(Intent.CATEGORY_LAUNCHER);
        if(task==null&&!hasExpected&&!normalEntry&&!autoTask)return;
        scopeLaunch=QualificationScope.Launch.normal();scopeLaunchError=null;
        if(task!=null)taskInput.setText(task);
        try{
            QualificationScope.require(!hasExpected||expected!=null,"null expected scope extra");
            scopeLaunch=QualificationScope.Launch.prefill(task,expected);
        }catch(Exception error){scopeLaunchError=HeptaAccessibilityService.message(error);}
    }

    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);if(controlUiCurrent()&&acceptControllerIntent(intent)){setIntent(intent);handleIntent(intent);}}
    private void handleIntent(Intent intent){
        if(recoveryOnlyMode)return;
        if(intent==null)return;
        final String suppliedTask=intent.getStringExtra("task");
        final boolean hasExpectedScope=intent.hasExtra(QualificationScope.EXPECTED_EXTRA);
        final String expectedScope=intent.getStringExtra(QualificationScope.EXPECTED_EXTRA);
        boolean scopeIntentReused=intent.getBooleanExtra(SCOPE_INTENT_CONSUMED,false);
        acceptScopePrefill(intent,suppliedTask,expectedScope,hasExpectedScope,intent.getBooleanExtra("auto_task",false));
        intent.removeExtra("task");intent.removeExtra(QualificationScope.EXPECTED_EXTRA);
        intent.putExtra(SCOPE_INTENT_CONSUMED,true);
        if(scopeIntentReused)return;
        if(intent.getBooleanExtra("auto_ui_venus_probe",false)){
            final String nonce=intent.getStringExtra("ui_venus_nonce");
            boolean conflict=intent.getBooleanExtra("auto_mobi_probe",false)||intent.getBooleanExtra("auto_task",false)||intent.getBooleanExtra("auto_run",false);
            // Consume all launch selectors before verification: Activity recreation cannot replay this trigger.
            for(String key:new String[]{"auto_ui_venus_probe","ui_venus_nonce","auto_mobi_probe","mobi_nonce","auto_task","test_nonce","auto_run"})intent.removeExtra(key);
            diagnostics.setVisibility(View.VISIBLE);runUiVenusProbe(nonce,conflict);return;
        }
        if(intent.getBooleanExtra("auto_mobi_probe",false)){
            final String nonce=intent.getStringExtra("mobi_nonce");
            // A recreated Activity cannot replay this one-use launch extra.
            intent.removeExtra("auto_mobi_probe");intent.removeExtra("mobi_nonce");
            boolean conflict=intent.getBooleanExtra("auto_task",false)||intent.getBooleanExtra("auto_run",false);
            intent.removeExtra("auto_task");intent.removeExtra("auto_run");intent.removeExtra("test_nonce");
            diagnostics.setVisibility(View.VISIBLE);
            runVisualProbe(nonce,conflict);
            return;
        }
        if(intent.getBooleanExtra("auto_task",false)){
            final String nonce=intent.getStringExtra("test_nonce");
            intent.removeExtra("auto_task");intent.removeExtra("test_nonce");intent.removeExtra("auto_run");
            // A private nonce proves neither a selected virtual display nor an
            // owner-confirmed background app range. Refuse before consuming it.
            String error="自动测试需要已确认的后台应用范围。请启用「在后台空间操作」、选择目标应用后点击「开始任务」；旧自动入口不会执行手机操作。";
            taskState.setText("未启动测试任务："+error);
            recordDebugTrigger(nonce==null?null:HeptaAccessibilityService.sha(nonce.getBytes(StandardCharsets.UTF_8)),false,false,error);
            return;
        }
        String supplied=intent.getStringExtra("prompt");if(supplied!=null)probePrompt.setText(supplied);
        if(intent.getBooleanExtra("auto_run",false)){
            boolean image="image".equals(intent.getStringExtra("mode"));int max=intent.getIntExtra("max_tokens",image?256:128);
            intent.removeExtra("auto_run");diagnostics.setVisibility(View.VISIBLE);
            probePrompt.post(() -> runProbe(image,max));
        }
    }
    private void cleanupMini5StagingFromOwnerButton(){
        if(recoveryOnlyMode)return;
        LocalProbeApplication app=(LocalProbeApplication)getApplication();
        if(!hasWindowFocus()||isFinishing()||isDestroyed()||pendingImportAsset!=null
                ||profileCatalogueLoading||!app.canImportLocalModel()){
            localModelImportState.setText("请先等待任务结束，并清理上次后台空间。");return;
        }
        new AlertDialog.Builder(this).setTitle("清理 MiniCPM5 传入副本")
                .setMessage("先完整核验已导入的 29 个模型文件，再逐个核验并清理传入副本。已导入模型和当前模型选择将保留。")
                .setPositiveButton("核验并清理",(dialog,which)->{
                    if(!controlUiCurrent()||pendingImportAsset!=null||profileCatalogueLoading||!app.canImportLocalModel())return;
                    try{modelImport.startMini5StagingCleanup();refresh();}
                    catch(Exception failure){localModelImportState.setText("清理未开始："+HeptaAccessibilityService.message(failure));}
                }).setNegativeButton("取消",null).show();
    }
    private void chooseStagedModelFromOwnerButton(){
        if(recoveryOnlyMode)return;
        LocalProbeApplication app=(LocalProbeApplication)getApplication();
        if(!hasWindowFocus()||isFinishing()||isDestroyed()||pendingImportAsset!=null
                ||profileCatalogueLoading||!app.canImportLocalModel()){
            localModelImportState.setText("请先等待任务结束，并清理上次后台空间。");return;
        }
        try{LocalModelStagedSource.prepare(app);}
        catch(Exception failure){
            localModelImportState.setText("传入目录尚未就绪："+HeptaAccessibilityService.message(failure));return;
        }
        final java.util.List<LocalModelImportAsset> assets=LocalModelStagedSource.assets();
        String[] labels=new String[assets.size()];
        for(int i=0;i<labels.length;i++)labels[i]=assets.get(i).label;
        new AlertDialog.Builder(this).setTitle("导入已传入模型").setItems(labels,(dialog,which)->{
            if(!controlUiCurrent()||which<0||which>=assets.size()||pendingImportAsset!=null
                    ||profileCatalogueLoading||!app.canImportLocalModel())return;
            try{modelImport.startStaged(assets.get(which).id);refresh();}
            catch(Exception failure){localModelImportState.setText("导入未开始："+HeptaAccessibilityService.message(failure));}
        }).setNegativeButton("取消",null).show();
    }
    private void chooseModelFileFromOwnerButton(){
        if(recoveryOnlyMode)return;
        LocalProbeApplication app=(LocalProbeApplication)getApplication();
        if(!hasWindowFocus()||isFinishing()||isDestroyed()||pendingImportAsset!=null
                ||profileCatalogueLoading||!app.canImportLocalModel()){
            localModelImportState.setText("请先等待任务结束，并清理上次后台空间。");return;
        }
        final java.util.List<LocalModelImportAsset> assets=LocalModelImportAsset.all();
        String[] labels=new String[assets.size()];
        for(int i=0;i<labels.length;i++)labels[i]=assets.get(i).label;
        new AlertDialog.Builder(this).setTitle("选择模型文件或整包").setItems(labels,(dialog,which)->{
                    if(!controlUiCurrent())return;
            if(which<0||which>=assets.size()||!app.canImportLocalModel()||pendingImportAsset!=null)return;
            LocalModelImportAsset asset=assets.get(which);pendingImportAsset=asset.id;
            Intent picker=new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType("*/*").putExtra(Intent.EXTRA_LOCAL_ONLY,true)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            try{startActivityForResult(picker,MODEL_FILE_REQUEST);localModelImportState.setText(asset.pickerHint());}
            catch(RuntimeException unavailable){pendingImportAsset=null;localModelImportState.setText("无法打开手机文件选择器，请稍后重试。");}
        }).setNegativeButton("取消",null).show();
    }
    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data){
        super.onActivityResult(requestCode,resultCode,data);
        if(!controlUiCurrent()){pendingImportAsset=null;return;}
        if(requestCode!=MODEL_FILE_REQUEST)return;
        String asset=pendingImportAsset;pendingImportAsset=null;
        if(resultCode!=RESULT_OK){localModelImportState.setText("未选择文件，已有模型保持不变。");return;}
        try{
            if(asset==null||data==null||data.getData()==null
                    ||(data.getFlags()&Intent.FLAG_GRANT_READ_URI_PERMISSION)==0)
                throw new IllegalArgumentException("没有取得所选文件的只读权限，请重新选择");
            if(profileCatalogueLoading||!((LocalProbeApplication)getApplication()).canImportLocalModel())
                throw new IllegalStateException("任务或后台空间尚未空闲，请结束后重新选择文件");
            modelImport.start(asset,data.getData());refresh();
        }catch(Exception failure){localModelImportState.setText("导入未开始："+HeptaAccessibilityService.message(failure));}
    }
    @Override public void onLocalModelImportChanged(){refresh();}
    private void requireLocalModelFilesPresent(ModelProfile profile){
        if(profile!=ModelProfile.HCSN_RAZR_EDIT1)
            throw new IllegalStateException("旧 LLM 已退役；请使用内置 HCSN Razr GPU 模型");
        try{HcsnRuntimeAssets.read(this);}
        catch(Exception invalid){throw new IllegalStateException("内置 HCSN 权重校验未通过："+HeptaAccessibilityService.message(invalid),invalid);}
    }
    private void chooseLocalModelFromOwnerButton(){
        if(recoveryOnlyMode)return;
        invalidateAutomaticStart();
        final LocalProbeApplication app=(LocalProbeApplication)getApplication();
        if(profileCatalogueLoading||!app.canChangeLocalModelSettings(false)){
            localModelSettingsState.setText("请先等待任务、后台空间和模型队列完全空闲。");return;
        }
        new AlertDialog.Builder(this).setTitle("内置 HCSN Razr · GPU")
                .setMessage("本地产生并完成权重编辑的版本 1，随应用内置。启动原任务时校验权重并创建离屏 GPU。旧语言模型已退役。")
                .setNegativeButton("关闭",null).setPositiveButton("保存 HCSN 配置",(dialog,which)->{
                    if(!controlUiCurrent())return;
                    try{
                        if(profileCatalogueLoading||!app.canChangeLocalModelSettings(false))
                            throw new IllegalStateException("当前任务或模型设置尚未空闲");
                        requireLocalModelFilesPresent(ModelProfile.HCSN_RAZR_EDIT1);
                        modelSettings.start(ModelProfile.HCSN_RAZR_EDIT1.id,"gpu",false);refresh();
                    }catch(Exception failure){localModelSettingsState.setText("HCSN 配置未更改："+HeptaAccessibilityService.message(failure));}
                }).show();
    }
    private void restoreLocalModelFromOwnerButton(){
        if(recoveryOnlyMode)return;
        invalidateAutomaticStart();
        LocalProbeApplication app=(LocalProbeApplication)getApplication();
        if(profileCatalogueLoading||!app.canChangeLocalModelSettings(true)){
            localModelSettingsState.setText("当前没有可恢复的配置，或任务和模型队列尚未空闲。");return;
        }
        new AlertDialog.Builder(this).setTitle("恢复上一次模型配置")
                .setMessage("核验空闲后恢复上次保存前的本地模型设置。本次不会启动推理或操作应用。")
                .setNegativeButton("取消",null).setPositiveButton("恢复",(dialog,which)->{
                    if(!controlUiCurrent())return;
                    try{
                        if(profileCatalogueLoading||!app.canChangeLocalModelSettings(true))
                            throw new IllegalStateException("当前空闲状态已变化");
                        modelSettings.start(null,null,true);refresh();
                    }catch(Exception error){localModelSettingsState.setText("未开始恢复："+HeptaAccessibilityService.message(error));}
                }).show();
    }
    @Override public void onLocalModelSettingsChanged(){
        if(!controlUiCurrent())return;
        refresh();
    }

    /** The actual visible owner button binds either the personal MainActivity
     * or the separately validated background controller; no screen is migrated. */
    /** Fresh SDK-visible Main VD facts; host unique ID stays a reference.
     * The root peer independently binds the actual TaskInfo/Binder and display. */
    private OrdinaryMainVirtualEntry ordinaryMainVirtualEntry()throws Exception{
        android.view.Display display=getDisplay();Intent intent=getIntent();
        if(getClass()!=MainActivity.class||android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()
                ||!controlUiCurrent()||isFinishing()||isDestroyed()||!hasWindowFocus()
                ||getWindow()==null||!getWindow().getDecorView().isShown()
                ||display==null||intent==null||getComponentName()==null)
            throw new IllegalArgumentException("MAIN_VD_OWNER_NOT_VISIBLE");
        android.content.pm.ActivityInfo info=getPackageManager().getActivityInfo(getComponentName(),0);
        if(info==null||info.applicationInfo==null||info.targetActivity!=null
                ||!OrdinaryMainVirtualEntry.PACKAGE.equals(info.packageName)
                ||!MainActivity.class.getName().equals(info.name)
                ||!Intent.ACTION_MAIN.equals(intent.getAction())
                ||!intent.hasCategory(Intent.CATEGORY_LAUNCHER))
            throw new IllegalArgumentException("MAIN_VD_MANIFEST_OR_INTENT");
        return OrdinaryMainVirtualEntry.bind(android.os.Process.myUid(),info.applicationInfo.uid,
                getTaskId(),display.getDisplayId(),display.getFlags(),display.getName(),display.isValid(),isTaskRoot(),
                getComponentName().flattenToString(),info.launchMode,info.taskAffinity,intent.getFlags(),
                intent.getIntExtra(BackgroundControlEntry.DISPLAY_EXTRA,-1),
                intent.getStringExtra(BackgroundControlEntry.UNIQUE_EXTRA),
                intent.getStringExtra(BackgroundControlEntry.NAME_EXTRA),
                intent.getStringExtra(BackgroundControlEntry.GENERATION_EXTRA));
    }
    private org.trillionnium.hepta.background.PublicPermissionControllerUi.Locator controllerUiFromOwnerButton(String owner)throws Exception{
        android.app.Activity activity=this;
        if(activity==null||android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())
            throw new IllegalArgumentException("CONTROLLER_UI_MAIN_THREAD_REQUIRED");
        android.view.Display actual=activity.getDisplay();
        if(actual==null||!actual.isValid())throw new IllegalArgumentException("CONTROLLER_UI_DISPLAY_UNAVAILABLE");
        if(actual.getDisplayId()>1&&activity.getClass()==MainActivity.class){
            OrdinaryMainVirtualEntry current=ordinaryMainVirtualEntry();
            return org.trillionnium.hepta.background.PublicPermissionControllerUi.fromOrdinaryMainVirtualButton(
                    android.os.Process.myUid(),android.os.Process.myPid(),current.task,current.display,
                    android.os.SystemClock.elapsedRealtime(),HeptaAccessibilityService.sha(owner.getBytes(java.nio.charset.StandardCharsets.UTF_8)),
                    current.hostUnique,current.name,current.generation);
        }
        if(actual.getDisplayId()>1){
            if(activity.getClass()!=BackgroundControlActivity.class||!controlUiCurrent()
                    ||activity.isFinishing()||activity.isDestroyed()||!activity.hasWindowFocus()
                    ||activity.getWindow()==null||!activity.getWindow().getDecorView().isShown()
                    ||activity.getApplicationInfo().uid!=android.os.Process.myUid())
                throw new IllegalArgumentException("CONTROLLER_UI_OWNER_BUTTON_NOT_VISIBLE");
            return ((BackgroundControlActivity)activity).permissionControllerLocator(
                    HeptaAccessibilityService.sha(owner.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
        }
        if(activity.getClass()!=MainActivity.class||activity.isFinishing()||activity.isDestroyed()||!activity.hasWindowFocus()
                ||activity.getWindow()==null||!activity.getWindow().getDecorView().isShown()
                ||activity.getComponentName()==null
                ||!org.trillionnium.hepta.background.PublicPermissionControllerUi.COMPONENT.equals(activity.getComponentName().flattenToString())
                ||activity.getApplicationInfo().uid!=android.os.Process.myUid())
            throw new IllegalArgumentException("CONTROLLER_UI_OWNER_BUTTON_NOT_VISIBLE");
        return org.trillionnium.hepta.background.PublicPermissionControllerUi.fromMainActivityButton(
                android.os.Process.myUid(),android.os.Process.myPid(),activity.getTaskId(),actual.getDisplayId(),
                android.os.SystemClock.elapsedRealtime(),HeptaAccessibilityService.sha(owner.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
    }
    private boolean beginTask(String owner,String source,String nonceSha){
        if(recoveryOnlyMode||!controlUiCurrent())return false;
        if(!GeneralAppStartPresentation.hasTask(owner)){
            if(startReadinessTitle!=null)startReadinessTitle.setText("请输入本次任务");
            if(startReadinessMessage!=null)startReadinessMessage.setText(GeneralAppStartPresentation.EMPTY_TASK);
            if(taskState!=null)taskState.setText(GeneralAppStartPresentation.EMPTY_TASK);
            return false;
        }
        if((GuiOwlModelOnlySession.blocksWork(this)||LocalToolBenchmarkSession.blocksWork(this))){refresh(false);taskState.setText("本地只读资格仍在运行或清理未确认；普通任务未开始。");return false;}
        if(!TaskStartReadiness.backgroundExecutionAllowed(generalMode(),backgroundMode!=null&&backgroundMode.isChecked())){
            if(startReadinessTitle!=null)startReadinessTitle.setText("请选择后台执行方式");
            if(startReadinessMessage!=null)startReadinessMessage.setText(TaskStartReadiness.BACKGROUND_ONLY);
            if(taskState!=null)taskState.setText(TaskStartReadiness.BACKGROUND_ONLY);
            return false;
        }
        if(generalMode())return beginGeneralTask(owner,source);
        try{
            if(tasks.isRunning()||tasks.isBlocked()||engine.isBusy())throw new IllegalStateException("已有本地请求正在运行或退出状态待确认");
            if(engine.configuration().profile.qwen4CompactV2())
                throw new IllegalStateException("Qwen4 当前使用通用后台任务，请启用通用模式并选择应用");
            if(automaticMode()){
                if(!backgroundMode.isChecked())throw new IllegalStateException("自动目标需要启用后台空间操作");
                return prepareAutomaticStart(owner,source,nonceSha);
            }
            if(!engine.modelFile().isFile())throw new IllegalStateException("所选本地模型尚未导入");
            LocalRuntimeConfig selectedModel=engine.configuration();
            if(selectedModel.profile.mobi047()&&!backgroundMode.isChecked())
                throw new IllegalStateException("35B专家流式模型需要启用后台虚拟屏幕并选择应用");
            if(selectedModel.profile.visual()){
                if(!new File(engine.modelDirectory(),VlmResultContract.named(selectedModel.profile.id).projectorFilename).isFile())
                    throw new IllegalStateException("本地视觉投影文件尚未导入");
                if(!backgroundMode.isChecked())throw new IllegalStateException("当前本地视觉模型需要启用后台操作并选择起始应用");
            }
            if(scopeLaunchError!=null)throw new IllegalStateException(scopeLaunchError);
            final TaskAuthorization originalAuthorization=TaskAuthorization.parse(owner);
            final TaskAuthorization authorization;
            final String expectedScope=scopeLaunch.claim(owner);
            final BackgroundSession.Selection selection;
            if(backgroundMode.isChecked()){
                if(!"user_button".equals(source))throw new IllegalStateException("后台应用范围只能由当前可见的开始按钮确认");
                QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(this);
                if(expectedScope!=null||MobiMindPrivateFiles.exists(new File(root.path,QualificationScope.FILE_NAME)))
                    throw new IllegalStateException("当前 qualification scope 已启用，后台任务不可启动；原范围保持不变");
                requireCurrentBackgroundChoice();
                BackgroundTaskTarget target=BackgroundTaskTarget.resolveExplicitSelection(owner,selectedBackgroundPackage(),backgroundPackages,selectedProfileTarget(),NativeOwnerDateClock.forOwner(owner));
                boolean independentProfile=selectedIndependentProfileDisplay();
                selection=new BackgroundSession.Selection(target,independentProfile,selectedIndependentPersonalDisplay(),
                        independentProfile&&target.profileTarget!=null&&org.trillionnium.hepta.background.ProfileTarget.CTRIP.equals(target.profileTarget.packageName)
                                ?controllerUiFromOwnerButton(owner):null);
                authorization=originalAuthorization.forExecutionSelection(selection);
                selection.requireTaskTarget(owner,authorization);
                if(authorization.requireFindAppBeforeOpen||!authorization.allowedTools.contains("open"))
                    throw new IllegalStateException("当前指令不允许打开所选后台起始应用，后台任务未启动");
            }else{selection=null;authorization=originalAuthorization;}
            if(!tasks.schedule(owner,source,nonceSha,expectedScope,authorization,selection,500))throw new IllegalStateException("本地任务未能取得唯一会话");
            scopeLaunch=scopeLaunch.accepted();
            InputMethodManager input=(InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);
            if(input!=null)input.hideSoftInputFromWindow(taskInput.getWindowToken(),0);
            if(selection==null&&!moveTaskToBack(true)){tasks.stop();taskState.setText("无法切换到手机前台画面，任务未开始");return false;}
            return true;
        }catch(Exception error){
            if(automaticMode()){automaticUiDetached();automaticStartFeedback="无法开始："+HeptaAccessibilityService.message(error);}
            taskState.setText("无法开始："+HeptaAccessibilityService.message(error));return false;
        }
    }

    private GeneralAppBudget selectedGeneralBudget(){
        return GeneralAppBudget.parse(getSharedPreferences("general-app-ui-v1",MODE_PRIVATE).getString("budget_id",GeneralAppBudget.STANDARD.id));
    }
    private void chooseGeneralTaskBudget(){
        if(!generalUiIdle(false,true))return;
        final GeneralAppBudget[] choices={GeneralAppBudget.STANDARD,GeneralAppBudget.EXTENDED};
        new AlertDialog.Builder(this).setTitle("本次后台任务时限")
                .setItems(new String[]{choices[0].label(),choices[1].label()},(dialog,index)->{
                    if(index<0||index>=choices.length||!generalUiIdle(false,false))return;
                    generalBudgetWriteFailed=!getSharedPreferences("general-app-ui-v1",MODE_PRIVATE).edit().putString("budget_id",choices[index].id).commit();
                    generalFeedback=generalBudgetWriteFailed?"任务时限未保存，请重新选择。":null;
                    automaticInputChanged();refresh(false);
                }).setNegativeButton("取消",null).show();
    }
    private boolean generalMode(){return generalAppMode!=null&&generalAppMode.isChecked();}
    private boolean generalAutomaticMode(){return GeneralAppPreferences.automatic(this);}
    private boolean generalUiIdle(boolean recovery,boolean focused){
        return controlUiCurrent()&&!isFinishing()&&!isDestroyed()&&(!focused||hasWindowFocus())
                &&!profileCatalogueLoading&&!generalCatalogueReads.busy()&&!automaticStartPending()&&((LocalProbeApplication)getApplication()).canUseGeneralApp(recovery);
    }
    /** Read-only controller metadata; unavailable observations are never authority. */
    final org.json.JSONObject generalStartControllerObservation()throws org.json.JSONException{
        org.json.JSONObject value=new org.json.JSONObject();
        try{
            android.view.Display display=getDisplay();
            value.put("component",getComponentName()==null?org.json.JSONObject.NULL:getComponentName().flattenToString())
                    .put("task_id",getTaskId()).put("display_id",display==null?-1:display.getDisplayId())
                    .put("validated",false);
            if(!controlUiCurrent())throw new IllegalStateException("CONTROL_ENTRY_NOT_CURRENT");
            if(getClass()==BackgroundControlActivity.class){
                BackgroundControlEntry current=((BackgroundControlActivity)this).startAttemptEntry();
                value.put("task_id",current.task).put("display_id",current.display).put("generation",current.generation)
                        .put("display_name",current.name).put("host_display_unique_id_reference",current.hostUnique)
                        .put("unique_id_observed_by_app",false).put("validated",true);
            }else if(getClass()==MainActivity.class&&display!=null&&display.getDisplayId()>1){
                OrdinaryMainVirtualEntry current=ordinaryMainVirtualEntry();
                value.put("task_id",current.task).put("display_id",current.display).put("generation",current.generation)
                        .put("display_name",current.name).put("host_display_unique_id_reference",current.hostUnique)
                        .put("unique_id_observed_by_app",false).put("validated",true);
            }else if(getClass()==MainActivity.class&&display!=null&&display.isValid()&&display.getDisplayId()<=1){
                value.put("generation",org.json.JSONObject.NULL).put("unique_id_observed_by_app",false).put("validated",true);
            }else throw new IllegalStateException("CONTROL_COMPONENT_OR_DISPLAY");
        }catch(Exception unavailable){value.put("validated",false).put("observation_error",HeptaAccessibilityService.message(unavailable));}
        return value;
    }
    private boolean beginGeneralTask(String owner,String source){
        // A new click never borrows the previous attempt when recording fails early.
        if(generalAttemptFeedback!=null&&generalAttemptFeedback.equals(generalFeedback))generalFeedback=null;
        generalStartAttempt=null;generalAttemptFeedback=null;
        GeneralAppStartAttempt attempt=null;boolean preparingUi=true;
        try{
            boolean automatic=generalAutomaticMode();
            String budgetId=getSharedPreferences("general-app-ui-v1",MODE_PRIVATE).getString("budget_id",GeneralAppBudget.STANDARD.id);
            attempt=GeneralAppStartAttempt.fromOwnerButton(this,engine,owner,source,automatic,automatic?null:generalSelection,budgetId,!generalBudgetWriteFailed);
            generalStartAttempt=attempt;generalAttemptFeedback=null;attempt.requirePreparing();
            if(!"user_button".equals(source)||!generalUiIdle(false,true)||!startTask.isShown())
                throw new IllegalStateException("请从当前 Hepta 控制页明确开始通用任务。");
            if(!getSharedPreferences("general-app-ui-v1",MODE_PRIVATE).getBoolean("enabled",true))
                throw new IllegalStateException("执行模式已变化，请重新选择。");
            final LocalModelEngine.RuntimeGeneration startRuntime=engine.runtimeGeneration();
            attempt.requireRuntime(startRuntime);
            GeneralAppStartModelAdmission.require(startRuntime.configuration(),()->engine.requireHcsnModel(startRuntime));
            attempt.requireRuntime(startRuntime);
            QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(this);
            if(scopeLaunchError!=null||scopeLaunch.claim(owner)!=null||MobiMindPrivateFiles.exists(new File(root.path,QualificationScope.FILE_NAME)))
                throw new IllegalStateException("当前 qualification scope 尚未退出，普通通用任务未开始。");
            if(generalBudgetWriteFailed)throw new IllegalStateException("任务时限未保存，请重新选择。");
            final GeneralAppBudget budget=selectedGeneralBudget();
            NativeAppGoal permissionGoal=GeneralAppPermissionPreparation.recognizedOwner(owner);
            GeneralAppPermissionPreparation.Start permissionStart=permissionGoal==null?null:
                    GeneralAppPermissionPreparation.Start.fromOwnerButtonWithRuntimeHandoff(this,permissionGoal,controllerUiFromOwnerButton(owner),attempt);
            if(!automatic)GeneralAppPreferences.requireSaved(this,generalSelection);
            // All following exceptions belong to Session's own recorded boundary
            // or to an admitted/unknown handoff, never to this UI preparation catch.
            preparingUi=false;
            if(automatic)generalApp.startAutomatic(owner,permissionStart,budget,attempt);
            else generalApp.start(generalSelection,owner,permissionStart,budget,attempt);
            generalFeedback=null;generalAttemptFeedback=null;
            InputMethodManager input=(InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);
            if(input!=null)input.hideSoftInputFromWindow(taskInput.getWindowToken(),0);
            refresh(false);return true;
        }catch(Exception failed){
            if(preparingUi&&attempt!=null)attempt.rejectBeforeHandoff(failed);
            generalAttemptFeedback=attempt==null?"暂不能开始通用任务：本次开始证据未能保存，任务未派发。\n"+HeptaAccessibilityService.message(failed)
                    :attempt.failurePresentation(failed);
            generalFeedback=generalAttemptFeedback;refresh(false);return false;
        }
    }
    /** Exact read ownership is independent of its UI epoch. Completion is not
     * subprocess cleanup authority and releases no App lease or journal. */
    static final class GeneralCatalogueReads {
        static final class Operation {
            final long uiEpoch;private boolean started,completed,presentationFailed;
            private Operation(long epoch){uiEpoch=epoch;}
        }
        static final class Result<T> {
            final T value;final Exception failure;
            Result(T value,Exception failure){this.value=value;this.failure=failure;}
        }
        private Operation current;
        synchronized Operation begin(long epoch){
            if(current!=null)throw new IllegalStateException("原应用目录或安装身份读取尚未结束");
            current=new Operation(epoch);return current;
        }
        synchronized boolean busy(){return current!=null;}
        <T> Result<T> execute(Operation expected,java.util.concurrent.Callable<T> read){
            synchronized(this){
                if(expected==null||current!=expected||expected.started||expected.completed||read==null)
                    throw new IllegalStateException("original catalogue read required");
                expected.started=true;
            }
            try{return new Result<T>(read.call(),null);}
            catch(Exception failure){return new Result<T>(null,failure);}
            finally{synchronized(this){expected.completed=true;}}
        }
        synchronized boolean startFailed(Operation expected){
            if(expected==null||current!=expected||expected.started||expected.completed)return false;
            expected.completed=true;return true;
        }
        synchronized boolean releaseCompleted(Operation expected){
            if(expected==null||current!=expected||!expected.completed)return false;
            current=null;return true;
        }
        /** No-result failure is not selection success. The original unchecked
         * failure still reaches the thread's uncaught handler. If UI notification
         * fails, resume can retire this finished read even in the same epoch. */
        void runWorker(Operation expected,Runnable worker,Runnable failedNotification){
            try{worker.run();}
            catch(RuntimeException|Error failed){
                try{
                    if(abandonAfterWorkerFailure(expected)&&failedNotification!=null)failedNotification.run();
                }finally{throw failed;}
            }
        }
        private synchronized boolean abandonAfterWorkerFailure(Operation expected){
            if(expected==null||current!=expected)return false;
            if(!expected.started)expected.completed=true;
            if(!expected.completed)return false;
            expected.presentationFailed=true;return true;
        }
        synchronized boolean presentationFailed(Operation expected){
            return expected!=null&&current==expected&&expected.completed&&expected.presentationFailed;
        }
        synchronized Operation completedWithoutCurrentResult(long epoch){
            return current!=null&&current.completed&&(current.presentationFailed||current.uiEpoch!=epoch)?current:null;
        }
    }
    private GeneralCatalogueReads.Operation beginGeneralCatalogueRead(long epoch,String progress){
        if(profileCatalogueLoading)throw new IllegalStateException("原应用读取尚未结束");
        GeneralCatalogueReads.Operation op=generalCatalogueReads.begin(epoch);
        profileCatalogueLoading=true;generalFeedback=progress;refresh(false);return op;
    }
    private boolean releaseGeneralCatalogueRead(GeneralCatalogueReads.Operation op){
        if(!generalCatalogueReads.releaseCompleted(op))return false;
        profileCatalogueLoading=false;return true;
    }
    private void showGeneralCatalogueReadNotApplied(){
        generalFeedback="本次应用读取已结束；当前控制页未接纳结果，原选择保持不变。请重新选择应用。";
        if(controlUiCurrent()&&accessibilityUiStarted&&!isFinishing()&&!isDestroyed())refresh(false);
    }
    private boolean acceptGeneralCatalogueRead(GeneralCatalogueReads.Operation op){
        boolean failedPresentation=generalCatalogueReads.presentationFailed(op);
        if(!releaseGeneralCatalogueRead(op))return false;
        if(failedPresentation||op.uiEpoch!=generalChoiceEpoch||!generalUiIdle(false,true)){
            showGeneralCatalogueReadNotApplied();return false;
        }
        return true;
    }
    private void reconcileCompletedGeneralCatalogueRead(){
        GeneralCatalogueReads.Operation op=generalCatalogueReads.completedWithoutCurrentResult(generalChoiceEpoch);
        if(op!=null&&releaseGeneralCatalogueRead(op))showGeneralCatalogueReadNotApplied();
    }
    private void finishAbandonedGeneralCatalogueRead(GeneralCatalogueReads.Operation op){
        if(!generalCatalogueReads.presentationFailed(op)||!releaseGeneralCatalogueRead(op))return;
        generalFeedback="应用读取异常退出，未应用结果，原选择保持不变。请重新选择应用。";
        if(controlUiCurrent()&&accessibilityUiStarted&&!isFinishing()&&!isDestroyed())refresh(false);
    }
    private void dispatchGeneralCatalogueRead(GeneralCatalogueReads.Operation op,Runnable worker,String name){
        try{new Thread(()->generalCatalogueReads.runWorker(op,worker,
                ()->runOnUiThread(()->finishAbandonedGeneralCatalogueRead(op))),name).start();}
        catch(RuntimeException|Error failed){
            if(generalCatalogueReads.startFailed(op)&&releaseGeneralCatalogueRead(op)){
                generalFeedback="应用读取线程未开始，原选择保持不变："+HeptaAccessibilityService.message(failed);refresh(false);
            }
            if(failed instanceof Error)throw (Error)failed;
        }
    }
    interface QualificationScopePresence {boolean exists()throws Exception;}
    /** A read-only sample; it neither clears a scope nor accepts an expired one. */
    static String qualificationScopeStartIssue(String launchError,QualificationScope.Launch launch,
            String owner,QualificationScopePresence presence){
        if(launchError!=null)return "本次限定测试范围的界面身份无法确认，普通通用任务未开始。";
        try{
            if(launch==null||presence==null)throw new IllegalStateException("scope read unavailable");
            if(launch.claim(owner)!=null)return "本次控制页仍绑定限定测试范围，请退出该原范围后再开始普通通用任务。";
            if(presence.exists())return "限定测试范围 qualification-scope.json 仍存在，普通通用任务未开始。请通过该范围原有退出流程完成核验；“停止”不会删除它。";
            return null;
        }catch(Exception unavailable){
            return "无法只读核验当前限定测试范围，普通通用任务未开始。原范围与记录保持不变。";
        }
    }
    private String qualificationScopeStartIssue(String owner){
        return qualificationScopeStartIssue(scopeLaunchError,scopeLaunch,owner,()->{
            QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(this);
            return MobiMindPrivateFiles.exists(new File(root.path,QualificationScope.FILE_NAME));
        });
    }
    private void chooseGeneralInstalledApp(){
        if(!generalUiIdle(false,true))return;
        final long epoch=++generalChoiceEpoch;
        final GeneralCatalogueReads.Operation operation=beginGeneralCatalogueRead(epoch,"正在读取工作资料中的已安装应用……");
        dispatchGeneralCatalogueRead(operation,()->{
            final GeneralCatalogueReads.Result<java.util.List<GeneralAppPreferences.Candidate>> read=
                    generalCatalogueReads.execute(operation,()->GeneralAppPreferences.catalogue(getApplicationContext()));
            final java.util.List<GeneralAppPreferences.Candidate> candidates=read.value;
            final String failure=read.failure==null?null:HeptaAccessibilityService.message(read.failure);
            runOnUiThread(()->{
                if(!acceptGeneralCatalogueRead(operation))return;
                if(failure!=null||candidates==null||candidates.isEmpty()){
                    generalFeedback=failure==null?"工作资料中没有可选择的已安装应用；个人空间应用不会自动复制。":failure;refresh(false);return;
                }
                LocalRuntimeConfig pickerRuntime=null;
                try{pickerRuntime=engine.configuration();}
                catch(IllegalStateException unavailable){/* Picker text only; readiness and Start still reject invalid configuration. */}
                String[] labels=new String[candidates.size()+1];labels[0]=GeneralAppSession.generalBoundTextToolsConfiguration(pickerRuntime)||GeneralAppSession.generalExplicitVisualToolsConfiguration(pickerRuntime)||pickerRuntime.hcsnConfiguration()
                        ?"按指令开头的应用名称选择（需唯一匹配）":"由本机模型根据指令自动选择";
                for(int n=0;n<candidates.size();n++)labels[n+1]=candidates.get(n).label();
                new AlertDialog.Builder(this).setTitle("选择工作资料应用的方式")
                        .setItems(labels,(dialog,which)->{
                            if(epoch!=generalChoiceEpoch||!generalUiIdle(false,false)||!(dialog instanceof android.app.Dialog)
                                    ||((android.app.Dialog)dialog).getWindow()==null||!((android.app.Dialog)dialog).getWindow().getDecorView().hasWindowFocus()
                                    ||which<0||which>=labels.length)return;
                            if(which==0){
                                try{GeneralAppPreferences.automatic(this,true);generalFeedback=null;}
                                catch(Exception invalid){generalFeedback=HeptaAccessibilityService.message(invalid);}
                                refresh(false);return;
                            }
                            resolveGeneralSelection(candidates.get(which-1),epoch);
                        }).setNegativeButton("取消",null).show();
                generalFeedback=null;refresh(false);
            });
        },"hepta-general-app-catalogue");
    }
    private void resolveGeneralSelection(GeneralAppPreferences.Candidate candidate,long epoch){
        final GeneralCatalogueReads.Operation operation=beginGeneralCatalogueRead(epoch,"正在核验所选应用的版本、签名与工作资料身份……");
        dispatchGeneralCatalogueRead(operation,()->{
            final GeneralCatalogueReads.Result<GeneralAppPreferences.Selection> read=
                    generalCatalogueReads.execute(operation,()->candidate.resolve(getApplicationContext()));
            final GeneralAppPreferences.Selection result=read.value;
            final String failure=read.failure==null?null:HeptaAccessibilityService.message(read.failure);
            runOnUiThread(()->{
                if(!acceptGeneralCatalogueRead(operation))return;
                try{
                    if(result==null)throw new IllegalStateException(failure==null?"所选应用核验未完成":failure);
                    GeneralAppPreferences.save(this,result);GeneralAppPreferences.automatic(this,false);
                    generalSelection=result;generalFeedback=null;generalAppMode.setChecked(true);
                }catch(Exception invalid){generalFeedback=HeptaAccessibilityService.message(invalid);}
                refresh(false);
            });
        },"hepta-general-app-selection");
    }
    /** UI presentation only. Call the original native-domain lease condition;
     * recover() independently re-reads and rechecks it before claiming work. */
    static long generalRecoveryWaitMillis(org.trillionnium.hepta.background.GeneralAppContract.Lease lease,
            int currentBoot,long now)throws Exception{
        if(lease==null)throw new IllegalArgumentException("GENERAL_RECOVERY_UI_LEASE_REQUIRED");
        try{lease.requireExpired(currentBoot,now);return 0;}
        catch(Exception notReady){
            if(!"GENERAL_RECOVERY_NOT_EXPIRED".equals(notReady.getMessage()))throw notReady;
            return Math.subtractExact(Math.addExact(lease.expires,2001L),now);
        }
    }
    static String generalRecoveryWaitMessage(long millis){
        if(millis<=0)throw new IllegalArgumentException("GENERAL_RECOVERY_UI_WAIT_REQUIRED");
        long seconds=1+(millis-1)/1000;
        return "上一次任务仍在原租约保护期内，约 "+seconds+" 秒后可核验清理。原任务不会恢复。";
    }
    private String refreshGeneralRecovery(boolean pending){
        recoverGeneralApp.removeCallbacks(generalRecoveryExpiryRefresh);
        String blocked=null;long wait=-1;
        if(pending){
            try{
                org.trillionnium.hepta.background.GeneralAppContract.Lease original=GeneralAppSession.pending(this);
                int boot=Settings.Global.getInt(getContentResolver(),Settings.Global.BOOT_COUNT);
                wait=generalApp.canRecoverRetiredOwner(original)?0:generalRecoveryWaitMillis(original,boot,android.os.SystemClock.elapsedRealtime());
                if(wait>0)blocked=generalRecoveryWaitMessage(wait);
            }catch(Exception unknown){blocked="无法核验上一次任务的原租约和启动时钟，暂不能清理。";}
        }
        recoverGeneralApp.setEnabled(pending&&blocked==null&&generalUiIdle(true,false));
        // One removable UI refresh, never a cleanup call or a new task deadline.
        if(wait>0&&accessibilityUiStarted&&!generalApp.running())
            recoverGeneralApp.postDelayed(generalRecoveryExpiryRefresh,wait);
        return blocked;
    }
    /** Presentation only: the original business result is independent of detailed history visibility. */
    static String generalAppSelectionText(String selectionMessage,String modeMessage,String previousResult){
        return selectionMessage+modeMessage+(previousResult==null?"":"\n\n上次通用任务结果\n"+previousResult);
    }
    /** Fixed-footer presentation only; full task identity and original result stay in the general history. */
    static String generalAppTaskStateText(String currentMessage){
        if(currentMessage==null)return "";
        if(!(currentMessage.startsWith("任务 · ")||currentMessage.startsWith("原任务清理 · ")
                ||currentMessage.startsWith("原任务独立退出核验 · ")))return currentMessage;
        int task=currentMessage.indexOf("\n任务 ");
        if(task<0)return currentMessage;
        int value=currentMessage.indexOf('\n',task+1);
        if(value<0||value+1>=currentMessage.length()
                ||!currentMessage.substring(task+4,value).matches("[0-9a-f]{32}"))return currentMessage;
        return currentMessage.substring(value+1);
    }
    /** These are settings-event records, not claims about the current task's inference. */
    static String modelSettingsPresentation(String settingsPresentation,boolean automaticPresentation,boolean generalPresentation){
        if((automaticPresentation||generalPresentation)&&(settingsPresentation.startsWith("已保存本地模型配置。下一次请求使用 ")
                ||settingsPresentation.startsWith("已恢复上次配置。下一次请求使用 ")))
            return "上次模型设置记录："+settingsPresentation.replace("下一次请求使用 ","保存配置为 ")
                    .replace("本次没有运行推理；","该次设置未运行推理；");
        if((automaticPresentation||generalPresentation)&&settingsPresentation.startsWith("模型设置未完成："))
            return "上次模型设置记录："+settingsPresentation.replace("未启动任何推理","该次设置未启动推理");
        return settingsPresentation;
    }
    /** Read already initialized Main-thread state; never reserve, recover or start anything. */
    private GeneralAppStartPresentation.Issue generalIdlePresentation(boolean pending,String recoveryWait,boolean qualificationBusy){
        GeneralAppStartPresentation.Idle value=new GeneralAppStartPresentation.Idle();
        value.generalCancellation=generalApp.cancellationPending();value.generalCatalogueCleanup=generalApp.catalogueCleanupPending();
        value.generalPending=pending;value.generalRecoveryWait=recoveryWait;value.generalRecoveryAvailable=recoverGeneralApp.isEnabled();
        value.taskRunning=tasks.isRunning();value.automaticPreparing=automaticStartPending();
        value.taskRecovering=tasks.isRecovering();value.taskBlocked=tasks.isBlocked();value.backgroundLease=tasks.hasBackgroundLease();
        value.readonlyRunning=explicitReadOnly!=null&&explicitReadOnly.running()||contactsModelRead!=null&&contactsModelRead.running();
        value.readonlyPending=recoverExplicitApp!=null&&recoverExplicitApp.getVisibility()==View.VISIBLE||recoverContactsModelRead!=null&&recoverContactsModelRead.getVisibility()==View.VISIBLE;
        value.readonlyRecoveryAvailable=recoverExplicitApp!=null&&recoverExplicitApp.isEnabled()||recoverContactsModelRead!=null&&recoverContactsModelRead.isEnabled();
        value.agentRunning=explicitAgent!=null&&explicitAgent.running();
        value.agentPending=recoverExplicitAgent!=null&&recoverExplicitAgent.getVisibility()==View.VISIBLE;
        value.agentRecoveryAvailable=recoverExplicitAgent!=null&&recoverExplicitAgent.isEnabled();
        value.catalogueLoading=profileCatalogueLoading;value.permissionBusy=backgroundPermission.blocksOtherWork();
        value.settingsBusy=modelSettings.isBusy();value.importBusy=modelImport.isBusy();
        value.settingsBlocked=engine.settingsBlocked();value.settingsRecoveryAvailable=restoreLocalModel.isEnabled();
        value.diagnosticBusy=qualificationBusy||mobi048Diagnostic.isBusy()||mobi048Diagnostic.isBlocked()
                ||qwen4Diagnostic.isBusy()||qwen4Diagnostic.isBlocked()||visualDiagnostic.isBusy()||visualDiagnostic.isBlocked()
                ||uiVenusDiagnostic.isBusy()||uiVenusDiagnostic.isBlocked();
        value.modelBusy=engine.isBusy();
        return GeneralAppStartPresentation.idle(value);
    }
    /** Select an existing visible control only; the owner still invokes its unchanged listener. */
    private void generalIdleTarget(GeneralAppStartPresentation.Target target){
        switch(target){
            case GENERAL_RECOVERY:generalReadinessTarget=recoverGeneralApp;break;
            case READONLY_RECOVERY:generalReadinessTarget=recoverContactsModelRead!=null&&recoverContactsModelRead.getVisibility()==View.VISIBLE?recoverContactsModelRead:recoverExplicitApp;break;
            case AGENT_RECOVERY:generalReadinessTarget=recoverExplicitAgent;break;
            case BACKGROUND_RECOVERY:generalReadinessTarget=recoveryCard;break;
            case STOP:generalReadinessTarget=stopTask;break;
            case PERMISSION:generalReadinessTarget=backgroundPermissionState;break;
            case MODEL_SETTINGS:generalReadinessTarget=localModelSettingsState;break;
            case MODEL_RESTORE:generalReadinessTarget=restoreLocalModel;break;
            case MODEL_IMPORT:generalReadinessTarget=localModelImportState;break;
            case MODEL_STATUS:generalReadinessTarget=modelInfo;break;
            case DIAGNOSTICS:generalReadinessTarget=diagnostics;generalReadinessDiagnostics=true;break;
            default:generalReadinessTarget=null;
        }
    }
    private void refreshGeneralApp(boolean accessibilityReady,boolean configReady,boolean busy,LocalRuntimeConfig runtime){
        if(generalApp==null||generalAppMode==null)return;
        generalReadinessTarget=null;generalReadinessDiagnostics=false;
        boolean selected=generalSelection!=null,automatic=generalAutomaticMode();
        taskInput.setHint(GeneralAppStartPresentation.taskHint(generalMode(),automatic));
        GeneralAppBudget budget=null;try{budget=selectedGeneralBudget();}catch(IllegalArgumentException invalid){}
        if(generalStartAttempt!=null&&(!generalStartAttempt.current(this,engine.runtimeGeneration(),taskInput.getText().toString(),
                automatic,GeneralAppStartAttempt.selectionKey(automatic?null:generalSelection),budget==null?null:budget.id)
                ||generalApp.running()&&generalStartAttempt.rejectedOrUnavailable())){
            if(generalAttemptFeedback!=null&&generalAttemptFeedback.equals(generalFeedback))generalFeedback=null;
            generalStartAttempt=null;generalAttemptFeedback=null;
        }
        boolean currentStartRefusal=generalStartAttempt!=null&&generalStartAttempt.rejectedOrUnavailable();
        chooseGeneralBudget.setText(budget==null?"任务时限：请选择":"任务时限："+budget.label());
        chooseGeneralBudget.setEnabled(generalUiIdle(false,false));
        chooseGeneralBudget.setVisibility(generalMode()?View.VISIBLE:View.GONE);
        boolean boundText=GeneralAppSession.generalBoundTextToolsConfiguration(runtime);
        boolean explicitVisual=GeneralAppSession.generalExplicitVisualToolsConfiguration(runtime);
        boolean explicitHcsn=runtime!=null&&runtime.hcsnConfiguration();
        chooseGeneralApp.setText(automatic?"本次应用：按指令选择（更改）":
                selected?"本次应用："+generalSelection.choice.label+"（更改）":"选择本次通用任务应用");
        chooseGeneralApp.setEnabled(generalUiIdle(false,false));
        generalAppMode.setChecked(true);generalAppMode.setEnabled(false);
        boolean pending=GeneralAppSession.hasPending(this);
        boolean showGeneralState=generalMode()||generalApp.running()||pending;
        chooseGeneralApp.setVisibility(generalMode()?View.VISIBLE:View.GONE);
        generalAppHelp.setVisibility(View.VISIBLE);
        generalAppHelp.setText(generalMode()
                ?"选择笔记应用并输入标题和正文，HCSN 在独立后台屏幕生成操作提案，读取结果后继续。其它应用流程仍待接入。"
                :"通用任务已关闭，开始按钮将使用旧版任务设置。要让本机模型在独立后台屏幕操作工作资料应用，请启用上方“通用任务”；若开关暂不可用，请先等待当前任务结束并完成退出核验。");
        recoverGeneralApp.setVisibility(pending?View.VISIBLE:View.GONE);String recoveryWait=refreshGeneralRecovery(pending);
        String selectionMessage=automatic?(boundText||explicitVisual||explicitHcsn?"将解析指令明确指定的工作资料应用":"将解析明确的应用名称，或由本机模型选择工作资料应用"):selected?"当前选择："+generalSelection.label():"尚未选择通用任务应用";
        String modeMessage=!generalMode()?"\n通用任务开关已关闭。启用后输入指令并点击开始，才会使用当前选择方式。":"";
        // This changes presentation only. Pending cleanup and current feedback stay fully visible.
        boolean historyOnly=!busy&&!generalApp.running()&&!pending&&!generalApp.cancellationPending()&&generalFeedback==null;
        if(!historyOnly)generalAppHistoryExpanded=false;
        generalAppSelection.setText(generalAppSelectionText(selectionMessage,modeMessage,generalApp.lastTaskResult()));
        generalAppSelection.setVisibility(showGeneralState&&historyOnly?View.VISIBLE:View.GONE);
        showGeneralAppHistory.setVisibility(showGeneralState&&historyOnly?View.VISIBLE:View.GONE);
        showGeneralAppHistory.setText(generalAppHistoryExpanded?"任务与清理记录（收起）":"任务与清理记录（展开）");
        generalAppState.setVisibility(showGeneralState&&(!historyOnly||generalAppHistoryExpanded)?View.VISIBLE:View.GONE);
        generalAppState.setText(selectionMessage+"\n"+(generalFeedback==null?generalApp.message():generalFeedback)
                +(recoveryWait==null?"":"\n"+recoveryWait)+modeMessage);
        GeneralAppStartPresentation.TaskView taskView=GeneralAppStartPresentation.taskView(
                generalApp.uiTaskState(),taskInput.getText().toString(),generalFeedback,currentStartRefusal,
                pending||generalApp.cancellationPending());
        generalTaskCard.setVisibility(showGeneralState?View.VISIBLE:View.GONE);
        generalTaskTitle.setText(taskView.title);generalTaskSummary.setText(taskView.summary);generalTaskContext.setText(taskView.context);
        generalTaskDetailText=taskView.details;generalTaskDetails.setVisibility(taskView.details.isEmpty()?View.GONE:View.VISIBLE);

        if(generalMode()){
            boolean modelReady=configReady&&cachedModelFilePresent&&GeneralAppSession.generalToolsConfiguration(runtime)
                    &&(!automatic||GeneralAppSession.generalAutomaticToolsConfiguration(runtime));
            String scopeIssue=qualificationScopeStartIssue(taskInput.getText().toString());
            boolean ready=accessibilityReady&&(automatic||selected)&&modelReady&&budget!=null&&!generalBudgetWriteFailed&&scopeIssue==null&&generalUiIdle(false,false);
            boolean qualificationBusy=(GuiOwlModelOnlySession.blocksWork(this)||LocalToolBenchmarkSession.blocksWork(this));
            boolean hasTask=GeneralAppStartPresentation.hasTask(taskInput.getText().toString());
            startTask.setEnabled(GeneralAppStartPresentation.enabled(ready&&!qualificationBusy,taskInput.getText().toString()));startReadiness=null;
            // Keep the original admission, with an additional empty-task refusal.
            // A later explicit click takes a new sample; rejection never becomes a permanent lock.
            startReadinessTitle.setText(ready&&!qualificationBusy&&!hasTask?"请输入本次任务":
                    GeneralAppStartAttempt.readinessTitle(generalApp.running(),ready&&!qualificationBusy&&hasTask,currentStartRefusal));
            GeneralAppStartPresentation.Issue idleIssue=!ready||qualificationBusy?generalIdlePresentation(pending,recoveryWait,qualificationBusy):null;
            boolean settingsRecovery=idleIssue!=null&&idleIssue.target==GeneralAppStartPresentation.Target.MODEL_RESTORE;
            String message=generalApp.running()?generalApp.message():budget==null||generalBudgetWriteFailed?"请重新选择并保存本次任务时限。":!accessibilityReady?"请先启用 Hepta 无障碍服务。":!automatic&&!selected?
                    "点击“选择本次通用任务应用”，明确选择工作资料中的一个应用。":settingsRecovery?idleIssue.message:!configReady?"本地模型配置需要修正，请查看模型状态。":!cachedModelFilePresent?"当前模型文件尚未准备齐全，请选择或导入本地模型。":!modelReady?
                    (automatic?"按指令选择应用需要导入并选择支持的本机文本工具模型，或 LFM3-VL 的 tools 模式；视觉模式需明确应用名称。":"选择并导入本机文本工具模型，或明确选择本机视觉模型的 tools 模式。"):scopeIssue!=null?scopeIssue:idleIssue!=null?idleIssue.message:!hasTask?GeneralAppStartPresentation.EMPTY_TASK:
                    explicitVisual&&automatic?"请在指令开头明确应用名称，或手动选择应用；视觉模型会在该应用的后台空间读取页面并推理。任务时限："+budget.label()+"。":
                    boundText&&automatic?"请在指令开头明确应用名称，或手动选择应用；专家流式模型将在该应用的后台空间读取页面后推理。任务时限："+budget.label()+"。":
                    "输入普通指令并点击开始。任务时限："+budget.label()+"。";
            startReadinessMessage.setText(generalFeedback==null?message:generalFeedback
                    +(!generalApp.running()&&idleIssue!=null&&!generalFeedback.equals(message)?"\n"+message:""));
            if(!generalApp.running()){
                if(budget==null||generalBudgetWriteFailed)generalReadinessTarget=chooseGeneralBudget;
                else if(!accessibilityReady)generalReadinessTarget=accessibility;
                else if(!automatic&&!selected)generalReadinessTarget=chooseGeneralApp;
                else if(settingsRecovery)generalIdleTarget(idleIssue.target);
                else if(!modelReady)generalReadinessTarget=chooseLocalModel;
                else if(scopeIssue!=null)generalReadinessTarget=null;
                else if(idleIssue!=null)generalIdleTarget(idleIssue.target);
                else if(!hasTask)generalReadinessTarget=taskInput;
            }
            showStartReadiness.setVisibility(generalReadinessTarget==null?View.GONE:View.VISIBLE);
            backgroundSummary.setText(automatic?(boundText||explicitVisual||explicitHcsn?"仅在指令明确指定应用的独立后台屏幕执行任务。":"本机模型选择工作资料应用后，仅在该应用的独立后台屏幕执行任务。"):"通用模式仅操作已选工作资料应用的独立后台屏幕；旧版应用范围设置不用于本次任务。");
            backgroundMode.setEnabled(false);automaticTargetMode.setEnabled(false);pickAutomaticTargets.setEnabled(false);pickAutomaticInstance.setEnabled(false);
            pickBackgroundApps.setEnabled(false);pickProfileTarget.setEnabled(false);initialBackgroundApp.setEnabled(false);
            independentProfileDisplay.setEnabled(false);independentPersonalDisplay.setEnabled(false);
            taskState.setText(taskView.footer);
        }
        refreshGeneralConfirmation();
    }
    @Override public void onGeneralAppChanged(){if(controlUiCurrent()){refresh(false);if(noteResults!=null)noteResults.changed(generalApp.lastTaskResult());}}
    boolean generalConfirmationUiCurrent(){
        boolean dialogFocused=generalConfirmationDialog!=null&&generalConfirmationDialog.isShowing()
                &&generalConfirmationDialog.getWindow()!=null&&generalConfirmationDialog.getWindow().getDecorView().hasWindowFocus();
        return controlUiCurrent()&&accessibilityUiStarted&&!isFinishing()&&!isDestroyed()&&(hasWindowFocus()||dialogFocused);
    }
    private void refreshGeneralConfirmation(){
        if(generalApp==null)return;GeneralAppConfirmation current=generalApp.confirmation();
        if(generalConfirmationDialog!=null&&(current!=shownGeneralConfirmation||current==null||current.state()!=GeneralAppConfirmation.State.PENDING)){
            generalConfirmationDialog.dismiss();generalConfirmationDialog=null;shownGeneralConfirmation=null;
        }
        if(current==null||current.state()!=GeneralAppConfirmation.State.PENDING||generalConfirmationDialog!=null
                ||!accessibilityUiStarted||!hasWindowFocus()||isFinishing()||isDestroyed()||!controlUiCurrent())return;
        shownGeneralConfirmation=current;
        AlertDialog.Builder builder=new AlertDialog.Builder(this).setTitle("确认本次具体操作");
        try{
            if(current.visualReview==null)builder.setMessage(current.description+"\n\n此确认只适用于当前页面中的这个动作；页面变化或停止后失效。");
            else builder.setView(current.visualReview.build(this));
        }catch(Exception changed){current.retire();shownGeneralConfirmation=null;generalFeedback=HeptaAccessibilityService.message(changed);return;}
        AlertDialog dialog=builder.setNegativeButton("拒绝并停止",(d,w)->humanGeneralDecision(current,false))
                .setPositiveButton("确认执行一次",(d,w)->humanGeneralDecision(current,true)).create();
        generalConfirmationDialog=dialog;dialog.setCanceledOnTouchOutside(false);
        dialog.setOnCancelListener(d->humanGeneralDecision(current,false));dialog.show();
    }
    private void humanGeneralDecision(GeneralAppConfirmation expected,boolean approved){
        try{if(shownGeneralConfirmation!=expected)throw new IllegalStateException("原确认页已变化");generalApp.humanDecision(this,expected,approved);}
        catch(Exception invalid){generalFeedback=HeptaAccessibilityService.message(invalid);}
        finally{generalConfirmationDialog=null;shownGeneralConfirmation=null;}
        refresh(false);
    }

    private void runPrefillDiagnostic(Button button,LocalModelEngine.PrefillCase selected){
        rejectRetiredModelEntry("旧模型预填充诊断");
    }
    // Presentation only: these values never grant Start, Stop, cleanup or numerical acceptance.
    static boolean prefillDiagnosticControlsEnabled(boolean busy,boolean blocked,boolean pending){
        return false; // Legacy model execution is retired, including diagnostics.
    }
    private void updatePrefillDiagnosticButtons(boolean busy,boolean blocked){
        boolean enabled=prefillDiagnosticControlsEnabled(busy,blocked,prefillDiagnosticPending);
        for(Button diagnostic:prefillDiagnosticButtons)diagnostic.setEnabled(enabled);
        if(prefillDiagnosticState!=null)prefillDiagnosticState.setText(prefillDiagnosticFeedback
                +(!prefillDiagnosticPending&&(busy||blocked)?"\n当前有任务、引擎占用或退出待确认；诊断按钮暂不可用。":""));
    }
    static LocalModelEngine.PrefillCase prefillDiagnosticCase(LocalModelEngine.Result result){
        if(result==null||!Boolean.TRUE.equals(result.receipt.opt("prefill_diagnostic_only")))return null;
        Object id=result.receipt.opt("prefill_case");
        Object control=result.receipt.opt("prefill_control_id");
        boolean explicit=result.receipt.has("prefill_control_id");
        if(!(id instanceof String)||(explicit&&!(control instanceof String)))return null;
        for(LocalModelEngine.PrefillCase selected:LocalModelEngine.PrefillCase.values()){
            if(!selected.id.equals(id))continue;
            if(explicit){if(!selected.controlId().equals(control))continue;}
            else if(selected.gdnSelect!=0)continue;
            if(selected.gdnSelect==0){
                if(result.receipt.has("prefill_gdn_select"))return null;
            }else if(!Integer.valueOf(selected.gdnSelect).equals(result.receipt.opt("prefill_gdn_select"))
                    ||!Boolean.TRUE.equals(result.receipt.opt("prefill_operator_binding_valid")))return null;
            return selected;
        }
        return null;
    }
    static String prefillDiagnosticSummary(LocalModelEngine.PrefillCase selected,LocalModelEngine.Result result){
        String label=selected==null?"预填充诊断":selected.label;
        String end="数值一致性尚未比较。";
        if(result==null)return label+"：尚未取得执行结果。"+end;
        if(!result.processExitObserved||result.exitCode==null)
            return label+"：进程退出尚未确认，请查看原始记录。"+end;
        if(!Integer.valueOf(0).equals(result.exitCode))
            return label+"：执行未成功（退出码 "+result.exitCode+"）。"+end;
        if(!"completed".equals(result.status)||!result.inferenceCompleted)
            return label+"：进程已退出，但推理未完整完成。"+end;
        if(selected==null||prefillDiagnosticCase(result)!=selected
                ||!Boolean.TRUE.equals(result.receipt.opt("prefill_evidence_binding_valid")))
            return label+"：进程已退出，但本次原始数据绑定未确认。"+end;
        return label+"：原始数据采集完成，进程已退出（0）。"+end;
    }
    private void showPrefillDiagnostic(String summary,boolean collapse){
        if(prefillDiagnosticState==null)return;
        prefillDiagnosticFeedback=summary;prefillDiagnosticState.setText(summary);
        prefillDiagnosticEvidence.setText(probeOutput.getText());
        prefillDiagnosticDetails.setEnabled(probeOutput.length()>0);
        if(collapse){prefillDiagnosticEvidence.setVisibility(View.GONE);prefillDiagnosticDetails.setText("展开诊断证据");}
    }

    private void runProbe(boolean image,int maxTokens){
        runProbe(image,maxTokens,false);
    }
    private void runProbe(boolean image,int maxTokens,boolean ordinaryText){
        rejectRetiredModelEntry("通用文本推理");
    }
    private boolean selectedIndependentProfileDisplay(){
        if(backgroundDisplayPreferenceError!=null)throw new IllegalStateException(backgroundDisplayPreferenceError);
        boolean selected=independentProfileDisplay!=null&&independentProfileDisplay.isChecked();
        if(selected!=BackgroundUiPreferences.independentProfileDisplay(this))
            throw new IllegalStateException("后台显示方式已变化，请重新选择后开始");
        if(selected&&selectedProfileTarget()==null)
            throw new IllegalStateException("请明确选择已核验的隔离资料应用；个人空间应用不会被自动迁移");
        return selected;
    }
    private void restoreIndependentProfileDisplay(){
        try{
            boolean profile=BackgroundUiPreferences.independentProfileDisplay(this),personal=BackgroundUiPreferences.independentPersonalDisplay(this);
            if(profile&&personal)throw new IllegalStateException("后台显示方式冲突");
            independentProfileDisplay.setChecked(profile);independentPersonalDisplay.setChecked(personal);backgroundDisplayPreferenceError=null;
        }catch(Exception error){independentProfileDisplay.setChecked(false);independentPersonalDisplay.setChecked(false);
            backgroundDisplayPreferenceError="无法读取后台显示方式，请重新选择。";}
    }
    private boolean personalIndependentTarget(){
        String selected=selectedBackgroundPackage();
        return selectedProfileTarget()==null&&("com.motorola.stylus".equals(selected)||"com.xiaomi.shop".equals(selected));
    }
    private boolean selectedIndependentPersonalDisplay(){
        if(backgroundDisplayPreferenceError!=null)throw new IllegalStateException(backgroundDisplayPreferenceError);
        boolean selected=independentPersonalDisplay!=null&&independentPersonalDisplay.isChecked();
        if(selected!=BackgroundUiPreferences.independentPersonalDisplay(this))throw new IllegalStateException("个人空间后台显示方式已变化，请重新选择");
        if(selected&&(independentProfileDisplay.isChecked()||!personalIndependentTarget()))
            throw new IllegalStateException("个人空间独立显示需要明确选择备忘录或小米商城；不会改变资料或迁移任务");
        return selected;
    }
    private org.trillionnium.hepta.background.ProfileTarget selectedProfileTarget(){
        return rememberedBackgroundSelection==null?null:rememberedBackgroundSelection.profileTarget;
    }
    private boolean explicitAgentUiIdle(boolean recovery,boolean focused){
        return controlUiCurrent()&&(!focused||hasWindowFocus())&&!profileCatalogueLoading&&!automaticStartPending()
                &&((LocalProbeApplication)getApplication()).canUseExplicitAgent(recovery);
    }
    @Override public void onExplicitAgentChanged(){if(controlUiCurrent())refresh(false);}
    private boolean contactsModelUiIdle(boolean recovery,boolean focused){
        return controlUiCurrent()&&!isFinishing()&&!isDestroyed()&&(!focused||hasWindowFocus())
                &&!profileCatalogueLoading&&!automaticStartPending()
                &&((LocalProbeApplication)getApplication()).canUseContactsModelRead(recovery);
    }
    @Override public void onContactsModelReadChanged(){
        if(accessibilityUiStarted&&!isFinishing()&&!isDestroyed()&&controlUiCurrent())refresh(false);
    }
    @Override public void onExplicitReadOnlyChanged(){
        if(accessibilityUiStarted&&!isFinishing()&&!isDestroyed()&&controlUiCurrent())refresh(false);
    }
    private boolean explicitUiIdle(boolean recovery,boolean focused){
        return controlUiCurrent()&&!isFinishing()&&!isDestroyed()&&(!focused||hasWindowFocus())
                &&!profileCatalogueLoading&&!automaticStartPending()
                &&((LocalProbeApplication)getApplication()).canUseExplicitReadOnly(recovery);
    }
    private void chooseExplicitInstalledApp(){
        if(!explicitUiIdle(false,true))return;
        final long epoch=++explicitChoiceEpoch;profileCatalogueLoading=true;explicitChoiceFeedback="正在读取工作资料应用目录……";refresh();
        new Thread(()->{
            java.util.List<org.trillionnium.hepta.background.ExplicitProfileChoice> choices=null;String failed=null;
            try{choices=ExplicitProfileCatalogueClient.load(getApplicationContext());}catch(Exception error){failed=HeptaAccessibilityService.message(error);}
            final java.util.List<org.trillionnium.hepta.background.ExplicitProfileChoice> found=choices;final String failure=failed;
            runOnUiThread(()->{
                if(epoch!=explicitChoiceEpoch)return;profileCatalogueLoading=false;
                if(!explicitUiIdle(false,true)){refresh();return;}
                if(failure!=null||found==null||found.isEmpty()){explicitChoiceFeedback=failure==null?"未找到可查看的其他工作资料应用。":"应用目录未完成："+failure;refresh();return;}
                String[] labels=new String[found.size()];for(int i=0;i<labels.length;i++){
                    org.trillionnium.hepta.background.ExplicitProfileChoice row=found.get(i);
                    labels[i]=row.label+" · 工作资料 "+row.profile.userId+"\n"+row.packageName;
                }
                new AlertDialog.Builder(this).setTitle("选择后台查看的应用").setItems(labels,(dialog,index)->{
                    if(epoch!=explicitChoiceEpoch||!explicitUiIdle(false,false)||index<0||index>=found.size())return;
                    resolveExplicitInstalledApp(found.get(index),epoch);
                }).setNegativeButton("取消",null).show();
                explicitChoiceFeedback=null;refresh();
            });
        },"hepta-explicit-app-choices").start();
    }
    private void resolveExplicitInstalledApp(org.trillionnium.hepta.background.ExplicitProfileChoice choice,long epoch){
        profileCatalogueLoading=true;explicitChoiceFeedback="正在核验所选应用的当前安装……";refresh();
        new Thread(()->{
            ExplicitProfilePreferences.Selection selected=null;String failed=null;
            try{selected=new ExplicitProfilePreferences.Selection(choice,ExplicitProfileCatalogueClient.resolve(getApplicationContext(),choice));}
            catch(Exception error){failed=HeptaAccessibilityService.message(error);}
            final ExplicitProfilePreferences.Selection result=selected;final String failure=failed;
            runOnUiThread(()->{
                if(epoch!=explicitChoiceEpoch)return;profileCatalogueLoading=false;
                if(!explicitUiIdle(false,true)){refresh();return;}
                try{
                    if(failure!=null||result==null)throw new IllegalStateException(failure==null?"安装核验没有结果":failure);
                    ExplicitProfilePreferences.save(this,result);explicitSelection=result;explicitChoiceFeedback="已保存所选工作资料应用。";
                }catch(Exception error){explicitChoiceFeedback="应用选择未保存："+HeptaAccessibilityService.message(error);}
                refresh();
            });
        },"hepta-explicit-app-identity").start();
    }

    private void beginXiaomiHomeReadOnly(){
        if(recoveryOnlyMode||!generalUiIdle(false,true)||viewXiaomiHome==null
                ||!viewXiaomiHome.isShown()||!viewXiaomiHome.isEnabled())return;
        final XiaomiHomeReadOnlyContract.Request request;
        try{request=XiaomiHomeReadOnlyContract.beginRequest(this);}
        catch(Exception error){taskState.setText("小米后台查看未开始："+HeptaAccessibilityService.message(error));return;}
        final long epoch=++xiaomiHomeRequestEpoch;
        profileCatalogueLoading=true;taskState.setText("正在核验小米商城的工作资料实例；不会启动模型或执行商品操作。");refresh(false);
        try{new Thread(()->{
            java.util.List<org.trillionnium.hepta.background.ProfileTarget> found=null;String failed=null;
            try{found=ProfileCatalogueClient.load(getApplicationContext());}catch(Exception error){failed=HeptaAccessibilityService.message(error);}
            final java.util.List<org.trillionnium.hepta.background.ProfileTarget> targets=found;final String failure=failed;
            runOnUiThread(()->{
                profileCatalogueLoading=false;
                if(epoch!=xiaomiHomeRequestEpoch||!generalUiIdle(false,true)||!viewXiaomiHome.isShown()){
                    try{request.notStarted(this,"原后台页面或空闲状态已改变",false);}catch(Exception error){taskState.setText("诊断准备结果未确认："+HeptaAccessibilityService.message(error));}
                    refresh(false);return;
                }
                try{
                    if(failure!=null)throw new IllegalStateException(failure);
                    org.trillionnium.hepta.background.ProfileTarget selected=null;
                    if(targets!=null)for(org.trillionnium.hepta.background.ProfileTarget target:targets){
                        if(!org.trillionnium.hepta.background.ProfileTarget.XIAOMI.equals(target.packageName))continue;
                        XiaomiHomeReadOnlyContract.requireProfile(target);
                        if(selected!=null)throw new IllegalStateException("小米商城工作资料实例不唯一");selected=target;
                    }
                    if(selected==null)throw new IllegalStateException("未找到已解锁工作资料中的小米商城");
                    final String owner=XiaomiHomeReadOnlyContract.OWNER;
                    QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(this);
                    if(scopeLaunchError!=null||scopeLaunch.claim(owner)!=null
                            ||MobiMindPrivateFiles.exists(new File(root.path,QualificationScope.FILE_NAME)))
                        throw new IllegalStateException("当前 qualification scope 尚未退出，只读诊断未开始");
                    BackgroundTaskTarget target=BackgroundTaskTarget.resolveExplicitSelection(owner,selected.packageName,
                            java.util.Collections.singleton(selected.packageName),selected);
                    BackgroundSession.Selection selection=new BackgroundSession.Selection(target,true,false,null);
                    TaskAuthorization authorization=TaskAuthorization.parse(owner).forExecutionSelection(selection);
                    selection.requireTaskTarget(owner,authorization);
                    request.submitting(this);
                    if(!tasks.schedule(owner,"user_button",request.nonceSha256,null,authorization,selection,500)){
                        request.notStarted(this,"只读诊断未能取得原唯一任务会话",true);
                        taskState.setText("小米后台查看未开始：原唯一任务会话未接纳。");refresh(false);return;
                    }
                    request.submitted(this);
                    scopeLaunch=scopeLaunch.accepted();
                    taskState.setText("正在只读采集小米商城后台初始画面；采集后将关闭本次后台空间。");
                }catch(Exception error){
                    try{request.failed(this,HeptaAccessibilityService.message(error));}catch(Exception journalFailure){error.addSuppressed(journalFailure);}
                    taskState.setText("小米后台查看准备失败；已提交的任务仍按原记录核对："+HeptaAccessibilityService.message(error));
                }
                refresh(false);
            });
        },"hepta-xiaomi-home-readonly").start();}catch(RuntimeException failed){
            profileCatalogueLoading=false;try{request.notStarted(this,HeptaAccessibilityService.message(failed),false);}catch(Exception journalFailure){failed.addSuppressed(journalFailure);}
            taskState.setText("小米后台查看未开始："+HeptaAccessibilityService.message(failed));refresh(false);
        }
    }

    private void chooseProfileTarget(){
        if(profileCatalogueLoading||!hasWindowFocus()||isFinishing()||isDestroyed()
                ||tasks.isRunning()||engine.isBusy()||tasks.isBlocked()||tasks.isRecovering()
                ||tasks.hasBackgroundLease()||backgroundPermission.blocksOtherWork())return;
        profileCatalogueLoading=true;taskState.setText("正在读取隔离资料中的携程和小米商城……");refresh();
        new Thread(() -> {
            java.util.List<org.trillionnium.hepta.background.ProfileTarget> found=null;String error=null;
            try{found=ProfileCatalogueClient.load(getApplicationContext());}catch(Exception failure){error=HeptaAccessibilityService.message(failure);}
            final java.util.List<org.trillionnium.hepta.background.ProfileTarget> targets=found;final String failure=error;
            runOnUiThread(() -> {
                profileCatalogueLoading=false;
                if(!controlUiCurrent()||isFinishing()||isDestroyed())return;
                refresh();
                if(failure!=null){taskState.setText("无法读取隔离资料："+failure);return;}
                if(targets==null||targets.isEmpty()){taskState.setText("未找到可用工作资料中的携程、小米商城或 Moto 笔记。请完成专属资料配置、解锁资料并在资料中安装目标应用，然后重新读取。");return;}
                if(!hasWindowFocus()||tasks.isRunning()||engine.isBusy()||tasks.isBlocked()||tasks.isRecovering()||tasks.hasBackgroundLease())return;
                String[] labels=new String[targets.size()];
                for(int i=0;i<labels.length;i++)labels[i]=targets.get(i).appLabel()+" · 工作资料 "+targets.get(i).profile.userId
                        +(org.trillionnium.hepta.background.ProfileTarget.NOTES.equals(targets.get(i).packageName)?"（独立数据副本）":"");
                new AlertDialog.Builder(this).setTitle("明确选择本次隔离实例").setItems(labels,(dialog,index) -> {
                    if(!controlUiCurrent())return;
                    if(tasks.isRunning()||engine.isBusy()||tasks.isBlocked()||tasks.isRecovering()||tasks.hasBackgroundLease())return;
                    try{
                        BackgroundUiPreferences.Selection choice=BackgroundUiPreferences.captureProfile(targets.get(index));
                        BackgroundUiPreferences.save(MainActivity.this,choice);BackgroundUiPreferences.saveMode(MainActivity.this,true);
                        rememberedBackgroundSelection=choice;backgroundPackages.clear();backgroundPackages.add(choice.initial);
                        restoreIndependentProfileDisplay();
                        backgroundMode.setChecked(true);backgroundModePreferenceError=null;backgroundSelectionPreferenceError=null;
                        reloadBackgroundApps();updateBackgroundSelection(choice.initial);refresh();
                    }catch(Exception invalid){taskState.setText("隔离实例未保存："+HeptaAccessibilityService.message(invalid));}
                }).setNegativeButton("取消",null).show();
            });
        },"hepta-profile-catalogue").start();
    }
    private void reloadBackgroundApps(){reloadBackgroundApps(true);}
    private void reloadBackgroundApps(boolean includeSelectedProfile){
        backgroundAppLabels.clear();
        String home=null;
        android.content.pm.ResolveInfo homeInfo=getPackageManager().resolveActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME),android.content.pm.PackageManager.MATCH_DEFAULT_ONLY);
        if(homeInfo!=null&&homeInfo.activityInfo!=null)home=homeInfo.activityInfo.packageName;
        for(android.content.pm.ResolveInfo info:getPackageManager().queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER),0)){
            if(info.activityInfo==null||!info.activityInfo.enabled||!info.activityInfo.exported)continue;
            String pkg=info.activityInfo.packageName;
            if(pkg.equals(getPackageName())||pkg.equals(home)||"android".equals(pkg)||"com.android.systemui".equals(pkg))continue;
            backgroundAppLabels.put(pkg,String.valueOf(info.loadLabel(getPackageManager())));
        }
        org.trillionnium.hepta.background.ProfileTarget profile=selectedProfileTarget();
        if(includeSelectedProfile&&profile!=null)backgroundAppLabels.put(profile.packageName,profile.appLabel()+" · 工作资料 "+profile.profile.userId
                +(org.trillionnium.hepta.background.ProfileTarget.NOTES.equals(profile.packageName)?"（独立数据副本）":""));
    }
    private void chooseBackgroundApps(){
        reloadBackgroundApps(false);final java.util.List<String> packages=new java.util.ArrayList<String>(backgroundAppLabels.keySet());
        final java.util.Set<String> chosen=new java.util.TreeSet<String>(backgroundPackages);chosen.retainAll(packages);
        String[] labels=new String[packages.size()];boolean[] checked=new boolean[packages.size()];
        for(int i=0;i<packages.size();i++){String pkg=packages.get(i);labels[i]=backgroundAppLabels.get(pkg)+" · "+pkg;checked[i]=chosen.contains(pkg);}
        final String initial=selectedBackgroundPackage();
        new AlertDialog.Builder(this).setTitle("个人空间后台应用（最多 6 个）")
                .setMultiChoiceItems(labels,checked,(dialog,which,enabled) -> {
                    if(!controlUiCurrent())return;if(enabled)chosen.add(packages.get(which));else chosen.remove(packages.get(which));})
                .setNegativeButton("取消",null).setPositiveButton("使用所选应用",(dialog,which) -> {
                    if(!controlUiCurrent())return;
                    if(chosen.isEmpty()||chosen.size()>6){taskState.setText("请选择 1 至 6 个后台应用");return;}
                    rememberedBackgroundSelection=null; backgroundPackages.clear();backgroundPackages.addAll(chosen);updateBackgroundSelection(initial);
                    rememberExplicitBackgroundChoice();refresh();
                }).show();
    }
    private String selectedBackgroundPackage(){int index=initialBackgroundApp==null?-1:initialBackgroundApp.getSelectedItemPosition();
        return index>=0&&index<backgroundInitialPackages.size()?backgroundInitialPackages.get(index):null;}
    private void updateBackgroundSelection(String initial){
        backgroundInitialChoicePending=false;
        backgroundInitialPackages.clear();backgroundInitialPackages.addAll(backgroundPackages);
        java.util.List<String> labels=new java.util.ArrayList<String>();
        for(String pkg:backgroundInitialPackages)labels.add(backgroundAppLabels.getOrDefault(pkg,pkg)+" · "+pkg);
        if(labels.isEmpty())labels.add("请先选择后台应用");
        ArrayAdapter<String> adapter=new ArrayAdapter<String>(this,android.R.layout.simple_spinner_item,labels);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);initialBackgroundApp.setAdapter(adapter);
        int selected=backgroundInitialPackages.indexOf(initial);if(selected>=0)initialBackgroundApp.setSelection(selected);
        pickBackgroundApps.setText(backgroundPackages.isEmpty()?"选择后台应用范围":"后台范围："+backgroundPackages.size()+" 个应用（更改）");
    }
    private void restoreBackgroundUi(Bundle state){
        backgroundMode.setChecked(state.getBoolean("background_mode",true));
        try{
            java.util.ArrayList<String> saved=state.getStringArrayList("background_packages");
            if(saved!=null&&saved.size()>6)throw new IllegalStateException("saved range too large");
            backgroundPackages.clear();
            if(saved!=null)for(String pkg:saved){
                if(pkg==null||!pkg.matches("[A-Za-z][A-Za-z0-9_]*(?:\\.[A-Za-z][A-Za-z0-9_]*)+")||!backgroundPackages.add(pkg))
                    throw new IllegalStateException("saved range malformed");
            }
            updateBackgroundSelection(state.getString("background_initial"));recheckBackgroundChoice();
        }catch(Exception error){backgroundSelectionPreferenceError="无法恢复当前应用范围，请重新选择。";}
    }
    /** Restore only owner UI choices. Nothing here creates or resumes a task. */
    private void restoreBackgroundPreferences(){
        restoreIndependentProfileDisplay();
        try{backgroundMode.setChecked(BackgroundUiPreferences.mode(this));backgroundModePreferenceError=null;}
        catch(Exception error){backgroundMode.setChecked(true);backgroundModePreferenceError="无法读取上次的后台模式，请重新选择。";}
        try{
            rememberedBackgroundSelection=BackgroundUiPreferences.load(this);
            backgroundPackages.clear();
            if(rememberedBackgroundSelection!=null)backgroundPackages.addAll(rememberedBackgroundSelection.packages.keySet());
            reloadBackgroundApps();
            updateBackgroundSelection(rememberedBackgroundSelection==null?null:rememberedBackgroundSelection.initial);
            recheckBackgroundChoice();
        }catch(Exception error){
            rememberedBackgroundSelection=null; backgroundSelectionPreferenceError="无法恢复上次的应用范围，请重新选择。";
        }
    }
    private void installBackgroundPreferenceListeners(){
        independentProfileDisplay.setOnClickListener(view -> {
            if(!hasWindowFocus()||!independentProfileDisplay.isShown()||isFinishing()||isDestroyed()
                    ||tasks.isRunning()||engine.isBusy()||tasks.isBlocked()||tasks.isRecovering()
                    ||tasks.hasBackgroundLease()||backgroundPermission.blocksOtherWork()){
                restoreIndependentProfileDisplay();refresh();return;
            }
            try{
                boolean selected=independentProfileDisplay.isChecked();
                if(selected&&selectedProfileTarget()==null)throw new IllegalStateException("请先选择隔离资料中的应用");
                BackgroundUiPreferences.saveIndependentProfileDisplay(this,selected);restoreIndependentProfileDisplay();
            }catch(Exception error){backgroundDisplayPreferenceError="后台显示方式未保存："+HeptaAccessibilityService.message(error);}
            refresh();
        });
        independentPersonalDisplay.setOnClickListener(view -> {
            if(!hasWindowFocus()||!independentPersonalDisplay.isShown()||isFinishing()||isDestroyed()
                    ||tasks.isRunning()||engine.isBusy()||tasks.isBlocked()||tasks.isRecovering()
                    ||tasks.hasBackgroundLease()||backgroundPermission.blocksOtherWork()){
                restoreIndependentProfileDisplay();refresh();return;
            }
            try{
                boolean selected=independentPersonalDisplay.isChecked();
                if(selected&&!personalIndependentTarget())throw new IllegalStateException("请明确选择个人空间的备忘录或小米商城");
                BackgroundUiPreferences.saveIndependentPersonalDisplay(this,selected);restoreIndependentProfileDisplay();
            }catch(Exception error){backgroundDisplayPreferenceError="个人空间后台显示方式未保存："+HeptaAccessibilityService.message(error);}
            refresh();
        });
        backgroundMode.setOnClickListener(view -> {
            automaticInputChanged();
            try{BackgroundUiPreferences.saveMode(this,backgroundMode.isChecked());backgroundModePreferenceError=null;}
            catch(Exception error){backgroundModePreferenceError="后台模式未能保存，请重新选择。";}
            recheckBackgroundChoice();refresh();
        });
        initialBackgroundApp.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> parent,View view,int position,long id){
                if(!controlUiCurrent()||!backgroundInitialChoicePending)return;
                backgroundInitialChoicePending=false;
                try{
                    if(rememberedBackgroundSelection==null)throw new IllegalStateException("range not confirmed");
                    BackgroundUiPreferences.Selection next=rememberedBackgroundSelection.withInitial(selectedBackgroundPackage());
                    reloadBackgroundApps();
                    BackgroundUiPreferences.requireCurrent(MainActivity.this,next,backgroundPackages,selectedBackgroundPackage(),backgroundAppLabels.keySet());
                    BackgroundUiPreferences.save(MainActivity.this,next);rememberedBackgroundSelection=next;backgroundSelectionPreferenceError=null;
                    restoreIndependentProfileDisplay();
                }catch(Exception error){backgroundSelectionPreferenceError="应用范围需要重新确认，请重新选择。";}
                refresh();
            }
            public void onNothingSelected(AdapterView<?> parent){backgroundInitialChoicePending=false;}
        });
    }
    private void rememberExplicitBackgroundChoice(){
        try{
            reloadBackgroundApps();
            BackgroundUiPreferences.Selection next=BackgroundUiPreferences.capture(this,backgroundPackages,selectedBackgroundPackage(),backgroundAppLabels.keySet());
            BackgroundUiPreferences.save(this,next);rememberedBackgroundSelection=next;backgroundSelectionPreferenceError=null;
            restoreIndependentProfileDisplay();
        }catch(Exception error){backgroundSelectionPreferenceError="应用范围未能保存或安装信息已变，请重新选择。";}
    }
    private void requireCurrentBackgroundChoice()throws Exception{
        reloadBackgroundApps();
        if(backgroundModePreferenceError!=null)throw new IllegalStateException(backgroundModePreferenceError);
        BackgroundUiPreferences.requireCurrent(this,rememberedBackgroundSelection,backgroundPackages,selectedBackgroundPackage(),backgroundAppLabels.keySet());
        backgroundSelectionPreferenceError=null;
    }
    private void recheckBackgroundChoice(){
        if(backgroundPackages.isEmpty()){
            backgroundSelectionPreferenceError=backgroundMode.isChecked()?"请先选择后台应用与模型：选择后台应用范围，并确认本地模型。":null;return;
        }
        try{
            reloadBackgroundApps();
            BackgroundUiPreferences.requireCurrent(this,rememberedBackgroundSelection,backgroundPackages,selectedBackgroundPackage(),backgroundAppLabels.keySet());
            backgroundSelectionPreferenceError=null;
        }catch(Exception error){backgroundSelectionPreferenceError="已选应用的安装信息发生变化或不可用，请重新选择范围。";}
    }
    private String backgroundChoiceError(){
        if(automaticMode())return automaticChoiceError();
        if(backgroundModePreferenceError!=null)return backgroundModePreferenceError;
        if(backgroundSelectionPreferenceError!=null)return backgroundSelectionPreferenceError;
        if(backgroundDisplayPreferenceError!=null)return backgroundDisplayPreferenceError;
        if(backgroundMode.isChecked()&&independentProfileDisplay.isChecked()&&selectedProfileTarget()==null)
            return "独立后台显示需要明确选择隔离资料中的应用；个人空间选择保持不变。";
        if(backgroundMode.isChecked()&&independentPersonalDisplay.isChecked()
                &&(independentProfileDisplay.isChecked()||!personalIndependentTarget()))
            return "个人空间独立显示需要选择备忘录或小米商城，不能同时选择隔离资料模式。";
        return null;
    }
    private void refreshBackgroundTaskTarget(){
        if(backgroundChoiceState==null||initialBackgroundApp==null||backgroundInitialLabel==null||backgroundMode==null)return;
        if(automaticMode()){refreshAutomaticTargetPreview();return;}
        String error=backgroundChoiceError();String summary="";
        if(backgroundMode.isChecked()){
            try{
                BackgroundTaskTarget target=BackgroundTaskTarget.resolveExplicitSelection(taskInput.getText().toString(),selectedBackgroundPackage(),backgroundPackages,selectedProfileTarget(),NativeOwnerDateClock.forOwner(taskInput.getText().toString()));
                summary="本次使用："+backgroundAppLabels.getOrDefault(target.packageName,target.packageName)
                        +(target.webHelper()?"（官网查询工具）":"（所选应用）")+"。已保存的应用范围保持不变。";
                if(target.nativeGoal!=null&&!target.nativeGoal.normalizedQuerySummary().isEmpty())summary+="\n"+target.nativeGoal.normalizedQuerySummary();
            }catch(Exception unavailable){summary=HeptaAccessibilityService.message(unavailable);}
        }
        backgroundChoiceState.setText(error==null?summary:error);
        backgroundInitialLabel.setVisibility(backgroundMode.isChecked()?View.VISIBLE:View.GONE);
        initialBackgroundApp.setVisibility(backgroundMode.isChecked()?View.VISIBLE:View.GONE);
    }

    /** One visible Start, never restored across process death. Model
     * settings use their original owner/slot/transaction; no task exists yet. */
    private boolean automaticStartPending(){return automaticStarts!=null&&automaticStarts.pending();}
    private boolean automaticMode(){
        return !generalMode()&&automaticTargetMode!=null&&automaticTargetMode.isChecked();
    }
    private void invalidateAutomaticStart(){
        if(automaticStarts!=null)automaticStarts.cancel("已取消任务开始：任务内容、目标或设置发生变化。");
        automaticUiEpoch++;
    }
    private void clearAutomaticPreview(){
        automaticResolution=null;automaticInstanceChoice=null;automaticStartFeedback=null;automaticStartDiagnostics=null;
    }
    private void automaticInputChanged(){invalidateAutomaticStart();clearAutomaticPreview();}
    /** Detaching a presentation never cancels its already captured owner Start. */
    private void automaticUiDetached(){automaticUiEpoch++;clearAutomaticPreview();}
    private boolean automaticWorkIdle(){
        return controlUiCurrent()&&!isFinishing()&&!isDestroyed()&&!profileCatalogueLoading&&!automaticStartPending()
                &&!tasks.isRunning()&&!tasks.isBlocked()&&!tasks.isRecovering()&&!tasks.hasBackgroundLease()
                &&!engine.isBusy()&&!modelSettings.isBusy()&&!modelImport.isBusy()&&!backgroundPermission.blocksOtherWork();
    }
    private boolean automaticUiIdle(){return hasWindowFocus()&&automaticWorkIdle();}
    private void restoreAutomaticTargets(){
        try{automaticTargets=BackgroundAutoTargetPreferences.load(this);automaticTargetsError=null;automaticTargetMode.setChecked(automaticTargets.automatic);}
        catch(Exception error){automaticTargets=null;automaticTargetsError="自动目标偏好无法读取，请重新明确选择。";automaticTargetMode.setChecked(true);}
        automaticUiDetached();
    }
    private void installAutomaticTargetListeners(){
        automaticTargetMode.setOnClickListener(view->{
            if(!automaticUiIdle()||!automaticTargetMode.isShown()){
                automaticTargetMode.setChecked(automaticTargets==null||automaticTargets.automatic);refresh();return;
            }
            try{
                BackgroundAutoTargetPreferences.Snapshot base=automaticTargets==null?BackgroundAutoTargetPreferences.empty():automaticTargets;
                BackgroundAutoTargetPreferences.requireSame(this,base);
                BackgroundAutoTargetPreferences.Snapshot next=base.withAutomatic(automaticTargetMode.isChecked());
                BackgroundAutoTargetPreferences.save(this,next);automaticTargets=next;automaticTargetsError=null;automaticInputChanged();
            }catch(Exception error){restoreAutomaticTargets();automaticStartFeedback="自动选择未保存："+HeptaAccessibilityService.message(error);taskState.setText(automaticStartFeedback);}
            refresh();
        });
        pickAutomaticTargets.setOnClickListener(view->chooseAutomaticTargets());
        pickAutomaticInstance.setOnClickListener(view->chooseAutomaticInstance());
    }
    private void chooseAutomaticTargets(){
        if(!automaticUiIdle())return;
        automaticInputChanged();final long epoch=automaticUiEpoch;
        profileCatalogueLoading=true;taskState.setText("正在读取可明确保存的应用实例和首选模型……");refresh();
        final android.content.Context context=getApplicationContext();
        new Thread(()->{
            final java.util.List<BackgroundAutoTargetPreferences.Entry> candidates=new java.util.ArrayList<BackgroundAutoTargetPreferences.Entry>();
            String error=null;
            try{
                if(context.getPackageManager().getLaunchIntentForPackage(BackgroundAutoTargetPreferences.NOTES)!=null){
                    BackgroundAutoTargetPreferences.Entry item=BackgroundAutoTargetPreferences.captureNotes(context);
                    candidates.add(item);candidates.add(item.withModel(ModelProfile.MOBI047_35B));candidates.add(item.withModel(ModelProfile.QWEN35_4B));
                    candidates.add(item.withModel(ModelProfile.QWEN35_4B_FRAQTL_V2));
                    candidates.add(item.withModel(ModelProfile.LFM25_8B_A1B));
                }
                for(org.trillionnium.hepta.background.ProfileTarget target:ProfileCatalogueClient.load(context)){
                    BackgroundAutoTargetPreferences.Entry item=BackgroundAutoTargetPreferences.captureProfile(target);
                    candidates.add(item);
                    if(org.trillionnium.hepta.background.ProfileTarget.NOTES.equals(target.packageName))candidates.add(item.withCompute("gpu"));
                    else candidates.add(item.withModel(ModelProfile.MOBI047_35B));
                    if(org.trillionnium.hepta.background.ProfileTarget.CTRIP.equals(target.packageName)){
                        candidates.add(item.withModel(ModelProfile.LFM3));
                        candidates.add(item.withModel(ModelProfile.LFM3).withCompute("gpu"));
                        candidates.add(item.withModel(ModelProfile.QWEN35_4B));
                        candidates.add(item.withModel(ModelProfile.LFM3_VL_2B));
                        candidates.add(item.withModel(ModelProfile.GEMMA4_E2B_VL));
                        candidates.add(item.withModel(ModelProfile.SICO_GUI_4B));
                    }
                    else if(org.trillionnium.hepta.background.ProfileTarget.XIAOMI.equals(target.packageName)){
                        candidates.add(item.withCompute("gpu"));
                        candidates.add(item.withModel(ModelProfile.QWEN35_4B));
                        candidates.add(item.withModel(ModelProfile.QWEN35_4B_FRAQTL_V2));
                        candidates.add(item.withModel(ModelProfile.LFM25_8B_A1B));
                        if(BackgroundAutoTargetPreferences.xiaomiVisualToolsPreference(target)){
                            candidates.add(item.withModel(ModelProfile.LFM3_VL_2B));
                            candidates.add(item.withModel(ModelProfile.SICO_GUI_4B));
                        }
                    }
                }
            }catch(Exception failure){error=HeptaAccessibilityService.message(failure);}
            final String failure=error;
            runOnUiThread(()->{
                profileCatalogueLoading=false;
                if(epoch!=automaticUiEpoch||!automaticUiIdle()){refresh();return;}
                if(failure!=null){taskState.setText("无法读取自动目标："+failure);refresh();return;}
                if(candidates.isEmpty()){taskState.setText("未找到可用的个人备忘录或工作资料携程、小米商城、Moto笔记。");refresh();return;}
                final BackgroundAutoTargetPreferences.Snapshot previous=automaticTargets==null?BackgroundAutoTargetPreferences.empty():automaticTargets;
                final java.util.Set<String> chosen=new java.util.HashSet<String>();
                String[] labels=new String[candidates.size()];boolean[] checked=new boolean[candidates.size()];
                for(int i=0;i<candidates.size();i++){
                    BackgroundAutoTargetPreferences.Entry item=candidates.get(i),saved=previous.entry(item.instanceKey);
                    checked[i]=saved!=null&&saved.identitySha256.equals(item.identitySha256);if(checked[i])chosen.add(item.identitySha256);
                    labels[i]=item.label()+"\n"+item.modelLabel()+" · "+(item.independentProfile()?"工作资料独立后台显示":"个人空间独立后台显示")
                            +"\n"+LocalModelMenuAvailability.inspect(getFilesDir(),ModelProfile.named(item.modelProfile)).label();
                }
                new AlertDialog.Builder(this).setTitle("自动目标与模型（最多 6 个应用实例，每个选一项）")
                        .setMultiChoiceItems(labels,checked,(dialog,index,enabled)->{
                    if(!controlUiCurrent())return;
                            BackgroundAutoTargetPreferences.Entry item=candidates.get(index);
                            if(enabled){
                                try{requireLocalModelFilesPresent(ModelProfile.named(item.modelProfile));}
                                catch(Exception unavailable){
                                    // The dialog may have updated its boolean array before this callback.
                                    checked[index]=chosen.contains(item.identitySha256);
                                    ((AlertDialog)dialog).getListView().setItemChecked(index,checked[index]);
                                    taskState.setText("未更改选择："+HeptaAccessibilityService.message(unavailable));return;
                                }
                            }
                            checked[index]=enabled;
                            if(!enabled){chosen.remove(item.identitySha256);return;}
                            chosen.add(item.identitySha256);
                            // Model alternatives share one installed instance and one scheduling slot.
                            for(int other=0;other<candidates.size();other++){
                                BackgroundAutoTargetPreferences.Entry sibling=candidates.get(other);
                                if(other!=index&&sibling.instanceKey.equals(item.instanceKey)&&chosen.remove(sibling.identitySha256)){
                                    // The dialog adapter consults its initial array again when binding a row.
                                    checked[other]=false;
                                    ((AlertDialog)dialog).getListView().setItemChecked(other,false);
                                }
                            }
                        }).setNegativeButton("取消",null).setPositiveButton("保存所选目标与模型",(dialog,which)->{
                    if(!controlUiCurrent())return;
                            try{
                                if(epoch!=automaticUiEpoch||!automaticWorkIdle())throw new IllegalStateException("界面或空闲状态已变化");
                                if(automaticTargets!=null)BackgroundAutoTargetPreferences.requireSame(this,previous);
                                java.util.List<BackgroundAutoTargetPreferences.Entry> selected=new java.util.ArrayList<BackgroundAutoTargetPreferences.Entry>();
                                for(BackgroundAutoTargetPreferences.Entry item:candidates)if(chosen.contains(item.identitySha256)){
                                    requireLocalModelFilesPresent(ModelProfile.named(item.modelProfile));selected.add(item);
                                }
                                BackgroundAutoTargetPreferences.Snapshot next=new BackgroundAutoTargetPreferences.Snapshot(previous.automatic,selected);
                                BackgroundAutoTargetPreferences.save(this,next);automaticTargets=next;automaticTargetsError=null;
                                automaticTargetMode.setChecked(next.automatic);automaticInputChanged();
                            }catch(Exception invalid){taskState.setText("自动目标未保存："+HeptaAccessibilityService.message(invalid));}
                            refresh();
                        }).show();refresh();
            });
        },"hepta-auto-target-catalogue").start();
    }
    private BackgroundAutoTargetResolver.Resolution currentAutomaticResolution(){
        if(automaticTargetsError!=null)throw new IllegalStateException(automaticTargetsError);
        if(!automaticMode()||automaticTargets==null||!automaticTargets.automatic)throw new IllegalStateException("请明确启用自动目标模式");
        if(automaticTargets.targets.isEmpty())throw new IllegalStateException(TaskStartReadiness.EMPTY_AUTOMATIC_TARGETS);
        String owner=taskInput.getText().toString();
        NativeAppGoal.DeviceDateBasis dateBasis=NativeOwnerDateClock.forOwner(owner);
        if(automaticResolution==null||!automaticResolution.same(owner,automaticTargets)||!automaticResolution.deviceDateCurrent(dateBasis)){
            automaticResolution=BackgroundAutoTargetResolver.resolve(owner,automaticTargets,TaskAuthorization.parse(owner),dateBasis);automaticInstanceChoice=null;
        }
        return automaticResolution;
    }
    private void chooseAutomaticInstance(){
        if(!automaticUiIdle())return;
        try{
            final BackgroundAutoTargetResolver.Resolution resolution=currentAutomaticResolution();
            if(resolution.matches.size()<2)return;
            String[] labels=new String[resolution.matches.size()];
            for(int i=0;i<labels.length;i++){BackgroundAutoTargetPreferences.Entry item=resolution.matches.get(i);labels[i]=item.label()+"\n"+item.modelLabel();}
            new AlertDialog.Builder(this).setTitle("明确选择本次任务的应用实例").setItems(labels,(dialog,index)->{
                    if(!controlUiCurrent())return;
                if(!automaticWorkIdle()||automaticResolution!=resolution||!resolution.same(taskInput.getText().toString(),automaticTargets))return;
                invalidateAutomaticStart();automaticInstanceChoice=resolution.matches.get(index).instanceKey;refresh();
            }).setNegativeButton("取消",null).show();
        }catch(Exception error){taskState.setText(HeptaAccessibilityService.message(error));}
    }
    private String automaticChoiceError(){
        if(automaticTargetsError!=null)return automaticTargetsError;
        if(!automaticMode())return null;
        if(backgroundModePreferenceError!=null)return backgroundModePreferenceError;
        if(!backgroundMode.isChecked())return "自动目标需要启用后台空间操作。";
        try{
            BackgroundAutoTargetPreferences.Entry entry=currentAutomaticResolution().choose(automaticInstanceChoice);
            requireLocalModelFilesPresent(ModelProfile.named(entry.modelProfile));return null;
        }
        catch(Exception error){return HeptaAccessibilityService.message(error);}
    }
    private void refreshAutomaticTargetPreview(){
        String message,preferredModel=null;int matches=0;
        try{
            BackgroundAutoTargetResolver.Resolution resolution=currentAutomaticResolution();matches=resolution.matches.size();
            BackgroundAutoTargetPreferences.Entry item=resolution.choose(automaticInstanceChoice);
            requireLocalModelFilesPresent(ModelProfile.named(item.modelProfile));
            preferredModel=item.modelLabel();
            message="本次使用："+item.label()+"；首选 "+preferredModel+"。手动起始应用保持不变。";
            String normalized=resolution.normalizedGoalPreview(item);if(!normalized.isEmpty())message+="\n"+normalized;
        }catch(Exception error){preferredModel=null;message=HeptaAccessibilityService.message(error);}
        if(modelIdentity!=null&&backgroundMode.isChecked()&&!tasks.isRunning()&&!automaticStartPending())
            modelIdentity.setText(preferredModel==null?"本次自动任务模型：待确认"
                    :"本次自动任务待使用："+preferredModel+"\n开始时核验并应用该配置。");
        if(pickAutomaticInstance!=null)pickAutomaticInstance.setVisibility(matches>1?View.VISIBLE:View.GONE);
        backgroundChoiceState.setText(message+(automaticStartFeedback==null?"":"\n"+automaticStartFeedback));backgroundInitialLabel.setVisibility(View.GONE);initialBackgroundApp.setVisibility(View.GONE);
    }
    private boolean prepareAutomaticStart(String owner,String source,String nonceSha)throws Exception{
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()||!"user_button".equals(source)
                ||!automaticUiIdle()||!accessibilityUiStarted||!startTask.isShown()||!startTask.isEnabled()
                ||!owner.equals(taskInput.getText().toString())||automaticStartPending())
            throw new IllegalStateException("自动目标只能由当前可见且空闲的开始按钮确认");
        if(scopeLaunchError!=null)throw new IllegalStateException(scopeLaunchError);
        QualificationScopeConfig.FilesRoot root=new QualificationScopeConfig.FilesRoot(this);
        if(scopeLaunch.claim(owner)!=null||MobiMindPrivateFiles.exists(new File(root.path,QualificationScope.FILE_NAME)))
            throw new IllegalStateException("当前 qualification scope 已启用，自动目标不可开始");
        BackgroundAutoTargetResolver.Resolution resolution=currentAutomaticResolution();
        BackgroundAutoTargetPreferences.Entry entry=resolution.choose(automaticInstanceChoice);
        BackgroundAutoTargetPreferences.requireSame(this,resolution.snapshot);entry.requireCurrent(this);
        requireLocalModelFilesPresent(ModelProfile.named(entry.modelProfile));
        resolution.requireDeviceDateCurrent(NativeOwnerDateClock.forOwner(owner));
        if(backgroundModePreferenceError!=null||!BackgroundUiPreferences.mode(this))
            throw new IllegalStateException("后台操作模式未保存或已变化");
        LocalModelEngine.RuntimeGeneration previous=engine.runtimeGeneration();
        if(previous==null||previous!=engine.runtimeGeneration()||previous.configuration()!=engine.configuration())
            throw new IllegalStateException("实际模型代已变化");
        AutomaticStartSession.Capture capture=new AutomaticStartSession.Capture(resolution,entry,source,nonceSha,
                previous,HeptaAccessibilityService.connected());
        automaticStartDiagnostics=null;automaticStartFeedback=null;
        automaticStarts.begin(capture);scopeLaunch=scopeLaunch.accepted();
        InputMethodManager input=(InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);
        if(input!=null)input.hideSoftInputFromWindow(taskInput.getWindowToken(),0);
        refresh();return true;
    }
    private boolean cancelAutomaticStart(){
        if(automaticStarts==null||!automaticStarts.cancel(null))return false;
        refresh();return true;
    }


    private void confirmMobi048Recovery(){
        if(!controlUiCurrent()||!hasWindowFocus()||isFinishing()||isDestroyed()
                ||profileCatalogueLoading||automaticStartPending()||mobi048RecoveryDialog!=null
                ||!mobi048Diagnostic.canAcknowledgeInterruption())return;
        android.app.AlertDialog dialog=new android.app.AlertDialog.Builder(this)
            .setTitle("保留048记录并核验空闲")
            .setMessage("旧推理仍记为中断，原退出与清理状态仍未知，不会重放。应用会保存原记录，核验已记录的进程身份，并多次检查当前可见的本应用进程。核验通过后只建立新的空闲状态；已有业务中断仍需另行确认。")
            .setNegativeButton("暂不确认",null)
            .setPositiveButton("确认并核验048",(which,button)->{
                if(which!=mobi048RecoveryDialog||!controlUiCurrent()||isFinishing()||isDestroyed()
                    ||profileCatalogueLoading||automaticStartPending())return;
                try{
                    mobi048Diagnostic.acknowledgeInterruptionFromOwnerButton((message,blocked)->{
                        if(controlUiCurrent()){mobi048RecoveryState.setText(message);refresh();}
                    });
                }catch(Exception error){mobi048RecoveryState.setText("无法确认048中断："+HeptaAccessibilityService.message(error));}
                refresh();
            }).create();
        mobi048RecoveryDialog=dialog;
        dialog.setOnDismissListener(which->{if(which==mobi048RecoveryDialog)mobi048RecoveryDialog=null;});
        dialog.show();
    }

    private void runMobi048Probe(){
        rejectRetiredModelEntry("Mobi048 Qwen");
    }
    private void renderMobi048Probe(Mobi048AppModelEngine.Result result){
        lastShownMobi048ProbeId=result.runId;
        String raw=result.rawText.length()>4000?result.rawText.substring(0,4000)+"\n（完整输出保存在诊断记录）":result.rawText;
        mobi048ProbeOutput.setText("048 诊断："+result.status+"\n直接子进程退出已确认："+result.cleanupKnown+" / "+result.exitCode
                +"\n运行库调用已返回："+result.bridgeLifecycleCompleted+"\n此诊断只输出文字；NPU执行以原生日志核验为准。\n"+raw+"\n记录："+result.runDirectory);
    }

    private void confirmQwen4Recovery(){
        if(!controlUiCurrent()||!hasWindowFocus()||isFinishing()||isDestroyed()
                ||profileCatalogueLoading||automaticStartPending()||qwen4RecoveryDialog!=null
                ||!qwen4Diagnostic.canAcknowledgeInterruption())return;
        android.app.AlertDialog dialog=new android.app.AlertDialog.Builder(this)
            .setTitle("保留 Qwen4 记录并核验空闲")
            .setMessage("旧推理仍记为中断，不会重放。应用会保留原记录与运行文件，核验已记录的进程和当前本应用进程；通过后只建立新的空闲状态。模型权重和其它诊断记录不变，已有业务中断仍需另行确认。")
            .setNegativeButton("暂不确认",null)
            .setPositiveButton("确认并核验 Qwen4",(which,button)->{
                if(which!=qwen4RecoveryDialog||!controlUiCurrent()||isFinishing()||isDestroyed()
                    ||profileCatalogueLoading||automaticStartPending())return;
                try{
                    qwen4Diagnostic.acknowledgeInterruptionFromOwnerButton((message,blocked)->{
                        if(controlUiCurrent()){qwen4RecoveryState.setText(message);refresh();}
                    });
                }catch(Exception error){qwen4RecoveryState.setText("无法确认Qwen4中断："+HeptaAccessibilityService.message(error));}
                refresh();
            }).create();
        qwen4RecoveryDialog=dialog;
        dialog.setOnDismissListener(which->{if(which==qwen4RecoveryDialog)qwen4RecoveryDialog=null;});
        dialog.show();
    }

    private void runQwen4Probe(){
        rejectRetiredModelEntry("Qwen4");
    }
    private void renderQwen4Probe(Qwen4AppModelEngine.Result result){
        lastShownQwen4ProbeId=result.runId;
        String raw=result.rawText.length()>4000?result.rawText.substring(0,4000)+"\n（完整输出保存在诊断记录）":result.rawText;
        qwen4ProbeOutput.setText("Qwen4 诊断："+result.status+"\n直接子进程退出已确认："+result.cleanupKnown+" / "+result.exitCode
                +"\n运行库调用已返回："+result.bridgeLifecycleCompleted+"\n此实验只输出文字；NPU与投机算法以对应原生日志核验为准。\n"+raw+"\n记录："+result.runDirectory);
    }

    private void renderProbe(LocalModelEngine.Result result){
        lastShownProbeId=result.runId;String receipt;
        try{receipt=result.receipt.toString(2);}catch(Exception error){receipt=result.receipt.toString();}
        String raw=result.rawText.length()>16000?result.rawText.substring(0,16000)+"\n（此处显示前 16000 字符，完整输出保存在凭据目录）":result.rawText;
        probeOutput.setText("状态："+result.status+"\n真实进程退出："+result.processExitObserved+" / "+result.exitCode
            +"\n推理完整完成："+result.inferenceCompleted+"\n\n"+raw+"\n\n凭据："+result.runDirectory+"\n"+receipt);
        LocalModelEngine.PrefillCase selected=prefillDiagnosticCase(result);
        if(selected!=null&&!prefillDiagnosticPending)showPrefillDiagnostic(prefillDiagnosticSummary(selected,result),false);
    }
    private void runVisualProbe(String nonce,boolean conflict){
        rejectRetiredModelEntry("MobiMind 视觉诊断");
    }
    private void renderVisualProbe(MobiMindModelEngine.Result result){
        lastShownVisualProbeId=result.runId;String receipt;
        try{receipt=result.receipt.toString(2);}catch(Exception error){receipt=result.receipt.toString();}
        String raw=result.rawText.length()>16000?result.rawText.substring(0,16000)+"\n（完整原始输出保存在凭据目录）":result.rawText;
        visualProbeOutput.setText("仅模型推理，未执行手机操作\n状态："+result.status
            +"\n真实进程退出："+result.processExitObserved+" / "+result.exitCode
            +"\n推理完整完成："+result.inferenceCompleted+"\n退出与回执已确认："+result.cleanupKnown
            +"\n\n"+raw+"\n\n凭据："+result.runDirectory+"\n"+receipt);
    }
    private void runUiVenusProbe(String nonce,boolean conflict){
        rejectRetiredModelEntry("UI-Venus 视觉诊断");
    }
    private void renderUiVenusProbe(UiVenusModelEngine.Result result){
        lastShownUiVenusProbeId=result.runId;String receipt;
        try{receipt=result.receipt.toString(2);}catch(Exception error){receipt=result.receipt.toString();}
        String raw=result.rawText.length()>16000?result.rawText.substring(0,16000)+"\n（完整原始输出保存在凭据目录）":result.rawText;
        uiVenusProbeOutput.setText("仅模型推理，未执行手机操作\n状态："+result.status
            +"\n真实进程退出："+result.processExitObserved+" / "+result.exitCode
            +"\n推理完整完成："+result.inferenceCompleted+"\n退出与回执已确认："+result.cleanupKnown
            +"\n\n"+raw+"\n\n凭据："+result.runDirectory+"\n"+receipt);
    }
    @Override public void onSessionChanged(){
        if(!controlUiCurrent())return;
        // Session publications also arrive after an unsuccessful cleanup. Keep
        // this owner's feedback until another explicit attempt or a real idle state.
        if(!tasks.isRecovering()&&!tasks.hasBackgroundLease()&&!tasks.isBlocked())recoveryUiFeedback=null;
        refresh(false);
        if(ownerCleanupFeedbackPending&&!tasks.isRecovering()){
            ownerCleanupFeedbackPending=false;revealTaskState();
        }
    }
    /** Reveal this Activity's next recovery action, without changing any task or display. */
    private void revealTaskState(){
        final View target=recoveryCard!=null&&recoveryCard.getVisibility()==View.VISIBLE?recoveryCard:taskState;
        target.post(() -> {
            if(accessibilityUiStarted&&hasWindowFocus()&&!isFinishing()&&!isDestroyed())
                target.requestRectangleOnScreen(new android.graphics.Rect(0,0,target.getWidth(),
                        Math.max(1,Math.min(target.getHeight(),dp(300)))),false);
        });
    }
    @Override public void onPermissionPreparationChanged(){refresh();}
    private void refresh(){refresh(true);}
    /** Display-only reattachment; never launches an Activity, grants a permission,
     * restores an old input attempt or broadens the selected business App range. */
    private boolean permissionUiTaskCurrent(ProfilePermissionUiSession.Presentation value){
        return value!=null&&((tasks.isRunning()&&value.taskId.equals(tasks.taskId()))
                ||generalApp!=null&&generalApp.permissionUiCurrent(value));
    }
    private void refreshProfilePermission(){
        if(!controlUiCurrent()||profilePermissionCard==null)return;
        HeptaAccessibilityService connected=HeptaAccessibilityService.connected();
        if(profilePermissionService!=connected){
            if(profilePermissionService!=null){
                profilePermissionService.permissionUi().ownerVisibility(this,null,false);
                profilePermissionService.permissionUi().unbind(profilePermissionChanged);
            }
            profilePermissionService=connected;
            if(profilePermissionService!=null&&accessibilityUiStarted)profilePermissionService.permissionUi().bind(profilePermissionChanged);
        }
        ProfilePermissionUiSession.Presentation value=profilePermissionService==null?null:profilePermissionService.permissionUi().current();
        shownProfilePermission=value;
        if(value==null){
            profilePermissionCard.setVisibility(View.GONE);denyProfilePermission.setEnabled(false);
            if(profilePermissionService!=null)profilePermissionService.permissionUi().ownerVisibility(this,null,false);
            return;
        }
        StringBuilder text=new StringBuilder(value.state);
        if(!value.message.isEmpty())text.append("\n\n系统请求原文：\n").append(value.message);
        if(!value.visibleOptions.isEmpty()){
            text.append("\n\n系统当前显示的选项：");
            for(String label:value.visibleOptions)text.append("\n• ").append(label);
            text.append("\n此处仅可选择拒绝；允许类选项仅作展示。");
        }
        profilePermissionMessage.setText(text.toString());profilePermissionCard.setVisibility(View.VISIBLE);
        denyProfilePermission.setEnabled(value.denyAvailable&&permissionUiTaskCurrent(value));
        profilePermissionService.permissionUi().ownerVisibility(this,value,accessibilityUiStarted&&hasWindowFocus()
                &&!isFinishing()&&!isDestroyed()&&profilePermissionCard.isShown()&&profilePermissionMessage.isShown()
                &&permissionUiTaskCurrent(value));
    }
    static boolean completeMobiModelFiles(File directory){
        try{Mobi047Assets.requireBundleLayout(directory);return true;}
        catch(Exception incomplete){return false;}
    }
    private void refresh(boolean inspectModelFile){
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.refresh();return;}
        if(runLocalToolBenchmark!=null&&localToolBenchmark!=null){
            boolean diagnosticIdle=((LocalProbeApplication)getApplication()).canStartLocalToolBenchmark();
            runLocalToolBenchmark.setEnabled(false);runLocalToolBenchmarkReverse.setEnabled(false);
            stopLocalToolBenchmark.setEnabled(localToolBenchmark.coordinatorBusy());
            recoverLocalToolBenchmark.setEnabled(((LocalProbeApplication)getApplication()).canRecoverLocalToolBenchmark());
            localToolBenchmarkState.setText(localToolBenchmarkFeedback==null?localToolBenchmark.presentation():localToolBenchmarkFeedback);
        }
        if(runGuiOwlModelOnly!=null&&guiOwlModelOnly!=null){
            runGuiOwlModelOnly.setEnabled(false);
            stopGuiOwlModelOnly.setEnabled(guiOwlModelOnly.isBusy());
            guiOwlModelOnlyState.setText(guiOwlModelOnlyFeedback==null?guiOwlModelOnly.presentation():guiOwlModelOnlyFeedback);
        }

        if(!controlUiCurrent())return;
        refreshLiteRtQualificationControls();
        if(modelInfo==null)return;
        refreshProfilePermission();
        boolean available=HeptaAccessibilityService.connected()!=null;
        String device,modelName="本地模型",modelState;
        boolean configurationReady=false,visualProfile=false,visualObserve=false,boundTextProfile=false;
        LocalRuntimeConfig readinessConfiguration=null;
        try {
            LocalRuntimeConfig configuration=engine.configuration();readinessConfiguration=configuration;
            visualProfile=configuration.profile.visual();visualObserve=configuration.visualObservationOnly;
            boundTextProfile=configuration.profile.mini5Moe()||configuration.profile.mobi047()
                    ||configuration.profile.litert021()||configuration.profile.qwen4CompactV2()||configuration.hcsnConfiguration();
            device="npu".equals(configuration.compute)?"Hexagon NPU":"Adreno GPU";modelName=configuration.profile.displayName;
            if(visualProfile)device="Hexagon NPU + Adreno GPU视觉";
            if(configuration.hcsnConfiguration()){
                HcsnRuntimeAssets.read(this);cachedModelFilePresent=true;
            }else if(inspectModelFile||configuration.profile.mobi047()||configuration.profile.qwen4CompactV2())
                cachedModelFilePresent=configuration.profile.qwen4CompactV2()?Qwen4GeneralAssets.ready(engine.modelDirectory()):configuration.profile.mobi047()?
                    completeMobiModelFiles(engine.modelDirectory()):engine.modelFile().isFile()
                    &&(!visualProfile||new File(engine.modelDirectory(),VlmResultContract.named(configuration.profile.id).projectorFilename).isFile());
            modelState=(configuration.profile.mobi047()||configuration.profile.qwen4CompactV2())?(cachedModelFilePresent?"本地模型包齐备，启动时核验":"本地模型包不完整"):
                    cachedModelFilePresent?"本地模型已导入":"本地模型待导入";
            if(visualProfile)modelState+=visualObserve?" · 仅观察，不执行工具":" · 本地视觉工具模式";
            if(configuration.hcsnConfiguration()){
                device="Adreno GPU · 离屏 GLES";
                modelState="内置 HCSN 权重已核验 · 任务启动时核验 GPU";
            }
            configurationReady=true;
        }catch(Exception error) {
            device="运行参数待修正";modelState="本地配置错误："+HeptaAccessibilityService.message(error);
        }
        boolean automaticPresentation=automaticMode()&&backgroundMode.isChecked();
        String automaticState=automaticStarts==null?null:automaticStarts.presentation();
        if(automaticPresentation&&automaticStartPending())
            modelIdentity.setText(automaticState==null?"本次自动任务模型准备中":automaticState);
        else modelIdentity.setText((automaticPresentation&&tasks.isRunning()?"本次任务模型："
                :automaticPresentation?"已保存配置：":"当前模型：")+modelName+" · "+device);
        String configurationPrefix=automaticPresentation&&!tasks.isRunning()?"已保存配置 "+modelName+" · ":"";
        modelInfo.setText(configurationPrefix+modelState+" · "+(available?"无障碍已启用":"请启用无障碍"));
        modelDiagnostics.setText((automaticPresentation&&!tasks.isRunning()?"已保存配置：":"")+modelName+" · "+device+" · 无外部模型"
                +(configurationReady&&boundTextProfile?"\n此模型不支持独立文本推理；请用“通用任务”选择应用、输入指令并点击“开始任务”。":""));
        LocalProbeApplication modelApp=(LocalProbeApplication)getApplication();
        if(explicitAgent!=null){
            runExplicitAgent.setEnabled(false);
            boolean pending=ExplicitAgentSession.hasPending(this);recoverExplicitAgent.setVisibility(pending?View.VISIBLE:View.GONE);
            recoverExplicitAgent.setEnabled(explicitAgentUiIdle(true,false));
            String explicitState="原 Qwen 应用任务入口已退役；已有任务可继续清理。";
            if(pending||explicitAgent.running())explicitState+="\n"+explicitAgent.message();
            explicitAgentState.setText(explicitState);
        }
        if(explicitReadOnly!=null){
            boolean selectedIdle=!profileCatalogueLoading&&!automaticStartPending()&&modelApp.canUseExplicitReadOnly(false);
            chooseExplicitApp.setEnabled(selectedIdle);viewExplicitApp.setEnabled(selectedIdle&&explicitSelection!=null);
            boolean pending=ExplicitReadOnlySession.hasPending(this);
            recoverExplicitApp.setVisibility(pending?View.VISIBLE:View.GONE);
            recoverExplicitApp.setEnabled(!profileCatalogueLoading&&!automaticStartPending()&&modelApp.canUseExplicitReadOnly(true));
            String label=explicitSelection==null?"尚未选择其他应用":explicitSelection.choice.label+" · 工作资料 "+explicitSelection.choice.profile.userId+" · "+explicitSelection.choice.packageName;
            explicitAppState.setText(label+"\n"+(explicitChoiceFeedback==null?explicitReadOnly.message():explicitChoiceFeedback)
                    +(pending&&!explicitReadOnly.running()?"\n上一次后台空间尚未确认退出；原记录会保留到清理核验通过。":""));
        }
        if(contactsModelRead!=null){
            runContactsModelRead.setEnabled(false);
            boolean pending=ContactsModelReadSession.hasPending(this);
            recoverContactsModelRead.setVisibility(pending?View.VISIBLE:View.GONE);
            recoverContactsModelRead.setEnabled(contactsModelUiIdle(true,false));
            String retired="原通讯录 Qwen 模型入口已退役；当前 HCSN 未接入通讯录读取。已有任务可继续清理。";
            contactsModelReadState.setText(retired+(pending||contactsModelRead.running()?"\n"+contactsModelRead.message():"")
                    +(explicitChoiceFeedback==null?"":"\n"+explicitChoiceFeedback));
        }
        viewXiaomiHome.setEnabled(!recoveryOnlyMode&&generalUiIdle(false,false));
        importLocalModel.setEnabled(pendingImportAsset==null&&!profileCatalogueLoading&&modelApp.canImportLocalModel());
        importStagedModel.setEnabled(pendingImportAsset==null&&!profileCatalogueLoading&&modelApp.canImportLocalModel());
        cleanupMini5Staging.setEnabled(pendingImportAsset==null&&!profileCatalogueLoading&&modelApp.canImportLocalModel());
        cancelModelImport.setText(modelImport.isStagingCleanup()?"取消清理":"取消导入");
        cancelModelImport.setVisibility(modelImport.isBusy()?View.VISIBLE:View.GONE);
        cancelModelImport.setEnabled(modelImport.isBusy());localModelImportState.setText(modelImport.state());
        chooseLocalModel.setEnabled(!profileCatalogueLoading&&modelApp.canChangeLocalModelSettings(false));
        restoreLocalModel.setEnabled(!profileCatalogueLoading&&modelApp.canChangeLocalModelSettings(true));
        String settingsPresentation=modelSettingsPresentation(modelSettings.state(),automaticPresentation,generalMode());
        localModelSettingsState.setText(settingsPresentation+"\n内置 HCSN 权重编辑 1 · 仅本机 GPU · 无旧 LLM 回退。"
                +(automaticStartDiagnostics==null?"":"\n自动任务准备："+automaticStartDiagnostics));
        taskState.setText(TaskDisplayText.forStatus(automaticState==null?tasks.state():automaticState));taskLog.setText(tasks.log());
        boolean busy=ContactsModelReadSession.blocksWork(this)||(GuiOwlModelOnlySession.blocksWork(this)||LocalToolBenchmarkSession.blocksWork(this))||tasks.isRunning()||engine.isBusy()||profileCatalogueLoading||automaticStartPending()
                ||explicitReadOnly!=null&&explicitReadOnly.running()||explicitAgent!=null&&explicitAgent.running()||generalApp!=null&&(generalApp.running()||generalApp.catalogueCleanupPending());
        backgroundPermissionState.setText("独立 root 权限核验记录\n"+backgroundPermission.state());
        boolean recoveryAvailable=tasks.canAcknowledgeInterruption();
        BackgroundRecoveryPresentation recovery=BackgroundRecoveryPresentation.from(tasks.isRunning(),tasks.isRecovering(),
                tasks.hasBackgroundLease(),tasks.isBlocked(),recoveryAvailable,
                recoveryAvailable?null:tasks.interruptionRecoveryUnavailableReason(),tasks.state());
        recoveryCard.setVisibility(recovery.visible?View.VISIBLE:View.GONE);
        recoveryTitle.setText(recovery.title);recoveryMessage.setText(recoveryUiFeedback==null||tasks.isRecovering()
                ?recovery.message:recoveryUiFeedback+"\n"+recovery.message);
        backgroundSummary.setText(recovery.visible?recovery.title:tasks.isRunning()&&backgroundMode.isChecked()?"正在后台执行":
                tasks.hasBackgroundLease()?"上次后台空间待清理":
                backgroundMode.isChecked()?(independentProfileDisplay.isChecked()?"将在所选隔离资料应用的独立后台显示中操作":
                        independentPersonalDisplay.isChecked()?"将在所选个人空间应用的新建独立后台显示中操作":"将在所选起始应用的后台空间操作")
                        :TaskStartReadiness.BACKGROUND_ONLY);
        if(automaticMode()&&backgroundMode.isChecked()&&!tasks.isRunning()&&!tasks.hasBackgroundLease()&&!recovery.visible)
            backgroundSummary.setText("按本次完整任务选择已保存的应用实例和首选模型；每次只执行一个目标。");
        boolean autoControls=!busy&&!tasks.isBlocked()&&!tasks.isRecovering()&&!tasks.hasBackgroundLease()&&!backgroundPermission.blocksOtherWork()&&!modelSettings.isBusy()&&!modelImport.isBusy();
        if(automaticTargetMode!=null)automaticTargetMode.setEnabled(autoControls);
        if(pickAutomaticTargets!=null){pickAutomaticTargets.setEnabled(autoControls);pickAutomaticTargets.setText("管理自动目标与首选模型（"+(automaticTargets==null?0:automaticTargets.targets.size())+" 个）");}
        if(pickAutomaticInstance!=null){pickAutomaticInstance.setVisibility(automaticMode()&&automaticResolution!=null&&automaticResolution.matches.size()>1?View.VISIBLE:View.GONE);pickAutomaticInstance.setEnabled(autoControls);}
        openRootManager.setEnabled(rootManagerNavigationIdle());
        prepareBackgroundPermission.setEnabled(!busy&&!tasks.isBlocked()&&!tasks.isRecovering()&&!tasks.hasBackgroundLease()
                &&!visualDiagnostic.isBusy()&&!visualDiagnostic.isBlocked()&&!uiVenusDiagnostic.isBusy()&&!uiVenusDiagnostic.isBlocked());
        backgroundMode.setEnabled(!busy&&!tasks.isRecovering());pickBackgroundApps.setEnabled(!busy&&!tasks.isRecovering());initialBackgroundApp.setEnabled(!busy&&!tasks.isRecovering());
        pickProfileTarget.setEnabled(!busy&&!tasks.isBlocked()&&!tasks.isRecovering()&&!tasks.hasBackgroundLease()&&!backgroundPermission.blocksOtherWork());
        independentProfileDisplay.setEnabled(backgroundMode.isChecked()&&!busy&&!tasks.isBlocked()&&!tasks.isRecovering()
                &&!tasks.hasBackgroundLease()&&!backgroundPermission.blocksOtherWork()
                &&(selectedProfileTarget()!=null||independentProfileDisplay.isChecked()||backgroundDisplayPreferenceError!=null));
        independentPersonalDisplay.setEnabled(backgroundMode.isChecked()&&!busy&&!tasks.isBlocked()&&!tasks.isRecovering()
                &&!tasks.hasBackgroundLease()&&!backgroundPermission.blocksOtherWork()
                &&(personalIndependentTarget()||independentPersonalDisplay.isChecked()||backgroundDisplayPreferenceError!=null));
        if(automaticMode()){pickBackgroundApps.setEnabled(false);pickProfileTarget.setEnabled(false);initialBackgroundApp.setEnabled(false);independentProfileDisplay.setEnabled(false);independentPersonalDisplay.setEnabled(false);}
        cleanupBackground.setVisibility(tasks.hasBackgroundLease()?View.VISIBLE:View.GONE);
        cleanupBackground.setEnabled(!modelSettings.isBusy()&&!tasks.isRunning()&&!tasks.isRecovering()&&!backgroundPermission.blocksOtherWork());
        acknowledgeInterruption.setVisibility(tasks.isBlocked()||tasks.isRecovering()||recoveryAvailable?View.VISIBLE:View.GONE);
        acknowledgeInterruption.setEnabled(recoveryAvailable);
        String backgroundError=backgroundChoiceError();
        previewTaskAuthorization();
        pickBackgroundApps.setText(backgroundError==null
                ?(backgroundPackages.isEmpty()?"选择后台应用范围":"后台范围："+backgroundPackages.size()+" 个应用（更改）")
                :"后台应用范围（需重新确认）");
        stopTask.setEnabled(!(GuiOwlModelOnlySession.blocksWork(this)||LocalToolBenchmarkSession.blocksWork(this))&&(automaticStartPending()||(busy&&!modelSettings.isBusy()&&!modelImport.isBusy())));
        runText.setEnabled(false);
        updatePrefillDiagnosticButtons(busy,tasks.isBlocked());
        runMobi048.setEnabled(false);
        acknowledgeMobi048.setVisibility(mobi048Diagnostic.isBlocked()?View.VISIBLE:View.GONE);
        acknowledgeMobi048.setEnabled(!profileCatalogueLoading&&!automaticStartPending()&&mobi048Diagnostic.canAcknowledgeInterruption());
        mobi048RecoveryState.setText(mobi048Diagnostic.recoveryMessage());
        mobi048RecoveryState.setVisibility(mobi048Diagnostic.recoveryMessage().isEmpty()?View.GONE:View.VISIBLE);
        Mobi048AppModelEngine.Result mobi048=mobi048Diagnostic.lastResult();
        if(mobi048!=null&&!mobi048.runId.equals(lastShownMobi048ProbeId))renderMobi048Probe(mobi048);
        if(mobi048Diagnostic.isBlocked()){
            runText.setEnabled(false);runMobi048.setEnabled(false);
            if(mobi048==null)mobi048ProbeOutput.setText(mobi048Diagnostic.recoveryMessage());
        }
        runQwen4.setEnabled(false);
        cancelQwen4.setEnabled(qwen4Diagnostic.isBusy()&&!profileCatalogueLoading&&!automaticStartPending());
        acknowledgeQwen4.setVisibility(qwen4Diagnostic.isBlocked()?View.VISIBLE:View.GONE);
        acknowledgeQwen4.setEnabled(!profileCatalogueLoading&&!automaticStartPending()&&qwen4Diagnostic.canAcknowledgeInterruption());
        qwen4RecoveryState.setText(qwen4Diagnostic.recoveryMessage());
        qwen4RecoveryState.setVisibility(qwen4Diagnostic.recoveryMessage().isEmpty()?View.GONE:View.VISIBLE);
        Qwen4AppModelEngine.Result qwen4=qwen4Diagnostic.lastResult();
        if(qwen4!=null&&!qwen4.runId.equals(lastShownQwen4ProbeId))renderQwen4Probe(qwen4);
        if(qwen4Diagnostic.isBlocked()){
            runText.setEnabled(false);runMobi048.setEnabled(false);runQwen4.setEnabled(false);
            if(qwen4==null)qwen4ProbeOutput.setText(qwen4Diagnostic.recoveryMessage());
        }
        LocalTaskController.TaskResult result=tasks.lastResult();
        if(result!=null){
            taskResult.setText("上次任务结果："+TaskDisplayText.forStatus(result.displaySummary));
            taskDiagnostics.setText("任务："+result.taskId+"\n步骤："+result.steps
                    +"\n退出状态已确认："+result.cleanupKnown+"\n记录："+result.evidenceDirectory);
        }else{
            taskResult.setText("");taskDiagnostics.setText(tasks.taskId()==null?"":"任务："+tasks.taskId());
        }
        LocalModelEngine.Result probe=engine.lastResult();
        if(probe!=null&&!engine.isBusy()&&!probe.runId.equals(lastShownProbeId))renderProbe(probe);
        MobiMindModelEngine.Result visual=visualDiagnostic.lastResult();
        if(visual!=null&&!visual.runId.equals(lastShownVisualProbeId))renderVisualProbe(visual);
        if(visualDiagnostic.isBlocked()){
            runText.setEnabled(false);
            if(visual==null)visualProbeOutput.setText(visualDiagnostic.recoveryMessage());
        }
        UiVenusModelEngine.Result venus=uiVenusDiagnostic.lastResult();
        if(venus!=null&&!venus.runId.equals(lastShownUiVenusProbeId))renderUiVenusProbe(venus);
        if(uiVenusDiagnostic.isBlocked()){
            runText.setEnabled(false);
            if(venus==null)uiVenusProbeOutput.setText(uiVenusDiagnostic.recoveryMessage());
        }
        refreshStartReadiness(available,configurationReady,busy,backgroundError,modelState,recovery,readinessConfiguration);
        refreshGeneralApp(available,configurationReady,busy,readinessConfiguration);
    }
    /** The explanation and Start button consume the same captured gate result. */
    private void refreshStartReadiness(boolean available,boolean configurationReady,boolean busy,
            String backgroundError,String modelState,BackgroundRecoveryPresentation recovery,LocalRuntimeConfig runtime){
        if(generalMode())return;
        TaskStartReadiness.Inputs value=new TaskStartReadiness.Inputs();
        value.accessibilityReady=available;value.configurationReady=configurationReady;value.busy=busy;
        value.taskBlocked=tasks.isBlocked();value.backgroundMode=backgroundMode.isChecked();value.automaticMode=automaticMode();
        value.backgroundError=backgroundError;value.configurationMessage=modelState;
        if(configurationReady&&!busy&&!value.automaticMode&&value.backgroundMode&&backgroundError==null
                &&TaskStartReadiness.checksManualVisualSelection(runtime)){
            try{
                String owner=taskInput.getText().toString();
                BackgroundTaskTarget target=BackgroundTaskTarget.resolveExplicitSelection(owner,selectedBackgroundPackage(),
                        backgroundPackages,selectedProfileTarget(),NativeOwnerDateClock.forOwner(owner));
                BackgroundSession.Selection selected=new BackgroundSession.Selection(target,
                        selectedIndependentProfileDisplay(),selectedIndependentPersonalDisplay());
                value.manualModelSelection=TaskStartReadiness.manualVisualSelection(runtime,owner,selected);
            }catch(RuntimeException error){
                value.manualModelSelection=new TaskStartReadiness.Diagnostic(true,"本次目标",
                        HeptaAccessibilityService.message(error),
                        "检查任务内容与后台应用选择，再确认所用模型。",TaskStartReadiness.Target.BACKGROUND_APPS);
            }
        }
        value.recoveryMessage=recovery.visible?recovery.title+"。"+recovery.message:tasks.state();
        value.activeTask=tasks.isRunning()||automaticStartPending();
        if(tasks.isRunning()){
            value.busyMessage="本次任务仍在运行。";value.busyNextStep="等待本次任务结束，或点击「停止」。";value.busyTarget=TaskStartReadiness.Target.STOP;
        }else if(automaticStartPending()){
            value.busyMessage="正在准备本次自动任务。";value.busyNextStep="等待准备结束，或点击「停止」取消本次准备。";value.busyTarget=TaskStartReadiness.Target.STOP;
        }else if(profileCatalogueLoading){
            value.busyMessage="正在读取可选择的应用与模型。";value.busyNextStep="等待本次读取结束，再选择目标。";value.busyTarget=TaskStartReadiness.Target.NONE;
        }else if(backgroundPermission.blocksOtherWork()){
            value.busyMessage=backgroundPermission.state();value.busyNextStep="查看首页的后台权限状态，等待本次核验或退出确认。";value.busyTarget=TaskStartReadiness.Target.PERMISSION;
        }else if(modelSettings.isBusy()){
            value.busyMessage="本地模型配置正在处理。";value.busyNextStep="等待配置完成，再开始任务。";value.busyTarget=TaskStartReadiness.Target.MODEL;
        }else if(modelImport.isBusy()){
            value.busyMessage="本地模型文件正在导入。";value.busyNextStep="等待导入结束，或使用「取消导入」。";value.busyTarget=TaskStartReadiness.Target.MODEL;
        }
        value.backgroundTarget=automaticMode()?(automaticResolution!=null&&automaticResolution.matches.size()>1
                ?TaskStartReadiness.Target.AUTOMATIC_INSTANCE:TaskStartReadiness.Target.AUTOMATIC_TARGETS):TaskStartReadiness.Target.BACKGROUND_APPS;
        value.diagnostics=new TaskStartReadiness.Diagnostic[]{
            new TaskStartReadiness.Diagnostic(mobi048Diagnostic.isBlocked(),"048",mobi048Diagnostic.recoveryMessage(),
                    acknowledgeMobi048.isEnabled()?"在诊断区点击「确认048诊断中断」，完成现有核验。":"查看048诊断说明；恢复条件尚未满足时继续等待退出确认。",TaskStartReadiness.Target.MOBI048),
            new TaskStartReadiness.Diagnostic(qwen4Diagnostic.isBlocked(),"Qwen4",qwen4Diagnostic.recoveryMessage(),
                    acknowledgeQwen4.isEnabled()?"在诊断区点击「确认 Qwen4 诊断中断」，完成现有核验。":"查看 Qwen4 诊断说明；恢复条件尚未满足时继续等待退出确认。",TaskStartReadiness.Target.QWEN4),
            new TaskStartReadiness.Diagnostic(visualDiagnostic.isBlocked(),"MobiMind",visualDiagnostic.recoveryMessage(),
                    "查看 MobiMind 诊断记录；原进程退出与清理未确认前不能开始新任务。",TaskStartReadiness.Target.MOBIMIND),
            new TaskStartReadiness.Diagnostic(uiVenusDiagnostic.isBlocked(),"UI-Venus",uiVenusDiagnostic.recoveryMessage(),
                    "查看 UI-Venus 诊断记录；原进程退出与清理未确认前不能开始新任务。",TaskStartReadiness.Target.UI_VENUS)};
        startReadiness=TaskStartReadiness.from(value);
        startTask.setEnabled(GeneralAppStartPresentation.enabled(startReadiness.canStart&&!(GuiOwlModelOnlySession.blocksWork(this)||LocalToolBenchmarkSession.blocksWork(this)),taskInput.getText().toString()));
        boolean emptyTask=startReadiness.canStart&&!GeneralAppStartPresentation.hasTask(taskInput.getText().toString());
        startReadinessTitle.setText(emptyTask?"请输入本次任务":startReadiness.title());
        startReadinessMessage.setText(emptyTask?GeneralAppStartPresentation.EMPTY_TASK:startReadiness.message());
        showStartReadiness.setVisibility(emptyTask||startReadiness.target!=TaskStartReadiness.Target.NONE?View.VISIBLE:View.GONE);
        String automaticState=automaticStarts==null?null:automaticStarts.presentation();
        taskState.setText(startReadiness.footer(TaskDisplayText.forStatus(automaticState==null?tasks.state():automaticState),automaticStartFeedback));
    }
    /** Scroll/expand this Activity only. Never invoke the target button or a permission action. */
    private void revealStartReadiness(){
        if(!controlUiCurrent())return;
        View target;
        if(generalMode()){
            if(generalReadinessTarget==null)return;
            if(generalReadinessDiagnostics)diagnostics.setVisibility(View.VISIBLE);
            target=generalReadinessTarget;
        }else{
            if(startReadiness==null)return;
            if(startReadiness.canStart&&!GeneralAppStartPresentation.hasTask(taskInput.getText().toString()))target=taskInput;
            else switch(startReadiness.target){
            case ACCESSIBILITY:target=accessibility;break;
            case MODEL:target=chooseLocalModel;break;
            case BACKGROUND_MODE:target=backgroundMode;break;
            case BACKGROUND_APPS:target=pickBackgroundApps;break;
            case AUTOMATIC_TARGETS:target=pickAutomaticTargets;break;
            case AUTOMATIC_INSTANCE:target=pickAutomaticInstance;break;
            case RECOVERY:target=recoveryCard;break;
            case PERMISSION:target=backgroundPermissionState;break;
            case STOP:target=stopTask;break;
            case MOBI048:diagnostics.setVisibility(View.VISIBLE);target=acknowledgeMobi048;break;
            case QWEN4:diagnostics.setVisibility(View.VISIBLE);target=acknowledgeQwen4;break;
            case MOBIMIND:diagnostics.setVisibility(View.VISIBLE);target=visualProbeOutput;break;
            case UI_VENUS:diagnostics.setVisibility(View.VISIBLE);target=uiVenusProbeOutput;break;
            case DIAGNOSTICS:diagnostics.setVisibility(View.VISIBLE);target=diagnostics;break;
            default:return;
            }
        }
        target.post(() -> {
            if(accessibilityUiStarted&&hasWindowFocus()&&!isFinishing()&&!isDestroyed())
                target.requestRectangleOnScreen(new android.graphics.Rect(0,0,target.getWidth(),
                        Math.max(1,Math.min(target.getHeight(),dp(300)))),false);
        });
    }
    private void recordUiVenusTrigger(String nonce,String requestId,boolean accepted,boolean consumed,String error){
        AtomicFile file=new AtomicFile(new File(getFilesDir(),"ui-venus-probe-trigger-result.json"));FileOutputStream out=null;
        try{
            JSONObject value=new JSONObject().put("schema","hepta.private-ui-venus-trigger.v1").put("accepted",accepted)
                .put("request_id",requestId==null?JSONObject.NULL:requestId)
                .put("nonce_sha256",nonce==null?JSONObject.NULL:MobiMindContract.sha(nonce.getBytes(StandardCharsets.UTF_8)))
                .put("error",error==null?JSONObject.NULL:error).put("app_uid",android.os.Process.myUid())
                .put("app_pid",android.os.Process.myPid()).put("at_wall_ms",System.currentTimeMillis())
                .put("private_request_consumed",consumed?Boolean.TRUE:JSONObject.NULL)
                .put("consume_completed",consumed).put("actions_executed",false).put("automatic_resume",false);
            out=file.startWrite();out.write(value.toString(2).getBytes(StandardCharsets.UTF_8));out.getFD().sync();file.finishWrite(out);out=null;
            android.system.Os.chmod(file.getBaseFile().getPath(),0600);
        }catch(Exception ignored){if(out!=null)file.failWrite(out);}
    }
    private void recordVisualTrigger(String nonce,String requestId,boolean accepted,boolean consumed,String error){
        AtomicFile file=new AtomicFile(new File(getFilesDir(),"mobi-probe-trigger-result.json"));FileOutputStream out=null;
        try{
            JSONObject value=new JSONObject().put("schema","hepta.private-mobimind-trigger.v1").put("accepted",accepted)
                .put("request_id",requestId==null?JSONObject.NULL:requestId)
                .put("nonce_sha256",nonce==null?JSONObject.NULL:MobiMindContract.sha(nonce.getBytes(StandardCharsets.UTF_8)))
                .put("error",error==null?JSONObject.NULL:error).put("app_uid",android.os.Process.myUid())
                .put("app_pid",android.os.Process.myPid()).put("at_wall_ms",System.currentTimeMillis())
                .put("private_request_consumed",consumed?Boolean.TRUE:JSONObject.NULL)
                .put("consume_completed",consumed).put("actions_executed",false).put("automatic_resume",false);
            out=file.startWrite();out.write(value.toString(2).getBytes(StandardCharsets.UTF_8));out.getFD().sync();file.finishWrite(out);out=null;
            android.system.Os.chmod(file.getBaseFile().getPath(),0600);
        }catch(Exception ignored){if(out!=null)file.failWrite(out);}
    }
    private void recordDebugTrigger(String nonceSha,boolean accepted,boolean consumed,String error){
        AtomicFile file=new AtomicFile(new File(getFilesDir(),"debug-trigger-result.json"));FileOutputStream out=null;
        try{
            JSONObject value=new JSONObject().put("schema","hepta.private-debug-trigger.v1").put("accepted",accepted)
                .put("nonce_sha256",nonceSha==null?JSONObject.NULL:nonceSha).put("error",error==null?JSONObject.NULL:error)
                .put("app_uid",android.os.Process.myUid()).put("at_wall_ms",System.currentTimeMillis())
                .put("private_request_consumed",consumed).put("automatic_resume",false);
            out=file.startWrite();out.write(value.toString(2).getBytes(StandardCharsets.UTF_8));file.finishWrite(out);out=null;
            android.system.Os.chmod(file.getBaseFile().getPath(),0600);
        }catch(Exception ignored){if(out!=null)file.failWrite(out);}
    }
    @Override protected void onStart(){super.onStart();
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.start();return;}
        if(!controlUiCurrent())return;if(tasks!=null)tasks.bind(this);if(backgroundPermission!=null)backgroundPermission.bind(this);if(modelSettings!=null)modelSettings.bind(this);if(modelImport!=null)modelImport.bind(this);
        if(explicitAgent!=null)explicitAgent.addListener(this);
        if(explicitReadOnly!=null)explicitReadOnly.addListener(this);
        if(contactsModelRead!=null)contactsModelRead.addListener(this);
        if(generalApp!=null)generalApp.addListener(this);
        accessibilityUiStarted=true;HeptaAccessibilityService.addConnectionListener(accessibilityConnectionChanged);
        if(profilePermissionService!=null)profilePermissionService.permissionUi().bind(profilePermissionChanged);
        refreshProfilePermission();
    }
    @Override protected void onResume(){super.onResume();if(manualCtripLoginUi!=null)manualCtripLoginUi.foreground(true);
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.refresh();return;}
        if(!controlUiCurrent())return;reconcileCompletedGeneralCatalogueRead();
        if(tasks!=null){recheckBackgroundChoice();refresh();}
        if(noteResults!=null)noteResults.resume(generalApp==null?null:generalApp.lastTaskResult());}
    @Override public void onWindowFocusChanged(boolean focused){
        super.onWindowFocusChanged(focused);
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.refresh();return;}
        if(!controlUiCurrent())return;
        if(!focused&&profilePermissionService!=null)profilePermissionService.permissionUi().ownerVisibility(this,null,false);
        refreshLiteRtQualificationControls();
        if(focused&&accessibilityUiStarted){refreshProfilePermission();refreshGeneralConfirmation();}
    }
    @Override protected void onStop(){
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.stop();super.onStop();return;}
        automaticUiDetached();detachControlUi();super.onStop();}
    @Override protected void onDestroy(){if(manualCtripLoginUi!=null)manualCtripLoginUi.dismiss();
        if(recoveryOnlyMode){if(recoveryOnlyUi!=null)recoveryOnlyUi.destroy();super.onDestroy();return;}
        automaticUiDetached();detachControlUi();super.onDestroy();}
    private void detachControlUi(){
        if(noteResults!=null)noteResults.detach();
        if(liteRtQualification!=null)liteRtQualification.cancel();
        if(guiOwlModelOnly!=null)guiOwlModelOnly.ownerDetached(this);
        if(localToolBenchmark!=null)localToolBenchmark.ownerDetached(this);
        if(recoverGeneralApp!=null)recoverGeneralApp.removeCallbacks(generalRecoveryExpiryRefresh);
        generalChoiceEpoch++;
        if(generalApp!=null)generalApp.removeListener(this);
        if(explicitReadOnly!=null)explicitReadOnly.removeListener(this);
        if(contactsModelRead!=null)contactsModelRead.removeListener(this);
        if(generalConfirmationDialog!=null){generalConfirmationDialog.dismiss();generalConfirmationDialog=null;shownGeneralConfirmation=null;}
        if(explicitAgent!=null)explicitAgent.removeListener(this);accessibilityUiStarted=false;HeptaAccessibilityService.removeConnectionListener(accessibilityConnectionChanged);
        if(profilePermissionService!=null){
            profilePermissionService.permissionUi().ownerVisibility(this,null,false);
            profilePermissionService.permissionUi().unbind(profilePermissionChanged);
        }
        if(tasks!=null)tasks.unbind(this);if(backgroundPermission!=null)backgroundPermission.unbind(this);if(modelSettings!=null)modelSettings.unbind(this);if(modelImport!=null)modelImport.unbind(this);
    }
}
