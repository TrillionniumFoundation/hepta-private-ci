# 费用区域 v1：冻结合同、复现与状态

本次真实 Colab CPU 资格为 127 / 127，通过一次执行完成。完整原件保留于 colab_validation/science_bundle.tar.gz；原始 RESULT、区域、区间和公开回执另行解包，便于审阅。

## 文件布局

- 上级 cost_region.py 和 qualify_cost_region.py 是规范维护源码，共 389 行。
- 本目录 INPUT_MANIFEST.json、PROTOCOL.json、MANUAL_BASELINE_HALFSPACES.json 和 head_inputs/ 是冻结合同与四份真实原头。
- manifest 中的相对路径以原始归档的 frozen_input/ 为根。精确资格复现使用归档内的完整 10 文件输入；合同不改写为当前目录布局。
- 原 integer_odds.py 继续使用上级既有文件，SHA-256 必须为 ebe5b2d5c9a2326a1ce05cd688f89334099a8c0adf53fa246d421981fefe46e0。
- 原始归档包含 23 份科学产物，包括全部调用流水、原头、四个端点头及其 36 行 forward；压缩包中的这些原件完整保留。

## 从原始归档复现

在仓库根目录执行下面的命令。它创建新的临时目录和结果目录，使用标准库完成一次资格；上限与原实验一致。此文档命令没有在发布暂存步骤再次运行。

```bash
set -eu
task_archive=tools/hcsn/multi_observation_integer_odds_20270101/cost_region_v1/colab_validation/science_bundle.tar.gz
printf '%s  %s\n' cddd7c20a9e16e753f327929e2d139e6086fd832fc18945ace979fc76a728b1b "$task_archive" | sha256sum -c -
task_replay_dir=$(mktemp -d -t hcsn-cost-region-v1-XXXXXXXX)
tar -xzf "$task_archive" -C "$task_replay_dir"
cd "$task_replay_dir/frozen_input"
timeout 180s python3 -B qualify_cost_region.py --manifest INPUT_MANIFEST.json --output-dir replay_scientific_result
```

驱动会在导入科学模块前检查 9 个依赖的角色、相对路径、大小和 SHA-256，也会检查其自身身份。输入 manifest 加上所列依赖共 10 文件、65,618 字节。重复运行应重新创建目录，不覆盖原始 evidence。Python、日志和耗时可能不同；数学检查使用精确有理数，不要求新 RESULT 与旧 RESULT 全字节相同。

## 适用范围

要求原头通过完整加载验证、源内部 I 非空、当前效用严格等于 cache.source_task.utilities，观测律、先验、整数赔率格和通道顺序固定。区域是“新包络包含于旧 I 且旧见证通过完整 Bellman 检查”这一缓存准入合同的必要充分费用域。它不是所有可能新策略的最大费用域；运行时位宽、序列化和算术预算另行适用。

坐标截面保留全部约束、绑定端点与平局。端点规范策略可以变化，源 H/M 仍属于原见证；不能把源 M 重标为新规范策略的实际占用或唯一梯度。空 I、改变源效用以及失效准入会明确拒绝。

## 科学与操作证据

原执行使用 Colab CPU、CPython 3.13.18，仅标准库；科学 wall time 0.26669107099996836 秒，CPU time 0.265436978 秒。实际 40 个 Budget 的 linear_solves、policy_evaluations、cache_generations 全部为零；11 次异常均是冻结协议的预期拒绝。算术验证确实执行且记账，没有重做旧 oracle。

该请求最终 COLLECTED，同一自有 runtime/kernel 已 released，释放 effect confirmed。HeptaRuntime 是编排者，process_local_cpu 是 Colab 执行进程的设备标签。旧 arbitrary-prior v3 的未知请求独立保留。

THEORY_ZH.md 保留冻结前推导原文，其“尚未数值执行”描述成文时点；当前资格状态以 STATUS.json、colab_validation/scientific_result/RESULT.json 原件和 RECEIPT.json 为准。独立审阅的精确版本与后续冻结差异见 independent_review/REVIEW_SCOPE_ZH.md。

