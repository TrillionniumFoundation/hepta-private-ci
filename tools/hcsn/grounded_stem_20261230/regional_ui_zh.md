# Calc 实读的六个目标在 Android 界面跨进程恢复

在[已冻结的脚本](regional_mobile_zh.md)上运行。使用[延迟后的 26 行记录](regional_zh.md)生成的同一个库存计划。接入桌面重新从固定官方来源准备依赖，35 个文件均通过摘要及大小检查，两个 AAR 的提取内容也通过核验。随后只用离线 JVM。输入按紧凑 JSON 不带换行传递，直接取自 Calc 重开后读取的六行。桌面、Android 文件端、JVM、独立核验器的计划摘要相同。

第一进程按六种不同顺序布局，按地区名称定位序号 4、2、0、5、3、1，逐次执行输入和 Save。第二个进程重开已保存的六份样例，复核六行数值与按钮，执行 Undo，关闭后再次打开。两个 JUnit 进程均正常退出。18 次 Activity 建立、24 个视图状态、6 次保存、6 次撤销。六份文件的内容摘要与各自初始版本完全相同。临时资料已清除。独立核验程序在接入桌面和本地各执行一次，通过并拒绝 10 类收据变异。[完整的 24 份视图与文件摘要](regional_ui.json)仅含合成测试数据。

范围为 Android 14 Robolectric。每份独立样例只修改一行。六份样例未在同一应用实例累积为总量 860 的单笔事务。此处的定位和操作由确定性驱动完成，未测开放界面下模型自主定位、实体手机输入、掉电恢复或第三方确认。另一个 SDK 37 x86_64 的文件任务不计入此处的按钮测试。

```sh
sha256sum -c regional_ui.sha256
node regional_check.cjs
node regional_ui_check.cjs
python3 -IB regional_mobile_verify.py regional_request.json regional_ui.json | cmp - regional_ui_verify.json
# 复跑需要新的临时依赖目录和可用的 Java 21，路径遵循 regional_mobile_zh.md
python3 -IB mobile_next_runtime.py fetch "$DEPS"
python3 -IB regional_mobile.py "$DEPS" < regional_request.json > "$OUT/ui.json"
python3 -IB regional_mobile_verify.py regional_request.json "$OUT/ui.json"
```
