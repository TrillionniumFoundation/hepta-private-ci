# Indexed152 R2：真实原生索引路由与模型组合验收

## 结论与身份

唯一新运行 **53173533283 / job 164660854732 / attempt 1**，绑定 commit `21ecb6eff887aa0091902bf52ab273bdabc69cf6`，已正常完成。原 `COMBINATION_RESULT.json` 为 **424,993 B / 623e0661f1abfc4c348e7829526caf3ebf39d95fd72c90f1084ed14cb6cb0f2e**，状态 `completed_passed`。原八项科学门全部为真。没有 rerun、重新求解、重新取整、训练或重新注册/构建/采纳 HIA 程序。

这次实际闭合的是：固定 12 Cell 候选和 generation 2，真实 hidden → 已封存 HIA ELF 的 0…12 索引 → 同一个 Pythia 完整 50304×128 head → 持久 Session 原始输出 → 完整 76 参数身份及恢复。它是一个 Linux Actions worker 上的有限组合验收，不是多运营商网络或效率比较。

## 原阈值与完整调用谱系

| 项目 | 实际保存记录 |
| --- | --- |
| 接口资格 | 8 组 / 9 API；4 返回 + 5 预期拒绝；无模型或 ELF |
| 模型前向 | 152 attempted = 152 returned；2032 返回位置 |
| 参数场 / 父反事实 | 88 field + 64 parent |
| 原生 HIA 路由 | 88 spawn / 88 返回；完整 query、6272 B body、sealed ELF、pending/done、parsed runner 输出绑定 |
| RPC | open 1 + probe 152 + close 1 = 154；无未回答请求 |
| Teacher | 12/12 target margin >= 1；路由索引 1…12 正确 |
| 保护 | 64/64 实际走 parent；每对 128 hidden 和全部 50304 logits 逐字相等 |
| 保护阈值 | 最大差为 0；原 <= 1/5000 和 argmax 相同门均通过 |
| 递归生成 | 四条各三步，真实 argmax 回填下一 prefix；完整序列含最后 EOS 均正确 |
| 恢复 | 所有返回 probe 的 76 参数状态及完整 head 恢复记录通过；Session 正常 close |
| 来源 | Actions 12 个 bound source、indexed 381 个 bound source、7 资产 before/after 全同 |

八项门包括完整工作量、teacher margin、四条递归 EOS、parent route、全词表字节相同、1/5000、argmax 和 restore76，均由已保存原件独立核对。保护不是只看三行，也没有在历史 outside mismatch 后提前退出。

## 历史参考差异仍保留

12 teacher 和 64 parent 的历史 hidden/logit hash 对比均不相等，这 76 项历史参考漂移仍原样记录。R2 的正面保护结论来自同一环境、同一过程的实际 parent→field 配对，而不是声称历史跨环境逐字门已恢复。此前 Native88 V5 与 indexed V1/R1 负面结果保持不变。

当前 64 点属于已经暴露的固定 development fixture，不是新的独立留出。有限 teacher/保护/递归成功不能证明全球知识保持、任意输入都安全或一般泛化。R2 没有修改已冻结权重、几何半径、阈值或输入。

## R2 磁盘扫描修复的实际范围

原目录总量门仍在。108 次调用使用 111 次完整扫描尝试，最终 108 次都取得完整遍历；观察到三次已枚举 `.pending-*` 子项在 stat 时消失，保留 errno 2、filename、调用/尝试序号及 traceback，然后各从零重新扫描成功。没有使用部分字节和旧快照放行。实际失败调用 0、重启 3，未触及每调用四次尝试及全局 32 条竞态上限。

扫描累计 CPU **13.958209634999996 s**、wall **31.448064670000463 s**，已包含在 owner 成本中。这是本次可观测竞态，不证明 R1 原 `FileNotFoundError` 的缺失 filename；R1 的唯一根因仍不能从未保存信息重建。R1 的未知业务请求也没有重放。

## 独立保存记录核查

接口原件 **2821 项**，完整模型原件 **8,044,975 项**检查通过。完整审计输出 **209,375 B / 6ec5b9d4aad84dd9e5b04b63ee979dd73af1b3e65c26ba0a40aa7711f2f27fb5**。审计只读取已保存 JSON、原 F32/safetensors 负载与身份，用整数单位重新量测目标 margin 和父配对差；模型、ELF、几何构造及 RNE 调用均为 0。

所有 154 request/response 与持久 pending/done、88 原生记录、152 raw forward、13 head 身份、parent 状态、源/资产/软件绑定均已核对。一次临时摘要读取误用 `margin` 键而触发 KeyError；实际字段是 `margin_units_2pow_minus149`，原件未改，正式完整审计此前已通过；该读取错误单独保留，不包装成科学失败或成功。

## 实际成本，不重复相加

| 范围 | CPU | wall / RSS |
| --- | ---: | --- |
| 七个自有子阶段合计（A/B/venv/install/pip_check/installed/model） | 78.44037700000001 s | 各阶段原 wait4 独立保留 |
| 其中 model 完整自有进程树 | 66.959556 s | 84.29905934 s 含收尾；最大记录 RSS 668516 KiB |
| 其中内层科学 child（已包含在上一行） | 52.190075 s | 最大 RSS 668516 KiB |
| Actions 外层 owner 截止最终序列化前 | user 5.18282 + sys 9.541055 s | wall 106.939623173 s；RSS 28452 KiB |
| 独立接口自有子树 | 0.140262 s | 原 receipt 保留 |

内层 child、内层 owner、扫描成本都不能再次加到 model 自有树 CPU。RSS 是各记录高水位的最大值，不是同时内存总和。setup-python、checkout、上传和 provider 货币成本没有完整 CPU/RSS 记录，保持未知。

固定 native runner 未提供独立 wait4 CPU/RSS 及原始 stdout/stderr 字节，仍为 null；保留的是 runner 原有 parsed report 与摘要、完整 query/body/ELF 绑定。全部 artifact 字节保全不补造 runner 从未产生的原日志。

## 全量保全

四个 GitHub 原 artifact 共 **41,304,975 B**，全长 SHA-256 与全部外层 CRC 均通过。模型内层 ZIP **40,195,346 B / ea68766605f2f85b1fb5a37fde22bcbefe991773e511d43b2507a97e4aafb37d**，含 **1900 个原成员**，全成员 CRC/SHA 已核；接口内层另含 8 个原成员。

公开 Git 使用完整原 ZIP 的连续 **不超过 512 KiB** 字节段和整件重组清单，并另外提供可读的总结果、请求/响应流、owner、供应日志、独立审计及所有成员索引。段不是重新压缩的 archive；按顺序拼接后必须得到原整件长度/SHA。私有下载配置和 signed URL 不纳公开树。Library 保存完整原 ZIP 与完整保全元数据。科学状态与原 raw 不因归档修改。
