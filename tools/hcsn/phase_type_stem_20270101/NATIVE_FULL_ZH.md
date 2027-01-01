# 完整四相 HIA 数值步：单调用 profile v1

本模块已在冻结 Hepta `809f3523b585a33f2229db941de052cce9b35be8`
上实际生成 x86-64 ELF，并完成独立 CPU 数值及字节 ABI 验收。
它把已知恒定 rate 的四相 belief 数值递推完整移入 HIA：F32 参数消费、整数
微秒换算、Poisson32 残基、循环卷积、两传感器更新、evidence、归一化和 forecast。
Python 只传输字节、检查源/运行身份并校验输出，每步只有一次数值 FFI 调用。

这是一项明确的数值实现补齐，不是通用 foundation model、生产 owner 准入、
全模态器官、可自我采用权重的模型或 RSI 完成证明。它也不覆盖另一个未知 rate
Gamma belief 实验。既有 native.py/phase_step.hepta 及历史 12k 验证身份不变。

## 单入口与实际权重

`phase_full_step(input_ptr,input_len,output_ptr,output_len) -> u64 status`

输入固定 200 字节：4 个 prior F64 bits、17 个实际 F32 参数 bit words、2 个
观察码、elapsed 微秒和 horizon 微秒。F32 参数存于 u64 word 的低 32 位；原生
校验高 32 位为零。观察码 0/1/2 分别表示负/缺失/正。输出固定 72 字节：完整
posterior 四相、evidence，以及只读 forecast 四相，均为 F64 bits。

实际验收使用与 Rust 相同的原始 17-F32 JSON：rate=1.25、两个传感器 .62/.93
的实际 F32 舍入值及其实际互补值。边界测试覆盖 F32(1e-6) 与 F32(1e6)，不能
把 rate 下界替换成精确十进制 1e-6 的 F64 比较。发射域为 F32(2^-24) 到
F32(1-2^-24)，并要求互补及固定 phase-group 对称性。

elapsed 和 horizon 都是 0..2^53−1 的整数微秒。本核不接收绝对时间；先做 u64
差、首事件锚定、generation/source、sequence、journal、权限及模型采用，仍是
owner 的责任。horizon 结果不写回事件 posterior。

## 实现结构

| 文件 | 作用 |
|---|---|
| native_full_ssa.py | 有限的文本 SSA 生成辅助器 |
| native_full_math.py | 精确 F32 提升、u53 转换、正 Poisson32、卷积与传播 |
| native_full_codegen.py | 位域前置拒绝、互补/概率检查、原生观察及单入口 |
| native_full.py | 冻结编译器检查、构建身份、单次 borrowed FFI 与字节传输 |
| native_full_oracle.py | 独立 SciPy 列生成元 expm，以及显式左结合 host 对照 |
| native_full_rejections.py | 合法分配内的参数与 ABI 拒绝检查 |
| qualify_native_full.py | 执行前冻结完整材料、执行有限协议并保留逐例记录 |
| native_full_PROTOCOL_V1.md | 首次构建前冻结的数据域、参数、边界与阈值 |

生成器保留旧 phase_step.hepta 中全部 arithmetic 函数体字节，只替换程序 header
并采用独立 borrowed export。没有修改通用编译器，也没有启用 SSE2 特化或使用
自托管编译器。生成的 HIA 为 960 行，唯一外部入口是 phase_full_step。

为保持冻结正除法 numerator<=denominator 的域，时间系数先形成 n=rate*micros。
n>=40,000,000 直接使用混合 cutoff；否则计算 a=(n/64,000,000)*64，并再次检查
a>=40。该有界非零分支全为 normal F64，二次幂尺度变换不增加一次舍入。

## 实际资格结果

最终验收来自 qualification02，固定 179 个数值例：7 个独立时间序列事件、127
个 rate/时间边界、27 个 prior/观察组合、18 个极端发射组合。另有 33 个参数/ABI
检查：32 个拒绝和 1 个同 allocation 内合法不重叠调用。

| 指标 | 观测结果 |
|---|---:|
| 最终单轮物理 FFI 调用 | 212 |
| 接受 / 拒绝调用 | 180 / 32 |
| posterior 相对独立 oracle 最大绝对误差 | 6.772360450213455e-15 |
| evidence 最大绝对误差 | 5.662137425588298e-15 |
| forecast 最大绝对误差 | 1.9984014443252818e-15 |
| 预冻结数值门槛 | 2e-11 |
| 与显式左结合 host 对照的位差 | 0 / 1611 个输出值 |

最后一行只覆盖这些实际执行的输入与当前 host 对照；没有运行 Rust 二进制作
该比较，也不是跨运行时的普遍位等证明。a>80 的 19 次 oracle 传播使用解析均匀
极限，逐项记录误差界 0.5 exp(-a)+0.25 exp(-2a)，其余使用直接组装的 SciPy expm。

两轮合计 424 次入口调用，但数值例仍只有原来的 179 个。qualification01 保留，
qualification02 只修正对照材料：CPython 3.12 的 built-in sum 可能采用改进求和，
现改为逐项左结合；另把 partial alias 输出移到 byte 160..232，使它真正跨越
input 的 0..200 尾界。候选 ELF、数值算法、阈值和正例都未改变。这不是新增独立
任务样本。第二轮冻结字段明确是“本轮 freeze 前入口调用数为零”；post-run
QUALIFICATION_CHAIN.json 显式记录历史已执行与两轮关系，不改写原冻结清单。

## 拒绝合同与运行身份

原生在调用浮点辅助器前先检查 prior/F32 raw bits。NaN、Inf、负值、负零、非法
F32 高位、越界概率、非互补/错误分组、错误观察码和超界微秒均被拒绝。buffer
短长不符、超过 256 字节 loan extent、完全重叠和跨界部分重叠也被拒绝。所有
实际拒绝保留输入和输出原字节；合法同 allocation 邻接区通过。数值核仅在全部
验证成功后写输出。指针的真实 allocation 和存活期仍由调用方保证。

最终候选身份：

- generated HIA SHA256：`a5eac67ed9bea91ec3b8a81b0a7c073babc7213a6511b505d4b55eac98f252b1`
- Core SHA256：`2e0ff7a621c952fa9cc9c0a7249956e355b7e954bc40cbd2da028772d6ecd401`
- ELF SHA256：`c2e79d1f26949d180f1188392529af916234d0b622e008996788dd19c7765263`
- source/runtime identity：`f5a0606b38388fdba2de9e0cc3dbba6b1d201ea05e6aaae05caca75b08620c8f`
- qualification02 freeze SHA256：`75b279b4a63e9b1f2274e5b5f1bc99b63156f520b26eeff1f9786676c4c66e93`

构建 attempt01 只编译、未运行；独立审查要求加强位域前置 guard 后生成
attempt02。两个构建和两轮资格均保留原件与相应源码副本。没有 GPU、参数拟合、
性能优胜或编译后端 refinement 证明的主张。

## 复现入口

在仓库根目录的 Python 环境中，将冻结 Hepta checkout 的路径传给
`native_full.compile_kernel(hepta_root, fresh_build_directory)`，随后运行：

```bash
python -m tools.hcsn.phase_type_stem_20270101.qualify_native_full \
  --build FRESH_BUILD_DIRECTORY \
  --fixture codex-rs/hepta-neuron/fixtures/phase_belief_numeric_v1.json \
  --sequence SAVED_INDEPENDENT_SEQUENCE_FIXTURE \
  --output FRESH_QUALIFICATION_DIRECTORY
```

构建和资格目录必须为空。原始 fixture 的 SHA256、完整候选源、生成 HIA/Core/ELF、
oracle、驱动、参数域及 case inventory 都会在入口调用前冻结。任何修复必须产生
新的构建或资格目录，不能覆盖旧记录或偷偷更换已有 source/runtime identity。
