# 69 亿对等权规则的设备核对

[CPU 两种实现](MIX_MARGIN.md) · [运行回执](mix_margin_receipt.json) · [设备结果](mix_margin_device.json) · [复核脚本](mix_margin_audit.py)

HeptaRuntime 为请求 mix-margin-f6484b50-20261227-01 选择 Colab。提交前评估中 Kaggle 三个候选都返回 HTTP_ERROR，Colab 一个已占用、两个符合要求。本任务的 T4 正常完成，取回的预期产物 538 字节、摘要匹配、无缺项，运行停止，释放回执为 released。所用输入是先前已揭示的公开开发集边界对比量，沿用原先的压缩记录。任务程序、来源与原任务的关系在 [打包摘要](mix_margin_pack.json) 中核对。没有新站点或新月份。

设备端先从 10,833 对边界记录和 117,649 组系数生成逐站年三项汇总。该表逐字摘要与原 CPU 结果相同。按城市和两年期重新汇总后，将全部二十个整数坐标在设备上作块间外和，按三角区域保留 i≤j。**6,920,702,425 个无序对中有 97 对合格，32 行有可行伙伴。** 逐行计数及首位可行伙伴的整表摘要与 [CPU 逐坐标位集合](mix_margin_cpu.json) 和 [直接枚举](mix_margin_direct.json) 相同。设备自身记录 Tesla T4、PyTorch 2.14.1+cu130、CUDA 13.0、张量峰值 304,922,624 字节。同步计时的组合扫描为 7.6368 秒，含原汇总重建的计时代码共 8.9133 秒，未含调度、冷启动、输入解压及分配准备。

第一阶段禁用 TF32，沿用[原有精确整数范围](MARGIN_DEVICE.md)。二十维表先在 int64 累加，再检查绝对值小于 2²⁹。两项相加在 int32 内。逐行伙伴数小于 2³¹，总对数以 int64 统计。GPU 资格依据任务程序的设备检查及回执，不能独立认证物理硬件。

初版接收脚本在对照原任务的 positions 字段时失败，本次设备协议使用 n 和 unordered。修正后使用同一份回执及同一原始输出在两机核对，无二次云执行。只将最终核验脚本放入仓库。

~~~bash
python3 -B -S mix_margin_audit.py
# 重建冻结的设备任务需要原开发数据对应的本地打包文件
python3 -B -S mix_margin_pack.py "$PREVIOUS" "$UNUSED" | cmp - mix_margin_pack.json
~~~
