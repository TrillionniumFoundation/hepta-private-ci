package org.trillionnium.hepta.local;

import android.content.Context;
import java.io.File;

/** One cached controller, one exact runtime/delegate binding per task.
 * Settings can select the next task's modality only after the prior delegate proves cleanup.
 */
public final class RuntimeInferenceAdapter implements LocalInference {
    interface Factory {LocalInference create(LocalRuntimeConfig config);}
    private final LocalModelEngine engine;
    private final Factory factory;
    private volatile Binding binding;
    private static final class Binding {
        final String taskId;
        final LocalModelEngine.RuntimeGeneration runtime;
        final LocalInference delegate;
        boolean ending;
        Binding(String taskId,LocalModelEngine.RuntimeGeneration runtime,LocalInference delegate){
            this.taskId=taskId;this.runtime=runtime;this.delegate=delegate;
        }
    }
    public RuntimeInferenceAdapter(Context context,LocalModelEngine engine){
        this(engine,factory(context,engine));
    }
    private static Factory factory(final Context context,final LocalModelEngine engine){
        if(context==null||engine==null)throw new IllegalArgumentException("context and shared engine required");
        return config->{
            if(!config.hcsnConfiguration())throw new IllegalStateException("legacy LLM adapters are retired");
            return new HcsnLocalInferenceAdapter(context,engine);
        };
    }
    RuntimeInferenceAdapter(LocalModelEngine engine,Factory factory){
        if(engine==null||factory==null)throw new IllegalArgumentException("shared engine and adapter factory required");
        this.engine=engine;this.factory=factory;
    }
    @Override public LocalRuntimeConfig configuration(){
        Binding value=binding;
        return value==null?engine.configuration():value.runtime.configuration();
    }
    @Override public boolean acceptsObservedImage(){return configuration().profile.visual();}
    @Override public boolean requiresObservedBinding(){return (configuration().profile.mobi047()||configuration().profile.mini5Moe()||configuration().profile.qwen4CompactV2()||configuration().profile.litert021()||configuration().hcsnConfiguration());}
    @Override public boolean modelOutputDispatchAllowed(){return !configuration().visualObservationOnly;}
    @Override public long requestCompletionGraceMillis(){
        Binding value=binding;
        if(value!=null)return value.delegate.requestCompletionGraceMillis();
        LocalRuntimeConfig config=configuration();
        if(config.profile.litert021())return LiteRt021Contract.CLEANUP_MILLIS;
        return config.profile.visual()||(config.profile.mobi047()||config.profile.mini5Moe()||config.profile.qwen4CompactV2())?VlmPins.COMPLETION_GRACE_MILLIS:
                OwnedWorkerCancellation.requestCompletionGraceMillis("npu".equals(config.compute));
    }
    @Override public synchronized void beginTask(String taskId){
        TaskCleanup.requireTaskId(taskId);
        if(binding!=null)throw new IllegalStateException("prior task still owns its runtime adapter");
        LocalModelEngine.RuntimeGeneration runtime=engine.runtimeGeneration();
        LocalRuntimeConfig config=runtime.configuration();
        LocalInference delegate=factory.create(config);
        if(delegate==null||delegate.configuration()!=config||delegate.acceptsObservedImage()!=config.profile.visual()
                ||delegate.requiresObservedBinding()!=(config.profile.mobi047()||config.profile.mini5Moe()||config.profile.qwen4CompactV2()||config.profile.litert021()||config.hcsnConfiguration())
                ||delegate.modelOutputDispatchAllowed()==config.visualObservationOnly
                ||engine.runtimeGeneration()!=runtime)
            throw new IllegalStateException("inference adapter differs from the captured runtime generation");
        Binding value=new Binding(taskId,runtime,delegate);binding=value;
        // Retain the binding even when beginTask throws after taking a model slot.
        delegate.beginTask(taskId);
        if(engine.runtimeGeneration()!=runtime)
            throw new IllegalStateException("runtime generation changed while reserving the task");
    }
    /** Identity of an already reserved visual delegate, not a new inference or
     * Android dispatch capability. It cannot migrate to a later task binding. */
    final class CalendarModelBinding {
        private final Binding original;
        private CalendarModelBinding(Binding original){this.original=original;}
        VlmInferenceAdapter requireCurrent(String taskId,LocalRuntimeConfig config){
            synchronized(RuntimeInferenceAdapter.this){
                Binding value=requireCalendarTask(taskId,config);
                if(value!=original)throw new IllegalStateException("calendar runtime task binding changed");
                return (VlmInferenceAdapter)value.delegate;
            }
        }
    }
    private Binding requireCalendarTask(String taskId,LocalRuntimeConfig config){
        Binding value=current();
        if(!value.taskId.equals(taskId)||value.runtime.configuration()!=config
                ||!config.nativeCalendarToolsConfiguration()
                ||!(value.delegate instanceof VlmInferenceAdapter)
                ||value.delegate.configuration()!=config||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same reserved pinned visual task delegate required");
        return value;
    }
    synchronized CalendarModelBinding bindCalendarModel(String taskId,LocalRuntimeConfig config){
        return new CalendarModelBinding(requireCalendarTask(taskId,config));
    }
    /** Read-only continuity of a runtime reserved before the original Notes
     * model request. This grants no tool, payload, target or Android effect. */
    final class NotesModelBinding {
        private final Binding original;
        private NotesModelBinding(Binding original){this.original=original;}
        void requireCurrent(String taskId,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                if(requireNotesTask(taskId,config)!=original)
                    throw new IllegalStateException("Notes runtime task binding changed");
            }
            original.runtime.source.unchanged();
            synchronized(RuntimeInferenceAdapter.this){
                if(requireNotesTask(taskId,config)!=original)
                    throw new IllegalStateException("Notes runtime changed during source verification");
            }
        }
        java.util.Map<String,Object> evidence(){
            java.util.Map<String,Object> out=new java.util.LinkedHashMap<String,Object>();
            LocalRuntimeConfig config=original.runtime.configuration();
            out.put("runtime_generation",original.runtime.id);
            out.put("runtime_config_sha256",original.runtime.source.sha());
            out.put("model_profile",config.profile.id);out.put("compute",config.compute);
            out.put("context_tokens",config.contextTokens);out.put("threads",config.threads);
            out.put("visual_observation_only",config.visualObservationOnly);
            return out;
        }
    }
    private Binding requireNotesTask(String taskId,LocalRuntimeConfig config){
        Binding value=current();
        if(!value.taskId.equals(taskId)||value.runtime.configuration()!=config
                ||config.profile.visual()||config.visualObservationOnly||value.runtime.source==null
                ||value.delegate.configuration()!=config||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same reserved text task runtime required for Notes");
        return value;
    }
    synchronized NotesModelBinding bindNotesModel(String taskId,LocalRuntimeConfig config){
        return new NotesModelBinding(requireNotesTask(taskId,config));
    }
    /** Continuity of the already reserved native Qwen task; no action authority. */
    final class NativeSearchModelBinding {
        private final Binding original;
        private NativeSearchModelBinding(Binding original){this.original=original;}
        void requireCurrent(String taskId,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                if(requireNativeSearchTask(taskId,config)!=original)
                    throw new IllegalStateException("native search task binding changed");
            }
            original.runtime.source.unchanged();
            synchronized(RuntimeInferenceAdapter.this){
                if(requireNativeSearchTask(taskId,config)!=original)
                    throw new IllegalStateException("native search runtime changed during source verification");
            }
        }
    }
    private Binding requireNativeSearchTask(String taskId,LocalRuntimeConfig config){
        Binding value=current();
        if(!value.taskId.equals(taskId)||value.runtime.configuration()!=config
                ||!GeneralAppNativeSearchProposal.configured(config)||value.runtime.source==null
                ||!(value.delegate instanceof EngineInferenceAdapter)||value.delegate.configuration()!=config
                ||value.delegate.requiresObservedBinding()||value.delegate.acceptsObservedImage()
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same reserved native Qwen task required for search proposal");
        return value;
    }
    synchronized NativeSearchModelBinding bindNativeSearchModel(String taskId,LocalRuntimeConfig config){
        return new NativeSearchModelBinding(requireNativeSearchTask(taskId,config));
    }
    /** Read-only continuity of the already reserved native calculator task.
     * This object neither reserves a second slot nor grants Android input. */
    final class CalculatorModelBinding {
        private final Binding original;
        private CalculatorModelBinding(Binding original){this.original=original;}
        void requireCurrent(String taskId,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                if(requireCalculatorTask(taskId,config)!=original)
                    throw new IllegalStateException("calculator runtime task binding changed");
            }
            original.runtime.source.unchanged();
            synchronized(RuntimeInferenceAdapter.this){
                if(requireCalculatorTask(taskId,config)!=original)
                    throw new IllegalStateException("calculator runtime changed during source verification");
            }
        }
    }
    private Binding requireCalculatorTask(String taskId,LocalRuntimeConfig config){
        Binding value=current();
        if(!value.taskId.equals(taskId)||value.runtime.configuration()!=config
                ||!GeneralAppCalculatorTool.configured(config)||value.runtime.source==null
                ||!(value.delegate instanceof EngineInferenceAdapter)||value.delegate.configuration()!=config
                ||value.delegate.requiresObservedBinding()||value.delegate.acceptsObservedImage()
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same reserved native calculator task required");
        return value;
    }
    synchronized CalculatorModelBinding bindCalculatorModel(String taskId,LocalRuntimeConfig config){
        return new CalculatorModelBinding(requireCalculatorTask(taskId,config));
    }

    /** Read-only continuity of one original prepared LiteRT calculator delegate. */
    final class LiteRtCalculatorModelBinding {
        private final Binding original;
        private final CurrentTask task;
        private LiteRtCalculatorModelBinding(Binding original,CurrentTask task){this.original=original;this.task=task;}
        void requireCurrent(CurrentTask same,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                if(same!=task||requireLiteRtCalculatorTask(same,config)!=original)
                    throw new IllegalStateException("LiteRT calculator runtime task binding changed");
            }
            original.runtime.source.unchanged();
            synchronized(RuntimeInferenceAdapter.this){
                if(same!=task||requireLiteRtCalculatorTask(same,config)!=original)
                    throw new IllegalStateException("LiteRT calculator runtime changed during source verification");
            }
        }
        org.json.JSONObject receipt(CurrentTask same,LocalRuntimeConfig config,String request,String raw,
                String observation,String observationSha,String prompt,String schema,org.json.JSONObject model)throws Exception{
            requireCurrent(same,config);
            org.json.JSONObject proof=((LiteRtInferenceAdapter)original.delegate).calculatorReceipt(same,request,raw,
                    observation,observationSha,prompt,schema,model);
            requireCurrent(same,config);return proof;
        }
    }
    private Binding requireLiteRtCalculatorTask(CurrentTask task,LocalRuntimeConfig config)throws Exception{
        Binding value=current();
        if(task==null||!value.taskId.equals(task.taskId)||value.runtime.configuration()!=config
                ||!GeneralAppCalculatorTool.liteRtConfigured(config)||value.runtime.source==null
                ||!(value.delegate instanceof LiteRtInferenceAdapter)||value.delegate.configuration()!=config
                ||!value.delegate.requiresObservedBinding()||value.delegate.acceptsObservedImage()
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same reserved prepared LiteRT calculator task required");
        ((LiteRtInferenceAdapter)value.delegate).requireCalculatorTask(task);return value;
    }
    synchronized LiteRtCalculatorModelBinding bindLiteRtCalculatorModel(CurrentTask task,LocalRuntimeConfig config)throws Exception{
        return new LiteRtCalculatorModelBinding(requireLiteRtCalculatorTask(task,config),task);
    }

    /** Uses only the already reserved LiteRT delegate; it creates no second model slot. */
    private synchronized LiteRtInferenceAdapter requireLiteRtTypedProposal(String taskId){
        Binding value=current();LocalRuntimeConfig config=value.runtime.configuration();
        if(!value.taskId.equals(taskId)||!config.litert021TextToolsConfiguration()
                ||!(value.delegate instanceof LiteRtInferenceAdapter)
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalStateException("same prepared exact-profile LiteRT task required for typed proposal");
        return (LiteRtInferenceAdapter)value.delegate;
    }
    LiteRtInferenceAdapter.NoteRequest noteRequest(CurrentTask task,String originalInstruction,
            String expectedTitle,String expectedContent)throws Exception{
        if(task==null)throw new IllegalArgumentException("original task required");
        return requireLiteRtTypedProposal(task.taskId).noteRequest(task,originalInstruction,expectedTitle,expectedContent);
    }
    Handle proposeNote(LiteRtInferenceAdapter.NoteRequest request,long timeout,
            LiteRtInferenceAdapter.NoteProposalCallback callback)throws Exception{
        if(request==null)throw new IllegalArgumentException("original note request required");
        return requireLiteRtTypedProposal(request.originalTask.taskId).proposeNote(request,timeout,callback);
    }
    LiteRtInferenceAdapter.SearchRequest searchRequest(CurrentTask task,String originalInstruction)throws Exception{
        if(task==null)throw new IllegalArgumentException("original task required");
        return requireLiteRtTypedProposal(task.taskId).searchRequest(task,originalInstruction);
    }
    Handle proposeSearch(LiteRtInferenceAdapter.SearchRequest request,long timeout,
            LiteRtInferenceAdapter.SearchProposalCallback callback)throws Exception{
        if(request==null)throw new IllegalArgumentException("original search request required");
        return requireLiteRtTypedProposal(request.originalTask.taskId).proposeSearch(request,timeout,callback);
    }
    @Override public void cancelTask(){
        Binding value=binding;if(value!=null)value.delegate.cancelTask();
    }
    @Override public TaskCleanup endTask(){
        Binding value=binding;
        return value==null?TaskCleanup.noWorker():endTask(value.taskId);
    }
    @Override public TaskCleanup endTask(String expectedTaskId){
        TaskCleanup.requireTaskId(expectedTaskId);
        final Binding value;
        synchronized(this){
            value=binding;
            if(value==null)return TaskCleanup.noWorker(expectedTaskId);
            if(!value.taskId.equals(expectedTaskId)||value.ending)
                throw new IllegalStateException("runtime adapter cleanup belongs to another or ending task");
            value.ending=true;
        }
        try{
            TaskCleanup proof=TaskCleanup.requireTask(expectedTaskId,value.delegate.endTask(expectedTaskId));
            synchronized(this){
                if(binding!=value)throw new IllegalStateException("task runtime binding changed during cleanup");
                if(proof.cleanupKnown)binding=null;
            }
            return proof;
        }finally{
            synchronized(this){value.ending=false;}
        }
    }
    private synchronized Binding current(){
        Binding value=binding;
        if(value==null||value.ending||engine.runtimeGeneration()!=value.runtime)
            throw new IllegalStateException("no current task owns the captured runtime generation");
        return value;
    }
    /** Exact prepared delegate identity, never recreated from a serialized receipt. */
    final class MobiNoteModelBinding {
        private final Binding original;
        private final CurrentTask originalTask;
        private MobiNoteModelBinding(Binding original,CurrentTask task){this.original=original;originalTask=task;}
        Mobi0510InferenceAdapter requireCurrent(CurrentTask task,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                Binding value=current();
                if(value!=original||task!=originalTask||!value.taskId.equals(task.taskId)
                        ||value.runtime.configuration()!=config||!GeneralAppMobiNoteProposal.configured(config)
                        ||!(value.delegate instanceof Mobi0510InferenceAdapter))
                    throw new IllegalStateException("Mini note runtime binding changed");
                Mobi0510InferenceAdapter delegate=(Mobi0510InferenceAdapter)value.delegate;
                delegate.requireNoteTask(task);return delegate;
            }
        }
        Handle generate(CurrentTask task,LocalRuntimeConfig config,String prompt,String system,CurrentObservation observation,
                DecisionGrammar grammar,int maximum,long timeout,Mobi0510InferenceAdapter.NoteCallback callback)throws Exception{
            return requireCurrent(task,config).generateNoteBound(task,prompt,system,observation,grammar,maximum,timeout,callback);
        }
    }
    synchronized MobiNoteModelBinding bindMobiNoteModel(CurrentTask task,LocalRuntimeConfig config)throws Exception{
        Binding value=current();
        if(task==null||!value.taskId.equals(task.taskId)||value.runtime.configuration()!=config
                ||!GeneralAppMobiNoteProposal.configured(config)||!(value.delegate instanceof Mobi0510InferenceAdapter))
            throw new IllegalStateException("original prepared Mini note task required");
        ((Mobi0510InferenceAdapter)value.delegate).requireNoteTask(task);
        return new MobiNoteModelBinding(value,task);
    }

    /** Exact prepared delegate identity, never recreated from a serialized receipt. */
    final class Mini5NoteModelBinding {
        private final Binding original;
        private final CurrentTask originalTask;
        private Mini5NoteModelBinding(Binding original,CurrentTask task){this.original=original;originalTask=task;}
        Mini5MoeInferenceAdapter requireCurrent(CurrentTask task,LocalRuntimeConfig config)throws Exception{
            synchronized(RuntimeInferenceAdapter.this){
                Binding value=current();
                if(value!=original||task!=originalTask||!value.taskId.equals(task.taskId)
                        ||value.runtime.configuration()!=config||!GeneralAppMini5NoteProposal.configured(config)
                        ||!(value.delegate instanceof Mini5MoeInferenceAdapter))
                    throw new IllegalStateException("Mini note runtime binding changed");
                Mini5MoeInferenceAdapter delegate=(Mini5MoeInferenceAdapter)value.delegate;
                delegate.requireNoteTask(task);return delegate;
            }
        }
        Handle generate(CurrentTask task,LocalRuntimeConfig config,String prompt,String system,CurrentObservation observation,
                DecisionGrammar grammar,int maximum,long timeout,Mini5MoeInferenceAdapter.NoteCallback callback)throws Exception{
            return requireCurrent(task,config).generateNoteBound(task,prompt,system,observation,grammar,maximum,timeout,callback);
        }
    }
    synchronized Mini5NoteModelBinding bindMini5NoteModel(CurrentTask task,LocalRuntimeConfig config)throws Exception{
        Binding value=current();
        if(task==null||!value.taskId.equals(task.taskId)||value.runtime.configuration()!=config
                ||!GeneralAppMini5NoteProposal.configured(config)||!(value.delegate instanceof Mini5MoeInferenceAdapter))
            throw new IllegalStateException("original prepared Mini note task required");
        ((Mini5MoeInferenceAdapter)value.delegate).requireNoteTask(task);
        return new Mini5NoteModelBinding(value,task);
    }

    @Override public Handle prepareTask(CurrentTask task,long deadline,PreparationCallback callback){
        Binding value=current();
        if(task==null||!value.taskId.equals(task.taskId)||!(value.runtime.configuration().profile.mobi047()||value.runtime.configuration().profile.mini5Moe()||value.runtime.configuration().profile.qwen4CompactV2()||value.runtime.configuration().profile.litert021())
                ||!value.delegate.requiresObservedBinding()||value.delegate.acceptsObservedImage()
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalArgumentException("preparation belongs to another or unsupported task");
        return value.delegate.prepareTask(task,deadline,callback);
    }
    @Override public synchronized void recordAcceptedEffect(String taskId,String modelRunId,byte[] originalEffect)throws Exception{
        Binding value=current();TaskCleanup.requireTaskId(taskId);TaskCleanup.requireTaskId(modelRunId);
        if(!value.taskId.equals(taskId)||!value.runtime.configuration().profile.qwen4CompactV2()
                ||originalEffect==null||originalEffect.length==0||originalEffect.length>65536
                ||!value.delegate.requiresObservedBinding()||value.delegate.acceptsObservedImage()
                ||!value.delegate.modelOutputDispatchAllowed())
            throw new IllegalArgumentException("accepted effect belongs to another or unsupported task");
        value.delegate.recordAcceptedEffect(taskId,modelRunId,originalEffect.clone());
        if(current()!=value)throw new IllegalStateException("runtime changed while recording the accepted effect");
    }
    @Override public Handle generate(String prompt,String system,File image,DecisionGrammar grammar,
            int maximum,long timeout,Callback callback){
        Binding value=current();
        return value.delegate.generate(prompt,system,image,grammar,maximum,timeout,callback);
    }
    @Override public Handle generateObserved(String prompt,String system,CurrentFrame frame,DecisionGrammar grammar,
            int maximum,long timeout,Callback callback){
        Binding value=current();
        if(frame!=null&&!value.taskId.equals(frame.taskId))
            throw new IllegalArgumentException("current frame belongs to a different task");
        return value.delegate.generateObserved(prompt,system,frame,grammar,maximum,timeout,callback);
    }
    @Override public Handle generateBound(String prompt,String system,CurrentObservation observation,DecisionGrammar grammar,
            int maximum,long timeout,Callback callback){
        Binding value=current();
        if(observation==null||!value.taskId.equals(observation.taskId))
            throw new IllegalArgumentException("bound observation belongs to a different task");
        return value.delegate.generateBound(prompt,system,observation,grammar,maximum,timeout,callback);
    }
}
