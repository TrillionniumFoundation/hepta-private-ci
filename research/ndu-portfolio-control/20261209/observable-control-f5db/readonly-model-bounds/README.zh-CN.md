# 两个固定生成器的只读参数界

`read_bounds.py` 读取已经封存的原ancestor MODEL.pt与candidate1801 FINAL.pt，输出每个已执行generator字段的min/max/maxabs，以及每个Linear的精确有理数 `fan_in*maxabs` 行L1上界。只使用 `torch.load(...,weights_only=True,map_location="cpu")`，从先验固定SHA核验过的同一字节串加载；没有不安全反序列化回退。

程序不构造模型、不调用encode/core/decoder、不运行autograd或optimizer，也不生成创新。原checkpoint含Adam payload时只随安全加载读入，不创建optimizer或恢复其状态。运行前后比较实际CPU全局RNG状态。结果不输出私有权重数组。

## 身份链

原ancestor完整state的SHA是 `7c740314…`，不是导入后完整模型的 `c6bdc064…`。原导入程序会以seed0初始化三组新controller heads；固定shared+STOP不用这些heads。为保持0构造、0RNG，本程序从已经封存的RR FROZEN.json读取原导入回执，核验原完整state、排除三组head后的 `d889b537…` generator，再按原规则精确转CPUfloat64并核验 `31e428b4…` generator。它通过原回执连接到已资格的c6bd模型，不假称重新计算了其新heads。

candidate1801直接核验完整model SHA `c4b12b98…`、120步和原run_id。两者需要相同的width32/depth1/dual/direct配置及所有执行字段。除被明确排除的三组unused heads外，全部generator字段都会产生聚合界；raw字段中的buffer不会漏掉。

## 后端记录

结果记录实际Torch版本、git_version、CPU capability、编译配置，流式hash已安装的CPU/Python动态库及可用随机实现头文件，并从实际LayerNorm安装源码AST读取默认eps。记录wheel RECORD的hash。只有这些信息与官方exact commit实现相符时，后续分析才可使用相应normal算法性质。

本步骤不声称已证明Gaussian支持界、PRNG内部终止、原生函数ULP误差、旧law所有guard都通过或模型的完整totality。有限公共输入NPZ的支持界另行只读；这里仅处理固定模型和安装后端。

## 已完成的两次独立只读运行

正式主门完成后，两次已授权的独立AI395只读任务均已实际成功；原生回执均为 `succeeded`、`exit_code=0`、输出完整持久保存，stderr为0，无自动重试。结果中的实际全局CPU RNG前后相等，两次均为0模型构造、0forward、0autograd、0optimizer更新、0新alpha。

|步骤|原生job|完整结果SHA256|
|---|---|---|
|全部55个generator字段与实际backend聚合|`1a25bdc9542-e37d-23fa2`|`f7259a3472d036518a7815ff5085b825cad9346121c7ae00445c6e558ffb5b67`|
|三媒体末层精确逐行L1加对应bias|`1a25be5708d-e37d-2402c`|`d2beb6d2ddb1962852c03d98478bce9321a4dc82fbdc6715e4ca39f10ab2e648`|

原结果分别保留在 `RESULT.json` 和 `exact-row-l1-execution/RESULT.json`，各自原生终态为对应目录的 `NATIVE_TERMINAL.json`。第一步脚本SHA为 `a4d517853fb8ef5549a1ce9c0947300b575bbda53fa40265e9810bb4b4dd2f28`；第二步独立 `exact_row_l1.py` 的SHA为 `fcba0d80c0660247a0e3da4f04bd0f6bd5ccce8297a54d954cee761092ee13d7`。第二步再次核验原checkpoint和generator身份链，未改第一步代码或原结果。

精确行和给出的ancestor image/audio/video实数mean界为5.70332/4.78846/7.92198；candidate为5.68114/4.80494/7.90587，全部小于原守卫32。这里只排除了实数末层幅度问题，尚未将原生matmul误差、v5 CDF/transport守卫或完整totality认定为已证；后续精确区间推导位于同级 `old-law-reachability-f5db/`。

`SOURCE_CHECK.json`保留为执行前原资格记录，其当时README原字节归档为 `README.pre-execution.zh-CN.md`；不改写历史source检查来伪装当时已完成远端运行。当前README和两次实际结果由 `POST_EXECUTION_READBACK_CHECK.json`重新绑定。

## 原已授权独立运行入口

Root已授权在正式主门完成后执行本项0forward读回。该授权不包括修改已结束主门、其候选或统计额度。由runtime另封源并在独立输出目录执行：

```text
/home/qq/.venvs/rocm10/bin/python read_bounds.py
  --frozen /home/qq/HeptaRuntimeTasks/ndu-rr-constrained-training-b388-ai395-v2/freeze/FROZEN.json
  --output <新的独立读回目录>
```

脚本只创建一个新RESULT.json；既有输出目录会拒绝。上节列明的两次原生成功回执和完整结果是本次实际执行证据；此处入口只供复核，不表示再次运行。
