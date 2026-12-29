# JointStep 已保存反传因果读回 V1

## 范围与不变部分

本消费包独立于 `ndu_joint_raw_gain_v1`，固定生产者 SOURCE_MANIFEST SHA256 为
`9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff`。
该生产者、其原 `verify_saved.py`、10 个 N2 前向/中心反传/四组有限差分矩阵、
阈值和任何实际原件均不修改。本包是未来实际原件的只读消费者；源/AST
通过不表示科学实际已经成功，也不增加新的梯度精度主张。

新 `verify_saved.py` 保留原 normal、完整 source、run binding、receipt、
archive report、完整 ZIP 全成员 SHA/CRC/EOF、全部 CAS 原字、全部 stencil
与逻辑图 typed 验证、原 RESULT/计数/固定 FD 返回、PROCESS/源前后检查。
`MINIMAL_READER.patch` 给出对原 reader 的完整差分，`before/verify_saved.py`
和原 source manifest 是原字副本。`gain_io.py`、`gain_contract.py`、
`gain_admission.py` 及源码物化器保持生产者对应源码原字。

## 在同一轮完整读回中补充的两个门

1. 全部已保存标签必须恰有两个 `gain.once_readout_vjp.request` 和两个
   `gain.once_readout_vjp.return`，且 `center_row0`、`center_row1` 各一对。
   不能只信作者 work vector、`cache_pullback_applied_once` 字段或汇总计数。
   每行四个真实 candidate PB request/return 必须先于该行唯一 readout PB。
2. 按两中心行原 ACK 及实际 capture 顺序连接完整因果链。每个引用核 sequence、
   SHA、run identity、representation、phase 和原 label，再核完整值：
   - 最终 center case 的 forward/reverse ACK 对应实际 complete 返回；
   - 原前向输入 owner、parent、cache、state、gain/duration 对应该前向；
   - `gain.target_free_probe.request.args[1]` 与完整 forward 全字相同；
   - 原 probe request 的 scalar seed 是 binary64 的精确 `0.5`，原 return
     保留同字 seed，最终 case 使用其原 `value`；
   - probe return 的 `output_bar`、`raw_bar`、`state_bar` 与真正
     `gain.reverse.request` 三组输入分别逐类型、逐形状、逐全部字节相同；
   - readout PB 的 tape 是该实际 parent.composed.readout_tape 全原字；
     其实际 feature seed 与 complete reverse.feature_bar 同字；
   - readout PB 完整 weights 返回与 reverse 的 fixed-readout diagnostic 同字；
   - 原 directional request 消费本次完整 reverse、原固定 directions 以及同一 row。

这些检查使用原 reader 本来已经逐条 `validate/materialize` 的 inert 图。
只额外保留两中心阶段所需的小投影和一份原 directions，不第二次读取或解码
科学大归档，不把 80 个 candidate tape 再合成一个大图。

## 字节相等的含义

`gain_saved_causal.exact_words` 不调用 NumPy 数值相等。它检查 Python 精确
类型（不混 bool/int）、F64 的 8 个字节、NumPy dtype/shape/规范 C/F 顺序与
所有元素字节、完整 immutable bytes，以及局部 tuple/list/dict/array 别名
双向对应。原 GraphView 的类型、27 类 inert 注册表、完整 node/pool/alias 门
继续负责每个原图本身的恢复。Python scalar/immutable-byte interning 不是新增
对象身份条件。保存的 signed zero 不合并；浮点输出不重新计算。

不重算 probe 梯度、feature-bar 求和、physical carry 的 cotangent 加法、
directional 内积或 FD。这些是原科学返回，仍由原固定实验及全部原件证明其
观察范围。本片证明原数据确实传到相应请求和返回，不宣称其数值算法已另行
独立重演，也不扩大为任意手造 parent、IEEE 图导数或 hard codec 梯度。

## 固定运行与输入

根先安装本包到独立 source_package，完整核本包 MF，然后在生产者一次实际
正常作业与全部保存原件完整后填写 `READBACK_INPUT.template.json`。
输入 schema 仍为原 `ndu.joint-raw-gain.saved-input.v1`；未来 normal/ZIP/receipt
的未知 pins 保持 null。`NORMAL_READBACK_REQUEST.template.json` 明列新 reader
路径、固定生产者 source SHA、单独 reader SHA、实际绑定 SHA 与独立输出目录。
根是唯一 reader 实际启动者；作者没有运行 reader 或 import 候选模块。

预算保持原 reader：300 秒进程墙钟，CPU soft/hard 240/270 秒，3 GiB AS，
至多 32 个文件、单件 8 MiB、输出总计 16 MiB，正常入口 timeout 330 秒、
1 CPU。不是已测完成或内存足够保证。原 SIGALRM/SIGXCPU 仍是不可恢复
`os._exit(124)`；正常最后 `os._exit(0/1)`，不解除 timer 后进入 finalizer。
不能根据实际运行结果扩大预算、减少图或改阈值。

`CAUSAL_JOIN_FULL_RETURN.json` 保存逐边的原 record pin、全部字节比较统计
与每行因果定位；大数组仍保存在已核全档，报告不复制它们。若某条新 join
拒绝，尽力保全 `CAUSAL_JOIN_FAILURE.json` 的原定位、已完成比较和原错误，
随后最终 `RESULT.json.passed=false`、非零退出。到绝对截止时只保证此前已经
fsync 的前缀；缺少成功 receipt 或完整最终报告不能视为通过。

只有正常入口完整 exit0、最终 RESULT passed、继承 full readback 以及
独立 causal report 全部同时通过，才可称本版本完整只读验收成功。

