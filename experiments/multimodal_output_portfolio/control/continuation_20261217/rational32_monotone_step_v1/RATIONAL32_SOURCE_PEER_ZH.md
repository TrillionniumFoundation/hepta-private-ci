# Rational32 monotone 独立源码与边界审阅

结论：对 REVIEW_PACKAGE 1ba732648bef53d5c94287ecc3fbd9a164840edd 的冻结实现，未发现本次范围内的静态阻断；无需修改候选源码。本结论不是 Rust 编译、测试或生产准入结果。

## 原字范围

完整读取 core 3710af4a00da94ec6e82fb9f435cf82a7f3f44fc（226 行）、tests a4bb1d4f36a354197a411caf0ece7c8022fd5c4e（383 行）、新 lib 27c37e40095a78304653b75ba5ccb355280d40c6（235 行）及合同 c79baf05c6486b4ba27502c9ead0d0c09801a6ce（34 行）。八件作者载荷均由正常 Git 全字取回并独算 bytes/SHA256/Git blob。两处 lib 字面替换正反恢复全文件，净加六行；两新模块与旧源隔离。

完整读取旧 lib 229 行、Signed32 core c6952e1d… 206 行、Monotone core f9d10d72… 230 行和 Affine core 1504ec81… 400 行，核实际类型、调用和错误顺序。固定 c55ae4afb97681fba69ea9114c91cb8082e2d5ed 的 lib 前像正常取回同；两新路径及三个相关 nested AGENTS 路径正常 404。实际 Cargo 已含 pretty_assertions，未新增依赖。未把这些读取扩称当前分支全仓语义审查。

## 精确算术与接口

令 S=65536。每行先检查 1≤D≤2^96，再转换为 i128；父子分子用闭区间 [-D,D] 校验，无 i128::MIN 的 abs 风险。原生概率门确保 p≥0 且 Σp=S，因此每个累加前缀 |E|≤SD≤2^112；N=Σp·a−S·b 满足 |N|≤2^113，分母 SD≤2^112，均在 checked i128/u128 域内。返回 E、N 与 SD，未向 D 格或 Q32 再舍入；D=1 的半格测试实际保留 32768/65536。

真正的第一次数值评价仍是原 Monotone evaluator。费用、随机时长、概率和矩错误保持原优先级，含 μ=0 的未知费用也不放行。物理 μ>0、Γ=0 的行仍进入承诺求和。原生 receipt、四个未知误差 None 与 DENY_ALL 原样保留。

同公共 history 的别名比较全部 32 行分子与原 continuation，未用扣费后的 continuation 替代。BTreeMap 借用请求中的字节切片；新增逻辑不复制或修改请求。计数上限和总 history 4096 字节先于新增映射与摘要；行号和 successor_count 的缩窄转换受既有 ≤128 原子域约束。逐行 D 与分子进入输入身份，SD/E/N 进入证据身份，未因同值不同分母而遗漏来源。最大序列化请求 75444 字节、固定证据 1649 字节；这是字节表示界，不是进程 RSS 保证。

## 十个回归的实质覆盖

逐叶核对十个定义及实际 Rust 类型：原 receipt 与输入不变；62/75 位实际网格；P06 向下 Q32 假拒绝；零 tilt 物理义务；原 continuation 别名；32 行及 2^96 边界；非整格期望；形状/分母/分子/原子顺序拒绝；native 错误优先级和零概率未知费用；逐分母与声明公共资料的身份。子测试模块隐私、借用、Copy、数组推断、整数乘法及现有依赖在静态范围一致。没有运行这些测试。

独立从已保存 failed59 XZ 的 train_baseline/tree_00.json 读出 73 叶质量边际，精确聚为 11 组，count 总数 1024、Σcount·分子=0，与测试常量逐项同。分成独立 ±1 创新得到 22 原子，Q16 总质量 65536、均值 0、单位协方差；有理期望分子严格 0。向下 Q32 后的加权原始分子恰 −11008，期望为 −43/2^40。该 fixture 保留实际质量边际，创新与 dt=1 是新增解析构造；没有冒称保留原 H2 时钟、全部原公共历史或重新评分媒体。

## 独立原件与后续门

132 项独立纯文本/整数/保存数据检查全真：45 项源码身份与边界检查，87 项实际 fixture 检查。完整原件：
- STATIC_CHECKS 4a392f5cddb12ab8bb56ff2712dae1a422b0f921（23014 B，SHA256 14575b7136bceaa9bb70b09e2aaf91450ef0989281b3545ad411b4cc2ccb3d79）。
- P06_SAVED_FIXTURE e54c27e0a42b38d89196cc6975140db8fcc77eae（5575 B，SHA256 5f8e9c0605586e0adea64b53d2ccd511e884e2b8a534df83222028aa46d364f4）。

语义与历史摘要只是调用方声明绑定，不认证真实 hidden law、κ 来源、owner 权限或全局最优性。新接口没有扩大旧 API 的授权。保存数据整数/Fraction 运算已执行；未执行 AST、Rust、模型、solver、codec、exp/log、H 或 CI，未修改 ref。

下一 whole codex-hepta-ndu 工程门须在 ROOT 实际应用后的新固定 commit 上重新取源：保留旧 55 必需叶并加这 10 叶，合 65；不预填全 crate 测试总数。当前 Signed32 tests 格式后像 bbf0753042278d8203b6425af4f5583e02741786 应列入新源针。既有 194 通过仅属于旧门，不证明新 Rational32 或其后处理字节通过。
