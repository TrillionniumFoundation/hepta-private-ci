# Indexed152 V1R1：已知失败终态与完整保全

## 结论

唯一运行 **53167599817 / job 164642088492**（commit `aba2470d29fe5d0d096255e4510d46625f28a98b`）已明确失败并完成自有进程收尾。接口 8 组 / 9 API 和六个环境供应阶段通过；模型阶段已取得 **86 个完整 probe 响应、1148 个返回位置、49 次原生 HIA 路由返回**。完整 152 前向 / 88 原生调用验收没有完成，不能将部分成功改写为整项通过。

四类 GitHub artifact 共 **26,073,611 B** 已完整下载、逐件 SHA-256 校验，全部外层与内层 ZIP 成员 CRC/SHA 已保全。模型内层原 ZIP 为 **25,225,371 B / a3afdf1bd299c019dfd4e28bf2cce30af02469a828c4ce904e60423013ec22d9**，包含 1133 个成员。这里的“完整保全”是完整保存实际上传内容，不表示尚未完成的程序生成过结束记录。

## 已完成与未完成边界

| 项目 | 实际记录 |
| --- | --- |
| 接口 | 8 组、9 API，4 返回、5 预期拒绝，通过；无模型或 ELF |
| 供应 | A、B、venv、install、pip_check、installed 六阶段完成；44 对象、39 wheel 身份门通过 |
| 已返回模型 | 49 field + 37 parent = 86，三套 76 字段/恢复记录均完整 |
| 已返回原生路由 | 49 次，完整 pending/done 与 parsed report 绑定 |
| Teacher | 12 个已存原生目标 margin 均 >= 1，route 为 1…12 |
| 保护 | 已完成的 37 对 hidden 与全 50304 logits 逐字相同；严格 1/5000 门通过 |
| 递归 | 0 个完成的递归 forward，四条 EOS 尚未验证 |
| 未回答请求 | `indexed12-088-probe`，parent，18 个输入位置；有 request/pending，无 response/done |
| 结束记录 | 内层 OWNER_RESULT / COMBINATION_RESULT / source_after 缺失；不能重建 |

第 87 个 probe 的前向是否开始、是否返回、是否完成恢复均未知。外层两个进程已确定被收割，不消除该请求业务语义的未知性；原身份不得重放。新运行应使用新的独立 namespace，不能将它称作续跑旧 pending。

## 实际错误与候选解释

外层 model phase 原记录只有 `FileNotFoundError` 类型，没有 errno、filename、traceback。随后原 owning cleanup 经 PID、parent、starttime、pidfd 校验发送 SIGKILL，wait4 收到两项 exit -9，自有树为空、cleanup 无错误。监督观测窗口约 84.4623 秒；最后磁盘样本是 28,870 项、1,359,885,852 逻辑字节。该记录不支持“CPU/wall/空间上限耗尽”的说法。

完整静态追踪表明，原 `disk_usage` 会先枚举目录，再逐项 stat；已枚举文件在两者之间消失时，原函数会传播 ENOENT。被冻结的 ArtifactStore 使用 `.pending-` 临时文件并在原子提交后 unlink，允许这种合法竞态。Root 的单次真实临时文件控制已重现旧错误。与此同时，日志 stat/lstat、其他目录打开及路径解析也可能产生同类错误；原实际缺少诊断，不能断言具体消失文件或唯一根因。

R2 只准备这一可重现候选缺口的最小修复：每次最多四次从零开始的完整树扫描，仅同次已枚举子项 ENOENT 可重扫；根缺失、权限、其他 errno、deadline、字节/条目/类型门仍拒绝。失败部分和旧快照不能作为有效总量。根已唯一运行旧竞态 1 次加 R2 八组控制，全部符合预期；这不是新的模型结果，完整 152 仍需新的独立实证。

## 原件核查与成本

接口保存记录独立核查 **2821 项**通过。模型部分保存记录核查 **4,523,571 项**通过，覆盖完整 raw 引用、字节身份、86 个返回、49 个原生记录、三套 76 字段、12 个精确已存 F32 margin、37 个全词表对和唯一 pending 边界。这只是对已存数据的读取与比较，没有调用模型、原生 ELF、求解器、几何构造或 RNE。

首版保存记录审计在源映射摘要处停止，原因是审计器遗漏生产 canonical JSON 的末尾 LF。该审计失败、精确单行差分和修正后报告均保留；原实际源映射与数据未修改。

模型阶段 wait4 全自有树 CPU **66.274574 s**，wall 含 cleanup **84.46232570000001 s**，各进程记录 RSS 最大值 **667012 KiB**。七阶段全自有树 CPU 合计 **84.230698 s**；该合计已经包含模型及其子进程，不能再把内层成本加入。独立 native CPU/RSS 与原 native stdout/stderr 字节未由固定 runner 提供，仍为 null。RSS 最大值不是同时内存总和；provider/checkout/setup/upload 的未记录成本和货币成本也不补造。

## 保全路径与使用

`ACTUAL_RESULT_V1.json` 是可机读投影。四份原 ZIP、全 job log、完整 Requests/Responses、供应/outer/inner 原件、失败与修正审计、全部成员索引保留在交付包中。公开 Git 中的大 artifact 采用连续原字节分段，并给出完整重组长度/SHA；无需执行任何科学代码即可重组和解包。下载时的 signed URL 配置仅私有保存，不纳公开树。源与当前候选不因本报告修改。
