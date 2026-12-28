# Direct-quarter 应用 V1：原始环境拒绝与收档

## 实际结论

原 SDK 请求 `cell-fcf2-mem-direct-quarter-qualification-v1` 已执行一次并终止，provider 结论 **failed**，科学资格 **未通过**。宿主 h 的 exit 0 表示 SDK 成功取回状态，不代表云端应用通过。外层源为 `d551872422b4e766f01e6e9c50937651bef4877600cc12b5b1bdf670691b4daa`，正常计划 digest `6fa52b0504da5c508d2f5ea2acbdf3424ecb7cf3d43b77e3785e828b4aa79aa5`；预注册见提交 [a82a8df2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a82a8df24ecdf47c22ee91b9f1b0dc8882755fa4)。之前实际构建、ELF 和 4,496 B 原生增量栈审查见 [3b09f89c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3b09f89cc4d662baf47d8d6c0f13b8d4583805bd)，不因本次环境拒绝重写。

## 拒绝位置

原 `TOOL_OBSERVATION.json` 仅记录到环境键 `PYTHONPATH`；未记录其值。FSIZE=4 MiB、CORE=0、AS=16 GiB、CPU soft/hard=550/560 s、STACK soft=8 MiB、单核 affinity 和 nice=15 均符合原计划。外层源第 250 行的 `not overrides` 条件在输入包展开及 qualification 子进程启动前失败。

原报告明确 `qualification_parent_launch_attempted=false`，声明 application interval=[0,0]；原始归档只有 TOOL_OBSERVATION 与 WRAPPER_RESULT_BEFORE_ARCHIVE 两件、3,269 B。独立收档器因归档没有展开的 candidate 源，保守字段为 [0,null]，不凭缺少 BEGIN 自动推出零调用。root 对固定执行源、失败控制流与 SDK code identity 的联合审阅支持“在候选/原生应用启动前拒绝”；这不是数值测试失败，也不是 33+6 资格完成。

`source_guard_after=false` 在此表示尚未进入候选展开与事后守卫阶段，并非发现源被篡改。SDK 输入证明的两个私有原件在 child 前后逐字一致。

## 原件及资源闭合

实际 execute h 为 `1a2a71216d8-d253-19b9d`；adapter 为 `fbc9f271-ea35-414c-9678-eb59f55679ae`，原提交次数 1。唯一 SDK collect h 为 `1a2a719fb6a-d253-19c8e`。13 件声明产物与原 execute manifest 的大小、SHA256 全部一致，完整日志 retained。SDK 记录 release confirmed at **2026-12-24T08:10:42.643189Z**，release receipt 为 released；没有重派 execute。

八片按 000–007 拼接得到原 gzip 1,740 B，SHA256 `4d6888cac4f59307de6db49ee92b5843f896a89404db61faed8e9bcdb211367f`。归档中的两个原文件也以未改写文本附存。

只读收档 h `1a2a71bbabe-d253-19cbc` 实际 exit 0，13 件与全部解包字节前后复核一致。其 PASS_RETAINED_BYTES_ONLY 只表示原件保存/链接检查通过；qualification_status 仍为 FAILED_OR_UNCONFIRMED_ORIGINAL_QUALIFICATION。收档没有运行 candidate、ELF、checker、oracle 或模型。

## 成本与后续修复

原 wrapper 在归档前 wall 37,660,629 ns，含归档 wall 86,936,351 ns；同一前缀的 CPU 为 30,506,662 / 37,448,663 ns。子进程 CPU 0.001125 s；wrapper 与单子进程 RSS 峰分别 115,982,336 / 26,476,544 B。这些是不同观测点与单进程峰，不能相加冒充完整同时进程树峰或完整云端成本。只读收档在末次报告写入前 52,766,127 ns，另计。

下一修订先核实原 SDK 实际 Python argv 和隔离标志，再对被 `-I` 忽略的环境键给出精确检查；继续拒绝动态装载器覆盖，不删除原证据，不扩大原 33 native / 6 host 范围，不改源算法、ELF、限额或原失败记录。任何新执行使用新的请求与源身份。此提交不声称修复后的资格已通过。
