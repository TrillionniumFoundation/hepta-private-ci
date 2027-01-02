package org.trillionnium.hepta.local;

import android.app.AlertDialog;
import android.content.DialogInterface;
import android.os.Looper;
import java.util.concurrent.atomic.AtomicBoolean;

/** Ordinary App UI; delegates to the existing idle-checked settings transaction. */
final class HcsnNpuBackendPicker {
    private HcsnNpuBackendPicker(){}
    static ModelProfile profile(int index){
        if(index==0)return ModelProfile.HCSN_RAZR_EDIT1;
        if(index==1)return ModelProfile.HCSN_RAZR_EDIT1_NPU;
        throw new IllegalArgumentException("请选择内置 GPU 或 NPU 配置");
    }
    static String compute(int index){return profile(index)==ModelProfile.HCSN_RAZR_EDIT1_NPU?"npu":"gpu";}
    static AlertDialog.Builder addChoices(AlertDialog.Builder builder,CharSequence originalLabel,
            DialogInterface.OnClickListener originalTransaction){
        if(builder==null||originalTransaction==null||originalLabel==null||!"保存 HCSN 配置".contentEquals(originalLabel)
                ||Looper.myLooper()!=Looper.getMainLooper())
            throw new IllegalStateException("原模型设置界面不可用");
        AtomicBoolean selected=new AtomicBoolean();
        return builder.setTitle("选择本机推理后端").setMessage((CharSequence)null)
                .setItems(new CharSequence[]{"GPU · 默认后端","NPU · 备忘录"},(dialog,index)->{
                    profile(index);
                    if(!selected.compareAndSet(false,true))throw new IllegalStateException("本次配置选择已结束");
                    if(index==0){originalTransaction.onClick(dialog,0);return;}
                    AtomicBoolean confirmed=new AtomicBoolean();
                    new AlertDialog.Builder(builder.getContext()).setTitle("启用本机 NPU")
                            .setMessage("NPU 当前支持备忘录任务。取消任务后，会等待正在进行的运算结束再清理。保存配置不会启动任务。")
                            .setNegativeButton("取消",null).setPositiveButton("保存 NPU 配置",(confirmation,button)->{
                                if(button!=DialogInterface.BUTTON_POSITIVE||!confirmed.compareAndSet(false,true))
                                    throw new IllegalStateException("本次 NPU 配置确认已结束");
                                originalTransaction.onClick(confirmation,1);
                            }).show();
                });
    }
}
