# Affine35 V2：最终清理期限的显式检查

状态：仅源码。V1 完整包与 ROOT 的 25 项通过、1 项必改审查均保留。本修订尚待 ROOT 独立差分复核，没有实际候选、参考或时钟故障调用。

## 唯一运行时修改

只修改 `science_repo/affine_floor_qualification_v1/q_clock.py` 的 `Clock.final_check`。每次最终检查读取一次 `monotonic_ns()`。已进入清理阶段时，若清理截止时间缺失，或当前时刻大于等于该截止时间，必须置 `cleanup_expired=True` 并抛出同一名义 `QualificationDeadline`。

随后保留原有科学到期标志、清理到期标志及科学绝对截止时间的拒绝条件。成功仍须同时满足原科学时间门和有效清理时间门。该修订不把清理宽限当作可新增科学调用的时间。

## 调用位置与第一异常

原 `q_entry.py` 逐字不改。它在完成原件前、输出前、输出 flush 后及 disarm 后调用最终检查；这些调用仍通过已有 `Failure.attempt` 保存第一异常及后续异常。显式清理比较在 SIGALRM 未送达或已解除后仍生效。

`Clock.check`、`io_check`、`start_cleanup`、`alarm`、`disarm` 均逐字不改。已经关闭的科学阶段不能重新进入。早先失败的 JSON 回执或打印文字不成为成功依据；未来仍须权威退出码为零且原件完整。

## 纸面分支核对

以下仅是作者对新增分支的源级核对，不是新增固定案例或已执行测试：

1. `closed=True` 且截止时间为 `None`：清理标志置真并拒绝。
2. `closed=True` 且当前时刻恰等于或晚于清理截止：清理标志置真并拒绝。
3. `closed=True` 且尚未到清理截止：仍检查原科学截止和持久标志。
4. `closed=False`：新增清理分支不生效，原科学拒绝条件保留。
5. flush 或 disarm 后清理到期：不依赖信号送达，显式最终检查拒绝成功。
6. 已有第一失败：原 Failure 机制保留第一失败，新增最终期限失败仅按既有调用顺序处理。

原 F_R16 仍仅证明其预先到期输入的计划覆盖；没有冒称已执行晚到信号、flush 阻塞或清理异常注入。

## 固定范围与版本接线

35 个候选入口（28 direct、7 adapter）、12 返回、23 拒绝、35 独立记录及 12 个正例参考请求均不变。4727 attempts / 4725 completed、201 个封存前原件、244 正常 / 246 允许文件、32 MiB 总原件上界不变。300 秒科学阶段、15 秒清理、每候选 5 秒、独立检查器 45 秒仍按原合同解释。

V2 使用独立源根 `affine_floor_qualification_source_v2`。为保持其余 36 个运行模块逐字一致，包内入口命名空间仍为 `affine_floor_qualification_v1`，入口硬编码的清单名仍为 `SOURCE_FREEZE_V1.json`；清单本身使用新的 V2 内容和 SHA。不得把旧 V1 的清单 SHA 或旧源码通过标签绑定到本包。

新包完整内嵌原 V1 packet/map 和两份 ROOT 原审；它们用于历史取证，不是新执行结果。所有科学核心、继承依赖、fixtures、独立参考和固定数值门逐字不变。完整宿主费用和物理校准仍为 null，执行权限仍为 DENY_ALL。

本次只创建不可变源码对象及元数据；不修改 Git ref，不创建 RUN，不执行 AST、导入、fixture、候选、参考、信号或 provider。
