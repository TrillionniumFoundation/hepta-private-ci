# Rank2-direct candidate：独立 stored-real 严格审计通过

新 rank2-direct candidate 的六组目标概率均严格证明达到 0.9，六组均为
严格 argmax。新候选是独立的已封存 candidate；本轮只做一次只读审计，
没有修改原 joint candidate、新 candidate、原 source 或原审计目录。

## 身份与资格

新候选 NPZ SHA-256：
`c36b6eeebbf7afc50bd5266cfb14bb3a2d82b7abbe5e12cd78dc7c411a115ca3`。
它来自上游唯一一次构造，source freeze 为
`aa51c2bedd749207e7a966842b0db600cdf4b53dd568f7857ee5b91567f4ce6d`。

本轮独立 adapter freeze 为
`75151515e8a1181508a10a7add3ccd7e071a008b5bc587298830f935f1585b22`，
覆盖 16 个 source、protocol 和 qualification 文件。新 adapter 的 **10/10**
合成控制真实通过；原 core 的 11/11、support 的 9/9 资格只在 imported
source bytes 与其成功记录一致时复用。新候选数组在 adapter 冻结后才加载。
数据此前已曝光，这不是盲测或 holdout。

审计绑定 **77 项 binding keys、75 个不同路径**；两对 alias 分别是原
input manifest 和 protocol 在 source manifest 中的别名。所有绑定字节
前后一致。三份 NPZ 数组成功加载：原 input、原 joint candidate、新
rank2 candidate。原 analytic 等文件另作哈希绑定，不能把“三次数组加载”
误当全部文件读取工作。总逻辑/物理 I/O 字节未独立计量，均记录为 null。

## 六组严格概率

下表端点向外取整到小数点后 18 位；实际 admission 比较使用精确有理数。

| 组（从 0 开始） | 目标概率下界 | 目标概率上界 | p ≥ 0.9 | 严格 argmax |
|---|---:|---:|---|---|
| 0 | 0.900979153654715487 | 0.901020607111658616 | 通过 | 通过 |
| 1 | 0.900979187035826080 | 0.901020640480329952 | 通过 | 通过 |
| 2 | 0.900979275267916126 | 0.901020728679540872 | 通过 | 通过 |
| 3 | 0.900979260546621048 | 0.901020713963731592 | 通过 | 通过 |
| 4 | 0.900979111831075781 | 0.901020565303604219 | 通过 | 通过 |
| 5 | 0.900979024230145244 | 0.901020477735317597 | 通过 | 通过 |

选中行实际 preactivation 的最小值严格包围于
`[5.999999854799493663, 5.999999855085143493]`，通过预定 admission
floor 5.5。逐项 F64 加法统一误差上界位于
`[0.000000000142824914, 0.000000000142824915]`。

原 analytic Y 的 design floor 6 结果仍为 **false**。其 bound construction
record 的最小值包围于
`[5.999999999999996447, 5.999999999999996448]`。本轮没有重新生成 Y，
也没有用 5.5 admission 重标记原 floor 6 失败。

## 物理字段与精确范数

整个 head 与原 joint candidate **逐位相同**。相对原模型，仅 base W1
的 586,752 个 F32 words 和 base W3 的 764 个 words 改变；八个其他字段、
body 前四行和 head 前四个系数保持原字节。新 body 相对原 joint candidate
另有 149,636 个 words 不同，因此两份候选不能混作同一字节对象。

| 项目 | 严格下界 | 严格上界 |
|---|---:|---:|
| body 更新 norm | 41.204039776322363956 | 41.204039776322363957 |
| head 更新 norm | 27.019673505965218650 | 27.019673505965218651 |
| 联合更新 norm | 49.273072263232321155 | 49.273072263232321156 |
| body 更新 / 原物理 body norm | 2.104551177579272256 | 2.104551177579272257 |
| head 更新 / 原物理 head norm | 64.874105318058393940 | 64.874105318058393941 |

物理原 body/head 均包括原 LoRA，平方范数采用精确 dyadic arithmetic，
开方及显示向外包围。联合 norm 为 body/head 更新平方和的平方根。

与已严格审计的原 joint candidate 比，新 body 更新 norm 增加
`[0.000000053897050083, 0.000000053897050085]`，联合更新 norm 增加
`[0.000000045070788019, 0.000000045070788021]`。这些正差由两份严格
区间的端点直接相减得到，没有重跑任何模型。因此不能宣称本次范数更小。
两份候选的概率区间互相重叠；虽然某些下界数字有差异，这不足以排序其
真实概率或证明质量改善。本次证明的是同一阈值上的有限可行性。

## 本轮实际计算与成本

本轮完成 **6 个实际 interval graph groups**，并实际执行：

| 类别 | 次数 |
|---|---:|
| Selected F64 乘法 | 24,643,584 |
| 独立 selected F64 加法 | 24,643,584 |
| Selected 单边 GELU 尾界 | 32,088 |
| 未选行 exact base 乘法 | 129,024 |
| Exact A1 projection 乘法 | 64,512 |
| Exact B1 combination 乘法 | 336 |
| Rational GELU 求值 | 168 |
| Selected exact head 乘法 | 32,088 |
| 未选行 head interval 乘法 | 168 |
| 指数端点求值 | 84 |

本轮新增 candidate、优化、native Torch forward、packet decode、F64
reference groups 全为 0；这些零值不抹掉上述真实区间计算。
上游构造的一个 candidate、六组 F64 reference 和 71 次 receiver 调用
仅作为已封存证据绑定，未在本轮重做或重复计入本轮成本。

完整 audit child process 的 wall 为 **17.724092865999864 秒**，user CPU
为 7.747161 秒，system CPU 为 0.609305 秒，合计 **8.356466 秒**，peak
RSS 为 **94,440 KiB**。退出码 0，无超时。嵌套的 audit wall/CPU 不再
相加。此次 source/identity 范围和调度条件与原审计不同，不能据两次耗时
直接作算法速度比较。

本轮 10 项 adapter qualification 的完整 child wall 为 3.368477215999974
秒，CPU 为 3.064727 秒，RSS 为 68,660 KiB，另有独立 receipt。它不读取
真实 NPZ，也不计成新的真实 candidate 或 interval graph group。

## 证据与结论范围

- 公开结果 `actual_v1/audit/RANK2_STRICT_PUBLIC.json`：
  SHA-256 `4d25578c8b842a433cd5b2a9f3a4f0b7173ba837193f386019ef085135bdd3f3`。
- 完整 child receipt `actual_v1/RANK2_STRICT_OPERATOR_RECEIPT.json`：
  SHA-256 `72f9651204d46667e7dcb9ad14ae2fff8ba0eacadbd1aaafd8fafeb9162f96e3`。
- 私有 witness：197,219 bytes，0600，SHA-256
  `d6c065ea6fc1d5ae7472495de1846bd59c32cf3e882aa48c1106bb12c8646dc5`，
  只进入私有 Library 证据，不写公开 Git。
- `POSTRUN_INTEGRITY_V1.json` 记录两候选严格 norm 比较和私有 witness 校验。

本次闭合了新 rank2 candidate 在 captured F32 H1 上的 stored-real
概率、argmax、十字段身份、原 joint head 复制和精确物理范数。
没有证明重新计算 encoder/LayerNorm、native 应用字段、完整生成路径、
自然总体泛化、全参数唯一恢复、全局最优或真实多主机去中心化效率。
Packet 重建和实际字节成本的证据来自独立上游实验，本轮只核验其封存身份。
