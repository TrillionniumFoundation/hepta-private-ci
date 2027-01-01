# R7 唯一全时间资格：区间中间式拒绝

## 实际结论和身份

本轮唯一科学执行 **未通过**。科学源 `eec4948988c72c1082fa271c636d99f59db68a72`，最终包装 `a68c7eca1fbb4c5ba0c3cf34152c04081e05dbd3`。载荷 106316 B，SHA256 `51b604911a2df7fd7db401741e251df7c1df21897c3560bd6d2bfb5e0942cb05`。

首配置 μ=−1/5、δ=1/8 的第五频格 [2,4]，整格二阶 jet 触发 `ValueError('Complex rectangle may contain zero')`。前四格完整保留；第五格中心 ω=3 已完成，整格求值失败。初始频格未全部建立，**0 次细分、0 项全时间结论**；另五配置 not_started。

这是一个区间中间分母包围的拒绝，既不是已证明的真实误差超门，也不是完成积分后的 fixed_majorant_obstruction。不能用局部频格上界大推断真实误差大。原 R5 的 36 点对照与 R6 的全正状态小时间反例保持各自量词，本次均未重算。

## 云优先与唯一执行

请求 `hcsn-ctmc-uniform-r7-20261231-v1` 先 fresh 检查 Colab/Kaggle，再对非隔离 qiqian 正式 plan：

- Colab plan job `1a2cc9d9523-13a23-4ec9` 权威 failed/exit2，NO_READY_ACCOUNT / PROVIDER_RESPONSE_INVALID，明确提交前拒绝。
- Kaggle 三账户均 HTTP401；库存刷新返回的 remote_effect_unknown 原样保留，它不是本科学程序提交。旧 tomas UNKNOWN 持续隔离。
- 本 R7 云科学提交0；依照放行只做一次 ROG CPU 回退。原 job `1a2cca0aa63-13a23-4ef5`，幂等键 `hcsn-ctmc-uniform-r7-20261231-v1-rog-once`。
- 外层权威 succeeded/exit0 只表示包装结束。child exit2，science acceptance=false，最终 receipt acceptance=false；子进程与外层原任务均已确认终止回收。
- 科学 UUID `d9c48068-f64c-43c4-bdeb-7504528efe6f`，包装 UUID `b619cbb9-4015-47b0-8961-4a64998cfba0`。

provider 原响应文本、发起参数和终态在 results_v1/provider。u64 指纹保留原文本，没有经过 JavaScript Number 重编码。没有科学重试、参数搜索或追加原参考。纯保存数据读取为独立 job `1a2cca3b7c0-13a23-4f0e`。

## 已付计算和资源

| 项目 | 实际记录 |
|---|---:|
| 配置构造 / 尾界 | 各1完成 |
| panel | started5 / completed4 / failed1 |
| jet | started10 / completed9 / failed1 |
| complex_operation | started3174 / completed3173 / failed1 |
| real_operation / transcendental | 27040 / 198完成 |
| trig_term / constant_conversion | 3520 / 172完成 |
| π有理项 / 系数 | 80 / 66完成 |
| 原语 sanity | 6/6 |
| 自适应细分 | 0 |
| 新Gaussian参考 / 金融 / 路径 / CTMC网格推进 | 全0 |
| 科学时间 | 0.09111741700326093 s |
| 科学入口含结果写入 | 0.09527692198753357 s |
| 包装至归档完成 | 0.2704655239940621 s |
| 原件读取打包 | 0.001145356975030154 s |
| 保存数据独立算术核对 | 0.17077165599766886 s |

入口与包装包含内层时间，不能相加报总科学时间。准备、provider 检查/准入、工具传输和保存核对分别留账；既有 AST 与包装准备的成功/失败记录仍在 runner/PREPARATION_HISTORY.json。

实际 Python3.14.4、Decimal1.70、libmpdec2.5.1，科学精度48位。父地址空间上限256MiB、child1GiB，合计 **1.25GiB**，同CPU0；child CPU185/190秒、单文件64MiB。真实RSS与各自历史峰值另记，历史峰值之和不是同步峰值。180秒科学门、240秒含归档门、源与实际资源均通过，失败来自计算准入。

## 保存频格与精确源定位

完成格是 [0,1/4]、[1/4,1/2]、[1/2,1]、[1,2]，保留中心 Z/Z_s、整格 Z_ss、局部积分与请求序号。首配置 fresh 的局部积分上界约0.05489、0.12110、3.18466、184.29374；它们不是最终积分或空间误差，后续细分还没开始。

原错误记录不含完整栈或失败分母值。独立静态推导补足定位：raw_jets 在第一锚点 x=1/4 的
`a2/wd2 + ar*a1/wd3` 中，按左结合先形成 `wd3=(wd*wd)*wd`，随后最后一项取 wd3 的倒数。对于已冻结输入，该矩形必包含0，而此前 rho 分母、wd、wd2均严格排除0。完整有理夹逼与不依赖重跑的证明见 FAILURE_EXPRESSION_ZH.md。此定位是基于保存输入及源码的数学复核，不是假称原记录含有动态栈。

未来版本可以先严格计算 W⁻¹，再乘得 W⁻²/W⁻³；这只是等价表达式的区间实现修订候选，还需独立冻结/审阅。本次未改原源、q、Ω、门或预算，未执行第二面板。

## 原件、核对与导航

- results_v1/raw/science/RESULTS.json：33431B原件，SHA256 `31ce37de18af2f2aa3e4611fafbb0084eeb6cad3c9e7bdc2d66c78a5739f9ffa`。
- results_v1/raw/science/EXECUTION_RECEIPT.json：科学身份与失败终态。
- results_v1/CTMC_UNIFORM_RECEIPT.json：最终资源、原件、归档和失败门。
- results_v1/CTMC_UNIFORM_RESULTS.zip：18040B，SHA256 `887914b7264bb6a45f2fe1c6a850bf0484a55b60e6be1f221e5e4c74394a1534`。
- results_v1/raw/：原ZIP全部11成员逐字展开，含子程序、stdout/stderr、资源握手、阶段及最终记录。
- results_v1/SAVED_INPUTS.json、verify_saved.py、SAVED_DATA_REVIEW.json：纯保存数据核对13/13通过，**科学 acceptance 仍为 false**；不导入模型、不新增区间/金融/ODE/参考。

复现保存数据核对时，将 SAVED_INPUTS.json 与 verify_saved.py 复制至新的空目录，再执行 `python3 -B verify_saved.py <该目录>`。它重建原件并产生独立计时/自身SHA，不重跑原科学。源码冻结时的 README/STATUS 保持原字节；本页及 CURRENT_STATUS.json 记录实际终态。
