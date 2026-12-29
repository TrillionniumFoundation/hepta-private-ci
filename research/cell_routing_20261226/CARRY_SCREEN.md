# 两阶段预算的全量原生回放与单目标持久化

[预登记](CARRY_SCREEN_PLAN.md)固定在 ae49418227129bce358f5086a5481a498543a76b。固定输入为 9198f5a 的 [60 个条件策略](../../experiments/multimodal_output_portfolio/conditional_ndu_control_20261229/results_qualification_v1)、32 个固定随机策略和 [8 种预算](../../experiments/multimodal_output_portfolio/ndu_budget_rounding_20261229/PRE_RUN_PROTOCOL.json)。训练步数为零。仓库内的策略文件为压缩数组，完整 2,315,720 字节资格报告在原运行端，与清单 827d67f6… 相符。

[独立重建](carry_plans.py)在原始二进制有理数上重做保守取整。最大余数法另按原 binary64 运算顺序、稳定的同分顺序重建。两种整数表与原始归档逐行匹配，[包括 40 处后期微量超支修复](carry_archive.json)。预设 32 个随机策略不是新增的学习样本。

## 运行记录

两版共享库沿用 [首批试验的版本与来源](HIA_CARRY.md)。初次在一台 Linux 主机测试时达到 850 秒上限，第一版选择已完成 1,472 条，第二版部分完成。保留该目录，不拼接部分结果。下表来自另一台 Linux x86-64 主机上从空目录开始的完整运行，Python 3.12.3、SQLite 3.46.1、NumPy 2.3.5。[原生调用及账本程序](carry_screen.py)在两版分别执行，所有数值记录相同，只存[一份汇总](carry_screen.json)。

|每份镜像|已核对结果|
|---|---:|
|全分支测试，首笔及后续|1,472 + 5,888|
|首笔实际余额小于原预算|805 / 1,472|
|另起进程写入首笔，进程退出后选择一次|1,472 + 1,472|
|四种目标分别选择|368 / 368 / 368 / 368|
|选定目标后余额仍为正|1,046 / 1,472|
|不同连接竞争后恰有一个目标落库|32 / 32|
|提交前终止子进程，重新打开后未见该写入|1 / 1|

**每次选定只执行一个分支。** 预设目标由序号确定。子进程不做选择。重试相同请求时返回既有结果，不再调用余额函数。相同引用搭配不同计划、缺失计划、超预算、错误返回和不同已选目标全部拒绝。错误返回使用测试桩。退出对照在独立事务中显式写入然后退出，不冒充真实断电。试验仅覆盖本机 SQLite 的写入与恢复。

[持久化实现](carry_book.py)把整张支出表绑定到唯一引用。BEGIN IMMEDIATE 使两个写者串行通过“读状态、核对、调用纯函数、提交”，更新另带未选择条件。重开时从初始额度和选中支出重验守恒。允许应用再次提交同一请求。若掉电发生在调用与提交之间，纯函数仍可能再执行。外部工具的副作用需要另行处理。数据库未承担身份认证、授权撤回或真实资源计价。

## 核对结果

[标准库复核](carry_screen_check.py)不读原始长报告，不导入宿主、NumPy 或路由器。对固定摘要的 736 × 5 × 4 数组，分别乘预算还原整数，再以回除核对字节表示的数值。在最大预算小于 2³² 时，双精度存储与乘法的误差远小于半个整数。按不同扣减顺序重建全部轨迹和逐笔选择摘要。与 [首轮 100 个事件](carry_results.json) 完全一致。普通及优化模式的[核验输出](carry_screen_verified.json)相同。该复核只检查数学一致性和来源，无法代替重做动态调用或并发测试。

* 736 个计划中两法首笔支出向量相同 319 个，首笔与实际选中支出向量均相同 87 个，全部五行相同 86 个。
* 首笔余额的向下取整值高于最大余数法 417 次，其余 319 次相等。四种后期结余逐一比较，2,593 次较高，351 次相等。最大额外结余为 8 个服务单位。
* 保留更多余额不等于提高效用。原连续效用近似比较仍为向下取整 217 个更好、400 个更差、119 个在容差内。没有把这项结果当作实际训练、消费、PoUW 或生产授权。

## 事后推导，余额差 8 是可达到的上界

取预算 $n$、四项首笔份额 $a_i$、一种目标的四项后续份额 $l_i$，全部非负。令 $r=1-\sum a_i\ge0$，$\sum l_i\le r$。保守取整首笔余额 $A=n-\sum\lfloor na_i\rfloor$，后期余额 $F=A-\sum\lfloor nl_i\rfloor$。

比较方法在首笔的四项及保留项中分配完 $n$。每项必须取得对应精确配额的下整或上整，记保留金额为 $K$。第二次把 $K$ 按各项 $l_i/r$ 和闲置项 $1-\sum l_i/r$ 分完，仍要求各项在上下整之间，闲置项金额为 $H$。$r=0$ 时合法配额要求 $K=0$，所有后续份额均为零。最大余数法在精确算术中满足这个条件，下面不需要对余数的同分排序作额外假设。

首笔每项至多多分一份，故 $0\le A-K\le4$。若 $K\ge nr$ 且 $r>0$，每项后续支出至少为 $\lfloor nl_i\rfloor$，于是 $F\ge H$。若 $K<nr$，则

$$
H\le\left\lceil K(1-\sum l_i/r)\right\rceil
\le\left\lceil n(r-\sum l_i)\right\rceil\le F.
$$

末个不等式来自 $F$ 为不低于实际连续结余的整数。

为得到上界，把 $F-H$ 写成首笔多分额 $A-K$ 加四项后续多分额的和。若 $K\le nr$，每项后续最多比 $\lfloor nl_i\rfloor$ 多一，合计不超过 8。若 $K>nr$，$A-K<4$，故首笔多分至多 3。后续多分的总数为

$$
K-H-\sum\lfloor nl_i\rfloor
< 1+(K-nr)\frac{\sum l_i}{r} + \sum(nl_i-\lfloor nl_i\rfloor)<6.
$$

第一步用闲置配额的下整，第二步用 $K-nr<1$ 和四个小数部分。该项为整数，至多为 5，故 $0\le F-H\le8$。同一论证将首笔和后期项数换成 $m,p$ 时给出 $m+p$。

预算 8、每个首笔和后续份额均为 $31/256$ 时，保守法全部取零，余数法两阶段各给四项一份。结余分别为 8 与 0。这也说明即使每一项单独向下取整误差小于一，也不能把两阶段总损失上限写为四个单位。

[精确分数核验](carry_bound.py)对每个方案同时检查首笔五个配额、每个后续的五个配额，并用精确余数重新排序。此前浮点输出与精确分配在 736 组完全相同，没有越过上下整界。达到上界的后续共有四个，详见[分布和构造](carry_bound.json)。这不保证任意浮点输入的实现都满足精确配额。若要用于运行时，需用精确分配或另做逐次配额校验。

## 复现

在本目录运行，首次静态复核无需长报告和共享库。其后需要 NumPy 和已有原始输入。LONG 指向与 RETAINED_ORIGINALS.json 匹配的原报告。LOCAL_SO、SAVED_SO 为[上一步](HIA_CARRY.md)的重建版与留存版，执行前核对固定摘要。程序会创建新目录，拒绝覆盖。

```bash
root=../../experiments/multimodal_output_portfolio
prior="$root/conditional_ndu_control_20261229/results_qualification_v1/CONDITIONAL_POLICIES.npz"
data="$root/ndu_budget_rounding_20261229/results_rog_v1/results/ROUNDING_POLICIES.npz"
python3 -ISB carry_screen_check.py "$data" | cmp - carry_screen_verified.json
python3 -B carry_bound.py "$prior" "$data" | cmp - carry_bound.json
python3 -B carry_plans.py "$prior" "$data" "$LONG" | cmp - carry_archive.json
out=$(mktemp -d)
python3 -B carry_screen.py "$prior" "$data" "$LOCAL_SO" "$SAVED_SO" "$out/run"
python3 -B -c 'import json,sys
def get(p): return json.load(open(p))["per_image"]
if get(sys.argv[1]) != get("carry_screen.json"): raise ValueError("replay")' "$out/run/carry_screen.json"
```

长报告比较记录包含 NumPy 版本。检查数据库内容与原生轨迹时只比较 per_image，另保存运行环境。两个硬件环境均属于同一操作者。
