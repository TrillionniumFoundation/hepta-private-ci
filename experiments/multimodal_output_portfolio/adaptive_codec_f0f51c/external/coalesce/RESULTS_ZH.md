# 逐路径复核相同内容的交付

[原推导和适用条件](THEOREM_ZH.md)限定于本次声明合同。用相同模型、授权、购买规则、估值和终止规则，在 CREMA-D 上重放全部五种策略，在 RAVDESS 上重放原先已由会话逐个封存的反馈策略。保持两份原证据的轨迹摘要。表中变化来自交付前改用相同的原稿，全部发生在文字头。用相同修正处理根承诺和反馈。

|语料与决策|请求|减少修订|改善人数|原 CE|修正 CE|
|---|---:|---:|---:|---:|---:|
|CREMA-D 立即交付|1,392|0|0/28|0.59345266|0.59345266|
|CREMA-D 固定 IV|1,392|0|0/28|0.58388328|0.58388328|
|CREMA-D 验证选出的固定策略|1,392|0|0/28|0.59345266|0.59345266|
|CREMA-D 根承诺|1,392|26|14/28|0.59352730|0.59370680|
|CREMA-D 反馈|1,392|6|4/28|0.59403043|0.59408264|
|RAVDESS 反馈|2,880|4|1/8|0.44734321|0.44735218|

[检查记录](compare_v1.json)合计 9,840 次独立会话执行。实际输出回读 39,360 份，按模型、语料和策略分成 18 份顺序摘要，逐一对上[CREMA-D 原记录](../transfer_v1.json)和[RAVDESS 原记录](../../content/shared/ndu_rebuild_v1.json)。观察采购次数保持 5,518，稠密乘加保持 1,174,651,776，费用从 33,026 格降到 32,990 格。执行 11,008 次 HIA 逐项判断及 25,198 次原账本检查，含对修正后的最终包重验。宿主还额外执行了内容量化和比较。没有真实服务的全费用加速证据。

修正后 CREMA-D 反馈相对根承诺的 CE 差从 +0.00050313 缩小为 +0.00037584。对反馈而言，若额外开销按所有请求每次固定计入，在本样本每次开销达到 0.00005221 效用单位即耗尽节省。在 RAVDESS 上相应数值只有 0.00000896。这是事后检查，保留[先前正式结果](../RESULTS_ZH.md)与不采用结论。实际预算紧张时可先检查解析成本很低的文字编号，仍然要把比较成本记入系统开销。

## 本地复核

在本目录执行，使用同一私有数据和两组原始构建。HIA 指向原编译器目录。STUDY 是 CREMA-D 训练目录，PRIVATE 是 RAVDESS 工作目录，BUILD 包含两次原实验共同使用的 session-owner 与 settle-v1.so。回放器以已签入的机器码摘要校验新映像，构建不一致时停止。

```sh
export PYTHONPATH=".:..:../../content:../../content/shared:../../speech:../..:$HIA:$PYTHONPATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 qualify_canonical.py "$STUDY/canonical" "$STUDY/abi.json"
python3 -m unittest test_coalesce
python3 compare.py "$STUDY" "$PRIVATE" "$BUILD" "$STUDY/canonical/canonical.so" "$STUDY/comparison.json"
```
