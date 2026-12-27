# 上游 Rust 与 HIA 的标量递归相容性

本实验只用合成路径。固定 [上游递归函数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/codex-rs/hepta-ndu/src/recursive.rs)、[上游乘法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/codex-rs/hepta-ndu/src/fixed.rs) 和 [HIA 数值核](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4bdffdc3534990c95128848f109fd5b39c88918a/experiments/weight/wsp-3331bda-20261226/ndu_recur)。

**可复现结论**　HIA 核与上游 Rust 对 85,401 对乘法给出相同的值和溢出标记，对 3,800 条合法路径给出相同的完整效用序列和投影次数。上游还验证数字以外的字段。4,134 条测试路径中，45 条在 Rust 被拒绝而裸 HIA 数值通过，82 条均拒绝但首个错误不同。按上游次序执行宿主检查后，状态与全部成功值相符。

[预案](PROTOCOL.zh.md) · [上游文件锁](source.json) · [隔离构建](prepare.py) · [Rust 入口](suite.rs) · [样例生成](panel.py) · [对拍](compare.py) · [宿主前置检查](ordered.py) · [单测](test_ordered.py) · [首轮](answer.json) · [第二编译器](repeat.json)

## 实际编译了什么

在 x86_64 Linux 的新目录离线构建。原工作区测试依赖 pretty_assertions 及 diff、yansi 的指定归档未缓存。没有运行完整工作区或完整 hepta-ndu crate。直接编译下列九个上游文件，按原始字节核对 Git blob 标识并保留各文件 SHA-256，没有截取、改写函数或提供算术替身。

| 模块 | 原样保留的文件 |
|---|---|
| hepta-ndu/src | error.rs、fixed.rs、recursive.rs、fixed_tests.rs、recursive_tests.rs |
| hepta-types/src | bounded.rs、digest.rs、fixed.rs、identity.rs |

重建两个 lib.rs，仅声明表中模块和必要导出。使用新的 Cargo 清单、工作区和命令行入口。未引入其他 NDU、types 模块、hepta-contracts、其余开发依赖、工作区 lint 和自定义构建配置。固定 Rust 2024 版，使用原始 FixedQ32、NduError、Digest32、AuthorityPosture 等类型。sha2 0.10.9 开启 asm，14 个离线依赖包按 [原 Cargo.lock](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa/codex-rs/Cargo.lock) 的校验值逐一验证。仅在单元测试编译时将 pretty_assertions::assert_eq 的导入转到标准库 assert_eq，改变失败消息的显示方式。原断言表达式和生产函数保持原样。

入口直接调用上游 mul_q32_ties_even 和 evaluate_recursive_utility。递归函数内部仍使用真实摘要类型、序号和重复事件检查。适配器核对输入未被改动、成功回执中的权限为 DENY_ALL、证据摘要非零。它输出数值和错误类别，不导出事件内容或摘要。成功路径的续值由适配器额外调用原乘法获得，原回执仅含效用序列和投影次数等字段。HIA 无证据摘要接口，未比较摘要内容或授权决策。

## 数据与判定

[合成面板](panel.py) 固定种子 790205。单次二进制输入为 14,945,772 字节。每条路径数值段使用 HIA 相同的小端编码，随后才是五个定长上下文标识和逐步的序号、事件标识、偏好标识。Rust 读取完整路径，裸 HIA 接收数值段。传入原生程序的数据由独立编码与 HIA 接口编码核对。HIA 返回非零程序状态时整条丢弃。空路径及 513 步路径也直接走原生入口检查。

| 指标 | 结果 |
|---|---:|
| 乘法对数 | 85,401 |
| 溢出、恰半 | 13,984、4,196 |
| 成功单步、多步路径 | 3,277、523 |
| 成功路径步数、投影次数、恰半次数 | 136,668、40,253、2,635 |
| 有合法样本的长度 | 1 至 512 全覆盖 |
| 原生根差对照 | 1,903 对，含 $\pm(2^{64}-1)$ |
| 单独数值错误 | 33 条，17 个界值、14 个折现、2 个长度错误 |
| 单独标识错误 | 14 条，9 个缺失标识、4 个序号错误、1 个重复事件 |
| 交叉检查次序面板 | 288 条，含 1 条合法基线 |

成功路径的 $U_0$ 到 $U_n$、投影计数与逐项续值全部一致。根差由 HIA 的双路径入口求出，对照 Rust 两个独立根值的 Python 任意精度整数差。上游未提供双路径求差函数。乘法直接比较每项 8 字节结果和 1 字节溢出标记，其中上游 Arithmetic 对应统一编码的零结果槽与标记 1。有效路径的折现在闭区间 $[0,1]$，所以舍入后的续值落在零与下步值之间，乘法不会溢出。即期加续值使用宽中间和，投影后再写回。Arithmetic 的正例来自独立乘法。

### Rust 与裸 HIA 的完整状态交叉表

| Rust 结果 | HIA 成功 | HIA InvalidBounds | HIA InvalidDiscount | HIA Horizon |
|---|---:|---:|---:|---:|
| 成功 | 3,800 | 0 | 0 | 0 |
| InvalidBounds | 0 | 171 | 0 | 0 |
| InvalidDiscount | 0 | 0 | 34 | 0 |
| Horizon | 0 | 0 | 0 | 2 |
| MissingDigest | 35 | 15 | 51 | 0 |
| Sequence | 9 | 1 | 14 | 0 |
| DuplicateEvent | 1 | 0 | 1 | 0 |

这组计数反映定向故障构造，不能解释为未知样本中的错误率。只观察数值的函数无法替代结构检查。保持数值段不变，单独把第二个事件标识改为第一个标识，Rust 从成功变为 DuplicateEvent，HIA 的输入逐字相同。即使只想复现首个错误，也不能把全部元数据的检查提前到所有数值检查之前。第一步折现非法而第二步序号错误时，Rust 先拒绝第一步的折现。

[ordered.py](ordered.py) 在已定型的输入上先查长度，再查上下界和末值、五个非零上下文标识。按给定顺序对每个事件依次查从 1 起的连续序号、非零的事件和偏好标识、事件标识全局唯一、折现、即期值。重复的偏好标识合法。首个失败原样返回对应错误。成功后才把已核对并复制的数字交给 HIA。该顺序与上游的有限循环逐分支对应。在同一合法数值路径上，若每步乘法和投影相同，则由相同末值反向归纳得全部效用与计数相同。本实验给出离散对拍，未穷举全部 64 位输入。

### 复用入口

~~~python
from pathlib import Path
from compare import load
from ordered import evaluate, Rejected, Q

engine, _ = load(Path("ndu_recur"), None, None)
labels = [bytes([v])*32 for v in range(1, 8)]
path = ([(0, Q), (Q, 0)], 0, -Q, Q)
ids = [(1, labels[5], labels[0]), (2, labels[6], labels[0])]
assert evaluate(engine, path, labels[:5], ids)["root"] == Q
ids[1] = (2, labels[5], labels[0])
try:
    evaluate(engine, path, labels[:5], ids)
except Rejected as error:
    assert error.code == 9
else:
    raise AssertionError("duplicate event accepted")
~~~

五个上下文字段依次为目标、情节、系数、单位、终端结果的 32 字节标识。每步附加一个 u64 序号和两个 32 字节标识。超出 Rust 类型域的 Python 数据在入口处拒绝，不适用上表中的 Rust 枚举映射。示例里的字节仅用于结构测试。真实来源、内容绑定、授权及成本口径由宿主另行核实。该入口不解析私有数据，也不提交任何操作。

## 复现

在本目录准备 x86_64 Linux、Python 3.12 以上、cc、可直接调用的 rustc 和 cargo，及已缓存的 [14 个 .crate 包](source.json)。构建进程的 HOME、临时文件、Cargo 缓存和输出都指向新的构建目录，单线程离线执行。PATH 应把实际工具链的 bin 目录放在 rustup 代理之前。依赖输入是锁定上游 checkout 的 codex-rs 根目录，或只含清单中九个原件且保留相对路径的目录。先按 [HIA 核说明](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4bdffdc3534990c95128848f109fd5b39c88918a/experiments/weight/wsp-3331bda-20261226/ndu_recur) 在独立目录构建。

~~~sh
export PATH="/path/to/rust-toolchain/bin:$PATH"
python3 -B prepare.py --source /path/to/codex-rs --cache "$HOME/.cargo/registry/cache" --out built
python3 -B -m unittest discover -v
python3 -B compare.py --build built --native /path/to/ndu_recur \
    --lib /path/to/ndu_recur/generated --compare answer.json --out measured.json
~~~

若收据和动态库已同置于源码目录，省略 --lib。示例假设该目录位于当前工作目录下的 ndu_recur。使用可信构建的库，可另以 --expected-binary 固定预先取得的摘要。第二套编译器复测时将构建输出改到新目录，并相应更新 --build 和 --out。prepare.py 运行库单测前校验所有实际使用的外部包均在清单中且无缺项。compare.py 对照脚本、上游源文件和数值结果，允许不同工具链产生不同二进制。

Rust 1.98.0 和 1.95.0 各自的 debug、release 共四份可执行程序，每份均通过 13 个上游测试。另有 5 项 Python 前置校验单测通过。每种构建的 Rust 数值输出均为 3,005,031 字节，SHA-256 为 76c38a4383f9e6a4e950cf3418d27fab97f0f82cb5e5abb807c8b07c24474fa8。两次运行汇总的确定性摘要均为 20a84ee169d4f8e0dadeb19f0085f2df91c84a035dd57aa1a84032c6d449beff。版本、依赖和外部二进制摘要见两份结果文件。未发布原始依赖、可执行文件或输入流。
