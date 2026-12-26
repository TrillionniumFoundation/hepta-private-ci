# Saved-backoff 最小实际外层独立源码审阅

## 结论与范围

本次对最终交付 `91c0b46fad25d2227c669784015a9bd735cbef16` 的新 356 行入口、精确父差分、运行时来源和受影响 metadata 做完整只读复核，未发现本限定正常路径中的确定执行阻断。不要求修改已冻结源码。本结论不等于实际新 8 例、consumer、当前运行时或科学改善已经通过；所有新实际字段仍为空，Root 才能在完整审阅后建立 AUTH 并执行。

入口为 `94b6bd5100c3d14cc4765263526bead1fbfaf4b8`，19,853 B，SHA256 `8ec65be1af6eed322d0cafc58db2ec884bcfdabc17dc8670ae4ea8187a3ed3c9`。父 `7398a96e846cbde722fdc100db5200960b588258` 与补丁 `f6606a6ecf4ac7a6139e199523e3e5cbdbf183b2` 已独立逐字、含换行正反应用：2 hunks，+322/−207，两个方向均完全相同。没有 Python parse、import、测试或候选执行。

原四科学核及其五依赖继续由前一限定独审 `c2abbee487fa16dc3e1f02b14f9ac0f56311c96a` 支持；本次又逐件确认这 9 件共 90,103 B 原字进入 source map，不重做科学实验。共 35 个相关 Git 对象、310,864 B 首末全文相同；独立身份接合 48 项、原 runtime receipt 接合 11 项全相符。完整列表见 READS.json，检查结果见 STATIC_CHECKS.json。

## 1. 固定输入与执行前置

入口 L73–104 要求固定 -I/-S/-B、精确路径、源码平面集合、输出根尚不存在、freeze 和 AUTH 整体 SHA。初始三次小读取只用于 freeze、AUTH、原 byte_inputs；其余 17 payload 及 freeze/AUTH 在 L163–180 通过原字节 reader 全读、SHA 和九字段 metadata 接合。AUTH 只允许 Root 将 approved、source_publication 及请求中的 AUTH SHA 填为真实值，原 scientific/runtime/input pins 不可替换。

18 个 native 文件共 171,598 B；freeze 覆盖 17 payload，map 另含 freeze 本身，13 个 Python 文件包含入口与 12 个 helper。原 37 个已保存科学输入共 19,707,891 B；本外层不解压归档，也不启动模型、fit、exp/log、Rust actor 或子 Owner。

原科学 H exit1、QUALITY=false 和 whole_original_experiment_accepted=false 在源码、AUTH、manifest 中保持。已接受 reconciliation 是保存字节和两条原 receipt 的闭合，不将科学负结果改写成成功。当前入口的 execution_passed 仅表示新 consumer 执行和核收完整。

## 2. 真实 NumPy epoch

RUNTIME_BINDING 指向已发表 `0ca19d5f6ed08754322c48ac5f20bd1373b439ba` 的完整 profile：15,097 B，SHA256 `e91744100c8ff1f37ebc831cde938972331a534dc9b56d0110a65af93d9f1709`。独立读取 profile、Root acceptance、H_STATUS、H_READ、MANIFEST，核 H `1a2b1a6669f-d253-2e188` 的真实终态、双 EOF、profile/结果 pin 与 thread-ready 标记。

当前 profile 是系统 /usr/bin/python3.14、/usr/lib/python3/dist-packages/NumPy 2.3.5，以及 32 项自然文件身份；不是已消失旧 venv 的替代宣称。原 NumpyEpoch `91b69353ec952126ec774d15a4e12f77abd2a224`、Reader `14bc62ea36985ae392dfb1c02967837b8a44ed7e`、bootstrap `a2ae85711a815b0424674cd4eb661dd214a79173` 均原字复用。

L203–232 在 NumPy/Torch 尚未导入时检查环境及 profile 前置；固定 helper、unittest/traceback 等在 before snapshot 之前导入。设置核包含原 OpenBLAS int(void) 实际线程数查询和 fegetround；只证明已声明接口，不泛称全部库线程都受证。之后完整 loaded modules、映射文件、critical source/native 字节在 before/after 两次检查。原始 maps 文本可能因地址变化而不同，沿原 Epoch 的文件/身份集合门，不虚称 raw maps 完全同字。

历史 profile 接受只是前提；当前 H 的任何原件/metadata/loaded-set 漂移仍会拒绝。标准库实现本身未在本次重新审计；序列化在 after snapshot 之后，因此该时段不扩称科学数值 epoch。

## 3. 新八例与 cal-before-test 的真实写入

L233–236 唯一调用新 backoff_cases，完整 QUALIFICATION 写入、fsync、readback 后才检查 passed。没有重放原模型资格、旧 LP、原 teacher/test 计算。

已审 consumer L89 在第一次 saved read 前调用 FAMILY 冻结；L143 在任何 test shard 前调用 SELECTION 冻结。外层 L143–161 的 callback 使用原 create-only writer：固定成员名、单次 attempt、预留字节、flush/fsync、父目录 fsync、完整原字节 readback 和 metadata 后才返回 pin。故此处不是仅在内存设置 frozen=true。

旧科学 labels/QUALITY/FIT 元数据已经暴露；不声称没有看到 test 信息。真正控制分支是：cal 无认证改善，原 consumer 返回 baseline/no-improvement，test shard 的 read callback 为 0；若 cal 通过，先保存选择，再仅读取和评估一个已冻结规则的 exposed test。原 16 规则、EPS=1/512、每输出门和科学数据均未改。

## 4. visited-only 收尾和失败前缀

read_saved 在完整 SHA/metadata 读取返回后才加入 visited（L237–244）。L255–262 只遍历这些成功返回的名字做 after hash，不从全部 37 pins 补读未访问的 test shard。首次读取失败仍保留读取 attempt、预留账及最早错误，不捏造成功 observation。

其后两次原 runtime profile、source/AUTH 和源码全平面集合闭合；settings(after) 与完整 Epoch(after) 都须成功才可能 execution_passed。before snapshot 未完成时，不伪造 after。

原 byte_inputs.close_one 在没有先发错误时会重新抛出 close 错误；已有先发错误时将 close 记入 CLEANUP 并保留原错误。输出父目录 fsync/close 也会使本次失败。因此未发现先前 Agentd 版本那种晚 close 被吞掉仍返回成功的路径。

RESULT 序列化前对输出账深复制，后续写入不改变已经生成的原字节。RESULT 记录写 RESULT 前的账，MANIFEST 接入已核 RESULT，最终 stdout 再包含已核 MANIFEST 和最终账，避免循环哈希。若 RESULT 已写而 MF 或最后 stdout 失败，旧 RESULT 的 execution_passed 可能为 true，但外层返回失败并保留 prefix。合同正确要求最终 H0、complete/durable/terminal、双 EOF、MANIFEST 和最终 summary 全闭合；不能仅据 RESULT 中间字段放行。

异步 kill 不能保证尚未 flush 的 Python 内存记录持久；已创建文件不删除、不覆盖、不自动重试。新目录异常时保留实际前缀。输出包含 failed attempt 时只要求它属于固定五成员，不能把 partial 文件当完整 manifest 成员。

## 5. 独立有限预算复算

| 项目 | 独立复算 |
|---|---:|
| 完整分支保存输入初/末 | 37 + 37 |
| source/AUTH 初/末 | 19 + 19 |
| runtime profile 初/末 | 2 |
| 五输出 readback | 5 |
| 普通文件读取总数 | 119 |
| 正常整块 read + EOF 调用上界 | 243 |
| 正常请求字节上界（含每文件 EOF） | 46,375,659 B |
| 无 cal 通过分支普通读取 | 103，test shards 0 |
| 三次 bootstrap 独立请求上界 | 196,611 B |
| 五输出总上界 | 6,455,296 B |
| source + 五输出上界 | 6,626,894 B |

正常请求式为 2×(19,707,891 + 171,598 + 65,536 + 15,097) + 6,455,296 + 119。所有保存输入、source 与 AUTH/profile 各小于一个 1 MiB 块；RESULT 最大六块，因此 2×119+5=243。

普通 bio 的 128 MiB 门计返回字节，入口另预留整文件预计字节加 EOF；不能把二者当成对任意短读的累计 request-length 128 MiB 保证。失败条件下 4,096 calls × 1 MiB 给另一个 4 GiB 请求上界，文案已准确区分。Epoch 另有 2 GiB、16,384 calls、4,100 opens 的预请求账，不混入普通 128 MiB。首次 bootstrap 另列。写调用正常 5，cap8；输出总 cap 小于原 8 MiB 写帽。

时间为 H300/work220/final270；内存 512 MiB 是请求上限，非已测 RSS。无静态结论保证当前机器在该时间/内存内完成；超帽须保留失败，不能因此自动放宽或重跑。

## 6. 不扩展的科学与实现结论

原 same-μ joint moment 与逐输出 error 的符号和相关 exp160 外包由前次核心独审覆盖；本外层不新增 exp。cal 的认证只对固定已暴露经验数据成立，test gate 独立保留负结果。uniform root_CE 不冒充最坏 μ；原 CE 下界字段继续按原定义。

只有 joint scalar critic 不能识别左右输出风险的交换；下一 stop-conditioned decoder / 两个风险 critic 必须另立冻结任务。这不要求修改当前目录。当前 16-rule consumer 不执行一个新 native actor，也未证明真实 paid Emit 接入、完整物理价格、总体或多模态泛化、递归 NDU 全局最优。以上字段继续 null/false。

本报告仅 Git 只读、不可变文本/JSON 校验、精确 diff 应用及预算整数算术；H、host、模型、候选/qualification 执行、ref 更新均为 0。
