# 动态 entropic 恒等式：固定算术检查计划

状态：首跑前冻结；没有执行 AST/import、检查、模型、策略、训练、CDF/LP 或旧求值器。
只检查文稿的有限精确算术，不验证总体law、全部定理假设或实际神经收益。

## 冻结源与输入

- 理论：9a43af759b52220bc1639f5752df8227f47b84f7。
- check_dynamic_entropic_identities.py：f893e7bfae41d5840f72b3dd6430fd02db515e91。
- 源SHA256：a654233835bf2b4e9487a33992598a630a9cec09029f04cfad68bba1938ec642。
- 全部常数在源内；不读随机种子、模型、之前结果、网络或可变数据文件。
- 标准库仅 argparse/hashlib/json/fractions/pathlib，不依赖NumPy/Torch/Decimal/Rust。
- 非整数全用Fraction，不调用exp/log或近似CE；log排序由严格单调与正整数幂等价处理。

## 恰七组

| 组 | 固定精确对象 | 目的 |
|---|---|---|
| discount_reversal | 65536>52488；4096<5000 | eta单位协变与错误常数规则翻转 |
| compatible_bank | 原2路径/tower的Z1；重拼4路径Z25/16 | 共同bank与history丢失 |
| prompt_aggregation | Z3/4、Z²9/16>1/2 | pooled不同于平均条件CE |
| potential_shaping | 3步delta/phi，43/80→27/80 | terminal一同调整才telescoping |
| completion_time | 吸收3/8，错误延后贴现0 | 完成时点与D冻结 |
| physical_vs_lottery | 权重前后payoff、对冲Z1/彩票Z5/4 | 信息时序及物理组合 |
| affine_units | R0/2，a2,b1，Z5/8→5/4 | eta/offset单位恒等 |

没有新增teacher/natural cohort、sample、策略选择、参数搜索或统计检验。

## 唯一执行与输出

建议ROOT复用既有短stdlib有界入口：1CPU、CPU5/6秒、whole10秒、AS128MiB、文件上限256KiB。
这只是建议，checker不自行实施OS限额；实际父记录命令、解释器、资源、clock、exit和全部原件。
不用子进程或旧门；不适应性重试/放宽预算。OUT须不存在且父目录已存在：

~~~text
python3 -I -B check_dynamic_entropic_identities.py --out OUT --expected-source-sha256 a654233835bf2b4e9487a33992598a630a9cec09029f04cfad68bba1938ec642
~~~

唯一报告OUT/checks.json≤32768B；stdout一个小摘要。成功需7组、源前后SHA一致、exit0。
candidate_accepted=false、production_authority=false始终保留。
组函数完整返回后才入报告；正常异常保留完成前缀和错误类型/消息，不补造未完成组。
参数/初始身份/建目录失败在report之前，或发布失败/OS强杀时，不承诺子报告；ROOT保留stdout/stderr。
pass不证明IID、全局最优或生产误差已闭合，不回填None/false。
不import population/exact-interval/finite-monotone/Rust，不复跑原8成功/26拒绝，也不改旧85/90/TT/Natural36证据。
