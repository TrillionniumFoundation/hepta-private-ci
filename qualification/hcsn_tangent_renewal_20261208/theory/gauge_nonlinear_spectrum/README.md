# 固定非零 α 的全频谱量化：预注册证书包

本目录将已封存 `gauge_nonlinear_generator` 的“足够小非零 α 存在性邻域”
推进为一个**固定 α=1/100** 的具体检验。方案与源码经独立静态审核后，唯一
一次预注册运行已经完成：三个根、两外支全频证书及中支失稳门通过，但物理
BVP 对照有一项未收敛，因此原始 `RESULTS.json` 的总体 gate **仍为 false**。
完整结果范围与负项见 `RESULTS_SCOPE.md`，没有重跑或调整科学参数。

固定参数为 `D=L=1,a=9/10,d=351/200,w=45/8,baseline=-5/2`，guard 为
`(-2,4/5)`，logit controller 时间系数 `50`，正 transmission delay `1/10`。
静态价值使用同一生成元、固定 `r=.3,c=2`。旧零漂移谱证书没有被当作这个
α=0.01 实例已经稳定的证据。本次针对非零 α 重新生成了区间证书。

## 首次执行结果

| 分支 | 隔离根 b 的近似值 | 实际 stationary rate J | DC gain `w Φ_b` | 首次证书结果 |
|---|---:|---:|---:|---|
| 低支 | −0.946515020971 | 0.276175107383 | 0.814496117155 | 171 段覆盖；loop 上界 <0.975660 |
| 中支 | −0.017364991063 | 0.441357334922 | 1.107111947939 | `C(0)<0<C(.01)`，有正实特征根 |
| 高支 | 0.500824110246 | 0.533479841822 | 0.797794786564 | 108 段覆盖；loop 上界 <0.945569 |

这些小数仅为阅读便利；根和 loop 的证明界保留为精确有理数。每个根区间宽度
恰为 `1/1511157274518286468382720`，且三个固定区间给出了 guard 内的完整
三根计数。两外支界针对实际 nonlinear generator，不能简化成原零漂移证书
在新模型上的复用。

独立 physical forward BVP 在 14/15 个固定 root/frequency 组合通过，成功项
scaled response 最大误差 `2.10e-13`。高支 `ω=16` 返回 status 1（达到固定
`max_nodes=5000` 限制，返回网格 2561 节点），scaled response 误差约
`0.1371032053`，边界残差约 `0.1133518591`。该项失败保留，所有 15 项均在
同一个原始 JSON 中。没有加密、重求、换初值或放宽 `1e-6` response 门。

原始结果 SHA256：
`5ebe16591591669592d147b6e71082be457dbc83de1be903a53c7474983f709c`。
首run记录 CPU `2.875353407 s`、wall `1.629868110 s`，版本 mpmath 1.3.0、
NumPy 2.3.5、SciPy 1.17.0。它不是速度比较或训练结果。

执行前的独立审核已核对数学、interval 实现与 physical BVP 符号。执行后的
独立只读重计完成 7,906 项 identity、根日志、有理界、279 段覆盖及保存的复数
response 误差检查；全部重计断言通过，总体科学 gate 仍为 false。该重计没有
重评 transcendental interval functions、重求根或重跑 BVP。原始 binary
interval tuples 与完整 collocation states 没有保存，因此导出舍入及 BVP
边界残差不属于可从本 JSON 独立重建的项目。详见两组 `INDEPENDENT_*` 文件。

## 证明与计算的分工

`CERTIFICATION_SCHEME.md` 给出独立于运行结果的数学理由：

1. 对此固定 α 和完整 guard 区间，真实 MFPT 的 `A=T_Z` 满足 `A'>0,A''<0`。
   这使 `Φ_b` 单峰，所以 stationary 方程至多三根。三个固定、互不相交的根
   括区间如全部成功隔离，就得到完整的三根计数。
2. 将 susceptibility 的分子分母同时除掉 `s=0` 的可去质量根，写成
   `χ=J Q/B`。`Q` 有实际 hitting-time 概率积分表示，`B` 有实际 cycle 时间
   积分表示，分别得到严格的大小界与频率 Lipschitz 界。
3. 用 `ε=.01` 的低频矩界、`[.01,64]` 每个完整频率区间的 outward enclosure，
   和整个右半平面 `|s|>=64` 的解析尾界，证明 loop modulus 严格小于预定
   `99/100`。负频率由实参数的共轭对称覆盖。最大模原理完成 RHP 内部排除；
   只检查有限频率点不能完成这一步。
4. 中支使用固定实区间 `[0,.01]` 的 characteristic 符号，寻找正实根的
   介值证据。它和外支的小增益排除是不同的判定。
5. 三根、五个固定频率的 physical forward BVP 独立核对非零漂移 response，
   包含 `mu' u`、moving-flux 和 reset jump 项。它是数值交叉检查，不是区间
   证书的替代品。

## 冻结内容与失败规则

- PROTOCOL SHA256：
  `28237aceaf11dd719733a89972db1f900e4ea9c6ea066dee80224da5705b9a55`。
- 三个根的原始括区间固定为 `[-1.2,-.8],[-.1,.1],[.4,.6]`；不扩区间换根。
- 精度固定为 mpmath **iv** 的 80 decimal digits。所有模型与区间端点由
  exact Fraction 进入 iv，不能把 binary64 根值包装成“精确输入”。
- 每外根细分深度上限 22、processed 上限 100000、accepted 上限 50000；
  固定标准决定是否细分，不因结果不通过而增加预算、调整 α 或降低门槛。
- 所有关键导出界通过 interval binary endpoint 精确转换，再按 `10^30`
  分母向外有理舍入。保存每个 accepted 区间及精确覆盖关系。
- 根、谱与 BVP 记录预先挂到输出对象。中途异常保留已完成部分、当前项和
  未执行项；非有限 BVP 结果明确记失败，不向 JSON 写入 NaN/Inf。
- 首结果通过同目录 `.partial` 写入、flush/fsync，再以不覆盖既有文件的
  hard-link 发布。若已有 first 或 partial 结果，运行在科学计算前拒绝。

区间证书依赖所用 interval library 的 outward-rounding contract，不是由
形式化 proof assistant 核查过的程序。证书失败可能表示保守界不足或有限预算
不够，不能自动改称动力学失稳；所有失败均按原协议保留。

## 复现入口

在本目录使用新的输出路径复现：

```bash
python certify_spectrum.py --output /tmp/hcsn_alpha001_spectrum.json
```

`/tmp` 仅为可替换的输出占位路径。脚本会先核对已封存父模型的 manifest、
theory 和 analytic core 身份，且不会修改它们。数值结果记录协议、scheme、
producer、软件版本与全部处理成本。原始结果只读，未来复现不能覆盖或改写
本次总体 false。

## 结论边界

三个谱/根 gate 已通过，而整组实验因独立 BVP 的一个负项仍未全部通过。
严格谱结论仅属于该具体 nonlinear generator、三个具体 stationary operating
points 的特征谱。它与父目录已有的正时延 global
wellposedness、finite-time Fréchet 和 frozen analytic readouts 属于同一模型族，
但不意味着任意初态收敛、全局非线性稳定、稳定极限环或优良训练条件数。
这里不进行 audio fit、历史 test 读取、参数扫描或训练速度比较。
