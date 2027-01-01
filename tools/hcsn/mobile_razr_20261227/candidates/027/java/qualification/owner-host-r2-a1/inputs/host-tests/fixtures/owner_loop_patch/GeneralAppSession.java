package org.trillionnium.hepta.local;

/** HOST FIXTURE ONLY. Never an App source or packaging input. */
final class GeneralAppSession {
    static abstract class Operation implements Runnable {
        void stop(){}
        void beforeWorkerFailure(){}
    }
    static final class Run extends Operation { public void run(){} }
    private void finish(Operation operation,String message){}
    private void startWorker(Operation operation,String name){
        try{new Thread(operation,name).start();}
        catch(RuntimeException|Error failure){operation.stop();operation.beforeWorkerFailure();finish(operation,"所选应用任务工作线程未能开始。");throw failure;}
    }
    void startHostFixture(Operation original){startWorker(original,"host-patch-original-owner");}
}
