# TemporalTrace V2 验证与交付来源

## 结论

新 V2 kernel、完整状态身份、typed／role／mixed 持久 owner 已在实际 Rust 执行中通过 **361项测试，0失败、0跳过**。Agentd、infer-worker-host、intelligence 三个直接使用方的 `--all-targets --locked` 编译通过。测试后按仓库规则执行 scoped fix 和 fmt，两者退出码均为0；没有在 fix/fmt 后重跑这批测试。

独立 Colab 数值资格另外记录：53822个整数案例、64组48步精确有理数序列及两条百万步压力轨迹。它验证数值方法，不作为 Rust／HIA 执行证明，不与不同阶段的测试数相加。

## 1. 源码与第一次失败

共同源码基于已发布 B 阶段 `caa241095262e045e09579f432bddcd15f311e22`。候选最初从其生产源码等同的 source commit `c45529d036ed800051288011535f3da3fa7ae3e2` 编写。运行前，ROG 独立 checkout 的阶段 A 12份、阶段 B 25份源码全部核对；初次 overlay 再核对八份 V2 源码。

初次八文件集合 SHA-256：

`cb62c2428fe6b7d45bd618f0d56e4ddf1d689a5f52552e84afdd51f351b3113c`

实际作业 `1a2c0c2c84f-49c7-133e0`：

| 命令 | 退出码 | 结果 |
|---|---:|---|
| `just test -p codex-hepta-neuron --locked --retries 0` | 101 | 构建阶段失败 E0659，子测试模块 glob 导入的 `assert_eq` 与 std prelude 宏解析冲突；测试尚未运行。 |
| `cargo check -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-hepta-intelligence --all-targets --locked` | 0 | 三个直接消费者的全部目标编译通过。 |

两条命令分别记录约8.830秒及167.197秒。失败的完整 stderr 原件有106006字节，SHA-256 `a45fd6861c1c909f890032fedfb61ff570aa8939e4158fcf5211e2b95ff9d774`。结果、源码和完整压缩日志保留在 `FIRST_ATTEMPT.json`、`SOURCE_BEFORE_FIRST.json` 与相应日志中。

限定修复是在 journal、mixed、oracle 三个新测试文件中增加显式 `use pretty_assertions::assert_eq;`。生产代码没有改变。修正后的源码集合为：

`b7c6851c1ab0e840cbe6f3f5b5774562870eaac37b0366f20986f6c9bdb0838d`

## 2. 实际通过的测试

修正后作业 `1a2c0c6c1f9-49c7-1347b` 只重跑受构建错误阻断的 neuron 测试，终态 succeeded、退出码0，日志完整且 durable，终态发布已确认。命令仍为：

```text
just test -p codex-hepta-neuron --locked --retries 0
```

实际输出为 `361 tests across 7 binaries`，summary 为 `361 passed, 0 skipped`。测试阶段7.519秒；包含构建的命令31.158秒。完整 stderr 52195字节，原始 SHA-256 为 `a6c409a282ba8c909c3f3e3365d7b646c7fa37613dfc066b1ceead9ef46f99f1`。测试期间八份源码未变化。

新增13个测试函数涵盖：原停滞反例、52个有符号宽整数 oracle、完整16字节坐标摘要、同投影低位篡改拒绝、配置／lineage／时钟／宽度／范围校验、最大宽度计量、仍存在的多个固定点、真实 journal 冷重开与不中断 owner 的完全一致性、同外部声明身份下 V1 拒绝重开为 V2、role-bound V2、三个 kernel 类型混合重开及六个跨类型拒绝方向。

持久日志和 witness 是真实文件；encoder／model ports 是测试夹具。测试不证明某个生产 provider 已安装，也不证明独立 Observer、完整学习或 RSI 收益。三个消费者的编译依据第一轮生产源码；第二轮只补测试宏导入，不重复运行已经通过且不受该修改影响的消费者检查。

## 3. 必需 fix/fmt 与最终身份

作业 `1a2c0c8b1e2-49c7-134c0`：

| 命令 | 退出码 | 命令墙钟 |
|---|---:|---:|
| `just fix -p codex-hepta-neuron --locked` | 0 | 13.564秒 |
| `just fmt` | 0 | 0.740秒 |

最终八文件集合 SHA-256：

`51a75a387c43f45a5e66804820754e23397b3827bbf6e671b96662ce481e3742`

六份文件有差异，两份不变。生产差异是 import 排序、换行及等价 match arm 花括号；测试差异包括格式化与 `wrong_model` 最后使用时去掉一次冗余 clone。断言、52组 oracle 数值、原输入域、数值递推和摘要语义均保持。根任务检查了全部非向量差异，并独立核对向量数字序列一致；没有纳入任何非本阶段拥有的 Rust 文件变动。

`FINAL_SOURCE.json` 给出逐文件摘要。集合规则是按相对路径排序后，对 `path + NUL + lowercase_sha256 + LF` 拼接的 UTF-8 字节计算 SHA-256。最终 kernel 生产模块289行。

按仓库要求，fix/fmt 之后没有再次执行同一批测试。最终源码的资格记录明确保留测试前身份与上述限定差异，不把它写成对格式化后字节的新测试运行。

## 4. 分阶段提交与审阅体量

fmt 展开后，全部源代码差异共1397行增加、6行删除。发布分为四个依赖连贯、各不超过500行的源码提交，再附研究／证据：

| 阶段 | 内容 | 增加／删除 |
|---|---|---:|
| C0 | V2 kernel、exports、停滞和规范字节两个基础回归 | 393／0 |
| C1 | 其余数值／拒绝／边界回归及52组 oracle | 421／0 |
| C2 | typed／role owner 的真实恢复测试和父模块接线 | 250／0 |
| C3 | mixed V2 分派、跨类型与混合恢复测试 | 333／6 |

中间树没有分别执行测试；执行资格针对全部阶段合成后的冻结源码。最终没有删除任何回归来缩小提交。

## 5. 完整证据及传输核对

`LOG_MANIFEST.json` 逐项保存原日志长度／SHA-256、公开日志长度／SHA-256及 gzip 文件。公开日志只替换仓库临时路径和 operator home 前缀，所有错误、警告、测试名、数值与 summary 都保留。空 stdout 也作为完整空文件保存。

远端交付 bundle 为91083字节 gzip，SHA-256 `4cfb01ba7d5be3ca36825d0be8a9683d67862240db7456aa3a3e0583ebd7bfcc`；解压 JSON 311138字节，SHA-256 `f35f445539d6c10c009745e33e97037904ca02b08620debd58215498acdd4f8e`。按固定文件版本分块取回并重新计算完整摘要，逐项验证13个证据文件及八份最终源码。这个 bundle 是交付运输对象，正文所需证据已经分别保存，无需重复保存同一大包。

执行通道重置发生在打包阶段，已通过持久作业和文件确认原结果；没有因此重新运行训练、数值实验或 Rust 测试。

## 6. 科学与工程结论范围

NUM-01 的版本化工程完成标准已满足：合法整数域、不溢出计算、统一量化误差界、原反例回归、完整状态身份、真实 owner 冷恢复及 V1 隔离。V1 自身仍保持原轨迹，消费者需要显式采用 V2；V2 仍有多个量化不动点。

INT-02 的真实业务材料／执行／独立 Outcome 接线、LEARN-01 的异质学习后继覆盖、SCI-01/02/03 的语义能力／信用一致性／改进器收益、原端到端性能目标和完整 HIA 执行图仍需各自证据。这一阶段没有将它们标为关闭。
