# Colab 控制入口：剩余六项原测试全部通过

本次在实际控制主机 rog 的既有 Python 3.14.4 解释器上，执行了已冻结的两个子进程、每组三项原测试。六项全部有真实 STARTED 和 COMPLETED/OK 原件；两个子进程均 exit 0，无超时、无重试。旧两项、旧十五项和旧七项均未重跑。

这闭合的是新 stage-inspect 控制入口的剩余离线功能资格。尚未安装生产版本，尚未执行 live stage-inspect，也没有更改或重投两个原科学任务。

## 实际终态与成本

- 原 durable job：`1a29460dc3f-d253-168`；normal h 终态 succeeded、exit 0、timed_out false，stdout/stderr 全量保留且已确认 durable。
- 两子进程合计 CPU：`0.251945 s`；合计 Popen 墙钟：`0.34055180801078677 s`。
- 控制器在设限后的 CPU：`0.008070179 s`。这一计时不包括最早的解释器初始化，不能当作所有基础设施的总成本。
- 每个子进程实际 CPU soft/hard 仍为 5/6 s，AS 256 MiB，FSIZE 4 MiB，NOFILE 64，CORE 0，单核、nice 15；15 s 墙钟预算未增加。
- 实际解释器完整 SHA：`52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`，与既有注册解释器一致。
- 原汇总回执：`2945 B`，SHA `e6743da4e034fbf2f05f734731efe44856a525ce96b008d0ead1a480c5b45acd`。

## 六项逐项结果

| 组 | 原测试方法 | 本次结果 | 原先状态 |
|---|---|---|---|
| group_a | `test_actual_manage_main_uses_real_profile_contract_and_readonly_sqlite` | OK | STARTED_UNKNOWN |
| group_a | `test_provision_account_mismatch_blocks_before_provider` | OK | NOT_STARTED |
| group_a | `test_real_private_contract_requires_original_attestation_artifacts` | OK | NOT_STARTED |
| group_b | `test_schema2_candidate_and_complete_fixture_release_route_correctly` | OK | NOT_STARTED |
| group_b | `test_schema2_changed_source_and_binding_are_still_rejected` | OK | NOT_STARTED |
| group_b | `test_unavailable_provider_preserves_original_unknown_without_remote_reads` | OK | NOT_STARTED |

原 `test_full_entry.py` 仍为 25,466 B / SHA `78b142b43900ff982effa4f213f820ae9b7a84aa59e7c5ffc5a9f593051bd0d7`。六个测试正文与断言没有变化。每组仅创建一个新隔离 fixture；三处明确可变叶子在各方法前恢复，并在结束后核对完整初始基线。

## 完整原件保全与独立复核

已通过正常 h 只读接口收齐远端 execution 的 **100 个普通文件，共 1,121,613 字节**，包括两组各三对开始/完成记录、原两流、实际 profile、setup/final baseline、两个完整隔离 fixture、两份 SQLite 和两份惰性输入 ZIP。每个读取结果的完整字节数和 SHA 均已独立核对；二进制文件使用完整单块原字节，未用稀疏文件大小或推测内容代替。

本地数据复核器只重建和比较已读取的字节，没有导入测试模块或执行测试正文。它确认：六项一一对应原冻结清单、全部 OK、零跳过/错误；两组源 pins 与冻结索引相同；46 份 fixture 中的生产源码逐字等于原已审源；controller stdout 的 JSON 与远端原汇总回执一致。完整审阅源码、源搬运原回执、运行原工具回执和所有测试原件均包含在同一保全包中。

## 对旧失败的处理

旧八项运行继续保留为“两项明确成功、第三项已开始但无终态、其余未开始”；旧 remaining-six 运行继续保留 A 在 profile/setup/case 前超时、B 未启动；旧 bootstrap 诊断最终 exit 继续为 unknown。后者已恢复的四个原 /proc 样本确有 runnable wait 和 reclaim_throttle，不能据此把更早两次超时的原因简单归结为同一项。

本次在另一执行场地、实际 Python 3.14.4 下以原子进程预算顺利通过，证明当前场地能完成该有限续验；它不单独证明旧失败的具体系统原因。累计八项覆盖包含此前 Python 3.12 的两项与本次 Python 3.14 的六项，不能声称完整八项、十五项或七项都在 Python 3.14 重跑过。

## 下一步安装边界

现在可依据这些真实原件冻结功能资格，审阅 create-only 的新 control closure 准备程序。该程序应使用原 dispatcher 的完整校验器，创建十四份新源并保持科学 job_registry 不变；注册仍使用 normal h binary_write 的 fresh expected_version 原生比较发布。安装、注册、注册后只读原任务 stage-inspect 都是后续明确步骤，本包没有宣称它们已经完成。
