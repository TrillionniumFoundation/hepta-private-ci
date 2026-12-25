# HIA inverse-add64：48 项实际资格与首轮失败保留

## 结论与适用范围

冻结 V2 的 48 项功能资格已实际通过：32 项数值语义例、16 项前置拒绝例，全部完整 u64 返回、输入不变、输出和 832 B 工作区、三页哨兵逐字吻合。实际只完成这组有限功能门；没有把结果扩大为全输入机器精化证明，也没有执行原 all147 中的 18,117 次真实 inverse-add 链。

本组件使用整数实现有界 IEEE64 逆加法。对有限原字 t、c 且 |t|、|c| < 2^508，返回使 RN64(q+c) ≥ t 成立的最小 binary64 数值 q；RN64 是 ties-to-even，数值 ±0 合并，返回零规范为 +0。内部在 2^-1075 格上保留完整带符号分子，通过 26 个 u64 幅值字完成中点减常量及定向投影。与真实 head 连用时，仍须独立绑定原浮点执行顺序、RNE 环境、状态身份和 first-legal tie 规则。

实际入口是隔离研究 ELF 的三 buffer / 六 u64 borrowed-buffer ABI。没有更新 live provider、生产模型或运行中的策略指针，没有模型 body、Actor、DP、训练、优化器或额外 helper 调用。

## 两次尝试的真实关系

| 项目 | V1 首轮 | V2 首批数值资格 |
| --- | --- | --- |
| 科学 key | wsp601614-hia-inverse-add64-48-20261221-v1 | wsp601614-hia-inverse-add64-48-no-build-20261221-v2 |
| 外部终态 | exit 1 | exit 0 |
| HIA assembly / verify / emit / compile | 1 / 3 / 2 / 1 | 0 / 0 / 0 / 0 |
| fixture factory 意图 / 返回 | 1 / 0 | 1 / 1 |
| reference 意图 / 返回 | 0 / 0 | 48 / 48 |
| target 意图 / 返回 | 0 / 0 | 48 / 48 |
| ELF 加载 | 0 | 1 |
| 保存事件 | 11 | 147 |
| 原生结果 | 尚未调用 | 48 项均符合冻结期望 |

V1 已成功生成 46,952 B 的 ELF，但 case_factory.py 中 struct.pack('<8Q', ...) 的拒绝例 seed 只有七个实参，缺一个保留零字，因而在 factory 返回前抛出 struct.error。这个错误属于测试封装源码，不能归因于 HIA 数值内核、模型或输入数据。V1 源、异常栈、源清单、完整构建产物及外部退出记录均保留。

V1 collector 由于没有 CASE_INPUTS.json 而留下 collection_complete=false、unknown_execution_prefix=true。报告保留原标志；另以完整源码、事件、计数及正常 wait4 / 外部 exit 1 证明失败发生在参考和 target 之前。没有把原失败的 collection 改写为完整成功。

V2 只补一个保留零字，并新增明确的旧构建消费入口、计数和接收器约束。旧 claim、旧 source 和旧结果不覆盖；新的 key 和 claim 独立。V2 从首轮原件核对 ELF 全字节后加载，不重新 assemble、verify、emit、compile 或 link，也不重复任何已完成的数值 target。

两次消费的是同一 ELF：

- 字节数：46,952。
- SHA-256：ec92e22245338bfbed1837743bebb6ea8ab7b412e11458a252d9bdfcf20d4fa4。
- V2 RESULT：6521b7f0388229ce60a58cef9439b849891a1a54d8ede259d871d9cc2ba1a649。
- V2 LAUNCH_RESULT：994c11e41a6b9889aaa6c33d4c84979d9238bcace2dcfb51d42484f6c2b468d6。
- V2 冻结协议：0e958f58377b2f7459e52281670e2baf693f902aa00460b8d7df2bbdd7c9294d。
- V2 冻结请求：55519a135cbb8f30fac6699fae48d0e21336bc421f0f7d001649f17cae4c4f76。

## 实际功能与原字验收

48 项包含 32 项语义成功和 16 项预检拒绝。保存 core status 的计数是 0:32、1:4、2:6、3:3、4:3，所有 wrapper 高位状态为零；逐项状态均等于冻结的独立期望。前 16 项语义例还与事前字面阈值逐字比较。参考实现执行了 2,042 次整数二分比较和 32 次工作区记账 divmod；这些是真实参考成本，不是原生内部操作计数。

每例使用三块独立 4,096 B 页，输入区只读，页内有效区外围保留完整哨兵。总共创建并关闭 144 个映射，48 次只读设置全部返回，close_errors 为空。三个流各 592,896 B，分别保存原输入页、参考页和实际原生页；两条结果流全字节相等，SHA-256 同为 6a6f856b2dd16ef460cabeda2896dfdd603aba1df0aee954f435042e65998ae0。没有仅比较摘要或返回阈值后丢弃工作区。

执行后只读核验又确认：

1. 全部 204 个冻结输入、25,279,318 B 原字保持一致；原 99 个 compiler 源仅是继承构建的来源材料，V2 没有导入编译器。
2. 7 个实际 Python 模块与执行闭包相符；没有未声明的数值 helper。
3. 147 条事件序号连续，包含 48 次 before_reference、48 次 before_target、48 次 target_verified，以及三项固定准备事件。
4. OUTPUT_MANIFEST 的 15 个原文件共 2,124,795 B 全部匹配；加最终 manifest、launch、completion 共 18 个执行文件。
5. 原生和参考的每个完整 frame、工作区、哨兵及完整 u64 返回均逐字对应。
6. 23 成员实际包、20 成员首轮失败包及 219 成员完整 V2 准备包的 ZIP CRC、成员名、长度、SHA 全部核对。

after-only 检查本身没有导入或执行数值参考、fixture factory、HIA 编译器或 ELF，也没有新增模型计算。它只检查已经保存的原始字节。完整记录见 AFTER_ONLY_COMPLETE_BYTE_REVIEW.json，其 SHA-256 为 b1c2b63c3e1cb493d728c4fb1f8c34bac96b67540204c0bc1b061fec5c290a4e。

## 成本与计时限制

| 范围 | CPU 秒 | 观察 wall 秒 |
| --- | ---: | ---: |
| V1 父进程 | 0.231795317 | — |
| V1 wait4 child | 0.562253 | — |
| V1 父 + child | 0.794048317 | 0.787691107 |
| V2 父进程 | 0.350161261 | — |
| V2 wait4 child | 0.508114 | — |
| V2 父 + child | 0.858275261 | 1.298288009 |
| 两次尝试合计 | 1.652323578 | 2.085979116 |

V2 的 wall 分为执行 1.208734846 秒、只读收集 0.089553163 秒。wait4 maxrss 为 40,176 KiB。更早的一次 HIA source_text 生成另记录 CPU 0.024902093 秒 / wall 0.034282185 秒；它不是上述两次执行中的重新生成，也不代表整个 Agent 研究、审阅、上传和发布总成本。

V2 worker 阶段 CPU 为 0.380332264 秒，计时段落位于 child 生命周期内部，不能重复加到 wait4 总额。局部 target CPU 记录为零、target wall 为 709,042 ns；这反映局部 CPU 计时粒度不足，不能称原生计算零成本，也不据此计算加速比。参考的局部 CPU 为 154,049 ns、wall 为 2,352,579 ns；两类局部计时都受 instrumentation 和范围影响。

此次使用原冻结 CPU soft/hard 30/31 秒、worker alarm 40 秒、父 wall 45 秒、AS 1 GiB、单文件 4 MiB、整体输出 8 MiB、执行前 free 64 MiB 门。没有扩大预算。执行结束没有 cleanup signal，live descendant 为空，V2 unknown_execution_prefix=false。

## 保全索引

本报告配套 FULL_LIBRARY_RETENTION_INDEX.json 给出完整 ID、SHA、成员数和原件层次。已有完整保全不重复上传或改写：

- 实际 48 项原件：23 成员，79,888 B，SHA e89954836b0230a56a6036e7a27cfa4aefe783e4d51cedea3cfd16bb2c56b808。
- 首轮失败原件：20 成员，75,841 B，SHA c09647c058df7b94118dca721684eb3a9b208c75ca2ca17bf1ae75956515f633。
- 完整 V2 准备：219 成员，5,046,953 B，SHA d7b816c6f718769d61ab02ddc07f964a94e2d5815aa9e0cc9395ef0879d71e90。

Git 研究分支公开白名单保留可读源、差异、全部小型结果、审查和上述私有原件索引；ELF 与完整二进制页原件在 Library 包中。白名单中的“公开”指该研究仓库的可读交付集合，不改变仓库访问权限。

## 下一真实接口仍是 SOURCE_ONLY

原 all147 producer 的 18,117 次 inverse-add 尚未接到本 ELF。下一步从已保存 STATE 中恢复每个 suffix 和 prefix 逆加法的原 t/c/期望阈值字，以及 state/row/feature 顺序和原 checkpoint 身份；不重复宿主逆像或重新计算 all147。

保存的 bias 与 suffix、products 与 prefixes 必须按真实原 producer 语义绑定。每个真实输入仍需独立检查 |t|、|c| < 2^508。未来完整原页保全可采用确定性紧凑编码，但必须保留实际输出、完整工作区和完整页哈希，只有在 guard/input 全字相同后才能省略已知字节，并为异常完整页保留固定空间；不能依赖压缩率保证输出预算。

有限 48 项通过是这个接口的前提，不能代替真实 18,117 项资格、整个 147 族 planner 的原生化，或模型能力、NDU 收益与生产准入。

