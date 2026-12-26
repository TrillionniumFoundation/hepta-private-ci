# HCSNC002 独立 NumPy 比较器合同

源码阶段仅做 AST/compile 静态检查；完整发布后才允许首次运行。固定原科学 ref 为47f47a91152ccacad4de113a776370326c1e2c13。不得根据已经收到的原生输出修改四个合成观察、0.37/0.73变元、72项矩阵或1e-10 scaled容差。

比较器直接调用原 `all_boundary_inference.infer_controlled/infer_static`，不新写状态转移或actor。临时 observation wrappers 对原 initial/step/actor/head各转发一次，只复制返回字与计数；结束时原函数恢复。只沿选中路径lazy执行，不构建反事实全树。完整400终态、每个decision前400态、actor15输入/logits/probability、42头、token law、连续image、每cell累计event与mass error逐项比较。路由、费用、调用数、token与u8精确比较。

源和依赖先核对原 manifest/hash。`admitted_model`重用已冻结exporter的**原件归档准入**，但独立将原120/240 NPZ读取为NumPy参数，逐字验证整个HCSNO002/HCSNC002 envelope；数值参考不使用exporter或Rust输出计算期待值。Adam不更新，benchmark/confirmation/labels/target均不读取。

identity包括原完整checkpoint/前驱/规范run identity/模型/control/input/request摘要。initial encoder摘要直接由原48个adapter字及2352个零字生成。每个观察的mode0原生root state按原域前缀重算initial state摘要，其余8模式必须一致；root state本身仍与独立NumPy全态比较，不以摘要代替数值资格。

每个case先保留原request及原生stdout；再保存比较记录、NumPy数组、实际PNG。PNG由独立Pillow将**原生u8**编码成L/8×8并重新解码核对；原生probe本身只输出u8，不能把它描述成原生PNG encoder。依赖为既有NumPy/Pillow/stdlib，不新增科学模型或媒体库。

报告每个实际使用的控制变元及token变元到两边CDF边界的最小margin、两边CDF差；generation2没有第三个控制变元。固定动作不同必须保留失败，不能换变元。F64规约/exp路径存在ULP差异，此资格不证明对任意贴阈值uniform逐字同路。数值失败会在完整原件中留下，不放宽容差。

## 入口

MODELS.json是固定的两行数组，顺序cold、warm，字段严格为`panel,export,run,previous_run,native_results`。每行绑定该panel的joint/seed17、segment2/segment1；export目录含已有envelopes/manifest/requests，native_results含`case00_mode00.json`至`case03_mode08.json`的原生stdout。其他模型不准入。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 compare_all_boundary_control.py --study ORIGINAL_ALL8_SOURCE --models MODELS.json --output NEW_CREATE_ONLY_DIRECTORY
```

总计72次原NumPy lazy forward，无新训练/选模。结果qualification.json保存成功或失败、完整前缀、源hash、计时与环境。全部72项比较通过才返回exit0；数值不一致返回exit1。FILE_MANIFEST绑定原件；外部执行回执仍需另存实际进程退出及native原始执行来源。
