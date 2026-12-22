# 主分支功能与研究修复的实际组合验收

日期：2026-12-21（America/New_York）。本提交实际安装主分支的69个源码增量路径，其中42个新文件，并保留此前23634f7提交的26个恢复、Circuit和停止动作修复文件原字。

## 已验证的代码与功能

Mac arm64上，对同一冻结源码执行正常just test，按完整包名和用例名去重后，213个Rust用例的最后状态全部PASS。另有4项实际population CLI子进程测试通过。213不包含默认ignored的2个helper，也不把父测试调用的14个恢复子进程重复算作新用例。

覆盖Neuron population/metrics、Types cell_split、Infer-core feature/durable control、Automation taskflow/authorized effect/durable chain、Fleet lease、Intelligence prompt/native Circuit、Agentd恢复/native capture、Worker-host和Supervisor restart。完整命令、原始日志和逐项名称均封存；筛选排除的用例、未编译的平台分支没有计为通过。

首轮4个缺少真实Codex CLI的失败用例，各发生TRY 1/TRY 2两次Nextest自动尝试，共8次失败attempt，原日志保持。随后从同一源码构建真实Codex CLI（609,375,864B，SHA256 762ec9311e8fa744ac92b16f56f1ea564acc42b94231adb55313339eaea3071b），相关目标重跑后全部通过。二进制本体不放Git；编译制品的test=false、构建日志及使用前后身份留在包中。

required scoped just fix与just fmt均exit0；两条与本增量无关的旧样式建议恢复后，最终源码相对实际通过测试的源码净变化为0。没有在机械格式化后重复功能测试。

## Root独立核验

完整测试源码manifest为c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3。实际安装后，整个codex-rs的10,456项path/type/mode/blob以及6个辅助构建/测试入口逐项相同；codex子树为0040786aab89b22d17cdd5331437fe5abdd838ad。Root在当前研究分支父提交上独立应用patch、验证全部69路径与旧26路径不变，并以独立日志解析重建213个末次PASS记录。

Root首次只读解析器漏掉Nextest的TRY前缀，第二次修正因字符串生成错误未能解析Python；两个exit1记录保留。最终只读核验job 1a29b9c02be-d253-7578 exit0。这些是证据解析修正，没有重新运行模型、训练或功能测试。

## 证据入口

- [完整255文件封包](main-combination-delivery-v2.tar.gz)，3,509,445B，SHA256 71db3d1faed6504e671a07cba93d1d788e7ef5c95ac78170c3bf996bfbfa850c。
- [69个实际安装路径](paths-manifest.json)与[平台资格](qualification.json)。
- [逐项213用例台账](mac-functional-cases.json)与[Root安装核验](ROOT_INSTALLATION_CHECK.json)。
- [原独立索引核验](install-check.json)、[封包回执](delivery-receipt.json)、[Root核验源码](ROOT_VERIFIER.py)和[只读核验历史](ROOT_VERIFIER_ATTEMPTS.json)。

封包内的交付README记录打包时尚未推送的状态；本目录记录Root实际安装。V2仅改正原V1文档将codex总路径误写10457的问题；源码、patch和验收记录未变。

## 当前实现的边界

CellPopulationRunV1消费调用方给定的完整成员版本表，真实步骤与恢复保留原表和版本向量；它仍不是模型选择或安装权威。原生population CLI是grants_authority=false的Q24仿射参考consumer，4项通过不等于生产Agentd采纳或任务收益提升。

本包资格属于macOS arm64、Rust1.96.0。SequenceReaderRuntimeV1依赖Linux的/proc/self/exe与/proc/self/status；Mac的UnsupportedPlatform拒绝不构成Linux成功证据。Linux实际provider/host/bridge资格正由同一源码的独立检查处理，随后单独报告。

多代来源闭包、installed-parent接入、外部教师在线数据、质量改善、公开奖励与分布式训练加速各自需要实证。本提交关闭的是现有主线功能与恢复/Circuit修复的Mac源码组合缺口。
