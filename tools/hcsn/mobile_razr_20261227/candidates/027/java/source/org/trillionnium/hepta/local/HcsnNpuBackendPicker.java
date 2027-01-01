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
        if(index==2)return ModelProfile.HCSN_LEASED_PHONE;
        if(index==3)return ModelProfile.HCSN_LEASED_PHONE_HTP;
        throw new IllegalArgumentException("请选择内置 GPU、NPU 或 316 备忘录配置");
    }
    static String compute(int index){
        ModelProfile selected=profile(index);
        return selected==ModelProfile.HCSN_RAZR_EDIT1_NPU||selected==ModelProfile.HCSN_LEASED_PHONE_HTP?"npu":"gpu";
    }
    static AlertDialog.Builder addChoices(AlertDialog.Builder builder,CharSequence originalLabel,
            DialogInterface.OnClickListener originalTransaction){
        if(builder==null||originalTransaction==null||originalLabel==null||!"保存 HCSN 配置".contentEquals(originalLabel)
                ||Looper.myLooper()!=Looper.getMainLooper())
            throw new IllegalStateException("原模型设置界面不可用");
        AtomicBoolean selected=new AtomicBoolean();
        return builder.setTitle("选择本机推理后端").setMessage((CharSequence)null)
                .setItems(new CharSequence[]{"GPU · 默认后端","NPU · 备忘录","GPU · 316 连续状态 · 备忘录验证","NPU · 316 连续状态 · 备忘录验证"},(dialog,index)->{
                    profile(index);
                    if(!selected.compareAndSet(false,true))throw new IllegalStateException("本次配置选择已结束");
                    if(index==0){originalTransaction.onClick(dialog,0);return;}
                    AtomicBoolean confirmed=new AtomicBoolean();
                    final boolean leased=index==2||index==3,htp=index==3;
                    new AlertDialog.Builder(builder.getContext()).setTitle(leased?"启用本机 316 连续状态":"启用本机 NPU")
                            .setMessage(htp?"此验证配置仅支持 NotallyX 工作资料备忘录。启动时核验内置 NPU 产物与原任务期限；取消后等待运算回收。保存配置不会启动任务。":leased?"此验证配置仅支持 NotallyX 备忘录。Adreno 执行 F32 稠密层，CPU StrictMath 更新 316 个 F64 状态值。保存配置不会启动任务；任务启动时核验本机 GPU 和 HIA。":"NPU 当前支持备忘录任务。取消任务后，会等待正在进行的运算结束再清理。保存配置不会启动任务。")
                            .setNegativeButton("取消",null).setPositiveButton(leased?"保存 316 配置":"保存 NPU 配置",(confirmation,button)->{
                                if(button!=DialogInterface.BUTTON_POSITIVE||!confirmed.compareAndSet(false,true))
                                    throw new IllegalStateException("本次 NPU 配置确认已结束");
                                originalTransaction.onClick(confirmation,index);
                            }).show();
                });
    }
}
