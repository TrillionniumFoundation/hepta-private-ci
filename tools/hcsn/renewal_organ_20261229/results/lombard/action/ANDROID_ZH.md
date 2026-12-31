# 选色面板在 Android 上的四阶段回读

[本地 AWT 测试](ACTION_PANEL_ZH.md)之后，在独立 Android 运行环境复核同一组合成消息。API 37，Droidloom x86_64，专用测试应用，声明权限 0。通过独立安装包摘要、顺序摘要、媒体包摘要和宿主评分键核对，完成后验证应用已卸载。构建时的临时名称和签名、APK、盲序及原始收据不发布。[聚合结果](android_report.json)含 4 阶段各自的 SQLite 内容摘要和计数。内层 SHA256SUMS 只覆盖先前 20 个源文件与本地回归，整个目录另由实验根清单覆盖。

|阶段|窗口读取|应用内触摸|结果|
|---|---:|---:|---|
|写入|84|56|4 条五词记录落库，4 次遮挡时停止，4 次错误保存拒绝，4 次忽略触摸后重试|
|事务中断|12|4|4 次实际更新后回滚，数据库与首阶段相同|
|撤回|20|8|4 次成功，另 4 次重复撤回被拒|
|重开|8|0|空槽状态与撤回阶段相同|

每阶段重读 8 条消息，其中 2 条跨模态不一致，另 2 条与预置顺序不符。4 条拒绝消息共核 16 次，不是 16 条独立负样本。124 次 PixelCopy 窗口读取中有 68 次用于重新定位，68 次触摸后均变化布局。触摸通过本应用的 dispatchTouchEvent 分发，未调用系统全局输入。验证范围仅限虚拟设备上的自有界面，未测试物理手机、第三方应用、断电恢复或自然语音触发的端到端操作。语义相同的错误输出仍可能通过一致性检查。

在 [构建步骤](ACTION_PANEL_ZH.md) 完成后，在唯一已授权的空闲测试模拟器上使用以下两步替换原来的最后一条评分命令。工作目录中需要保留临时的 blind.json。action_probe.py 要求 API、硬件、包名模式、安装前缺席及已安装 APK 摘要符合预期。

~~~sh
python3 -I -B action_probe.py app.apk signed.json > runtime.json
python3 -I -B -c 'import json; print(json.dumps(json.load(open("runtime.json"))["stages"]))' > stages.json
python3 -I -B action_score.py "$OUT/blind.json" stages.json
~~~
