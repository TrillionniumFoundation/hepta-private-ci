# 原 c1b8 失败的静态计数定位：恢复版 v2

本稿重建环境重建前已完成的计数论证，使用新的文件身份。旧稿和旧计数文件当时只有本地摘要，未创建 Git 对象；读取旧 blob 均为 404，不声称恢复稿与旧稿全字相同。原科学源码、输入、失败 stdout、carrier receipt 已从不可变对象恢复并逐字节核实。新的 count_progress_metadata.py 只读取 JSON、ZIP 和原字节，计数 JSON 对象键并展开已审调用次数；不导入、AST 解析、编译或执行科学源码。

## 结论

原失败记录中的 checks=37590 严格位于 fresh_output_directory 的 need 入口之后、exact_Torch_version 的 need 入口之前。这个范围跨越输出目录创建、预算检查和 Torch 导入，不能再缩成“已经卡在 Torch import”。policy_entered=policy_returned=0 与此一致，排除了实际 policy 调用、模型装载和 ADMISSION 保存。

原 c1b8 已由 ROOT 核清为 FAILED、exit 1、unit 已停止、unknown_lifecycle=false。最初 RPC/SSH 超时的历史保留。正常 carrier 和完整原 stdout 确认最终失败，不能将最初客户端超时当作最终科学状态。

## 原字节与计数约定

validate_index3.py 为 48,773 B，SHA256 1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de。失败 stdout 为 523 B，SHA256 911335e58e892d885ffb249e79886a5afb0faf755027f8d81b2ca106e1a7673e。carrier receipt 为 9,049 B，SHA256 85e765d03dbd22ce99390666b9e7a0940b8bd2658ad3dc2c97f5a108ec877bf9。

need 先执行 COUNTERS["checks"] += 1，再检查布尔条件。parse 的 object_pairs_hook 每处理一个 JSON 对象键就调用一次 need，嵌套对象同样计数；producer terminal 最后一行被另行 parse，须单独计入。到 Torch 前不存在计数重置或减法。

独立元数据计数为 23,689 次 JSON 键检查；逐函数展开为 13,901 次结构检查；总计恰为 37,590。输入重复键或前置条件失败不能走到该位置；本论证使用固定原输入。

| 到达位置 | 该段结构检查 | 该段 JSON 键检查 | 累积 |
|---|---:|---:|---:|
| main 至 caller input 记录 | 11 | 84 | 95 |
| runtime admission | 18 | 0 | 113 |
| 16 个输入角色及总量门 | 82 | 0 | 195 |
| 原训练 ZIP 完整接纳 | 22 | 92 | 309 |
| 原 model/tree 与完整 checkpoint 绑定 | 2 | 0 | 311 |
| 固定 index3 candidate 接纳 | 69 | 540 | 920 |
| catalogue 前置与原 32 个 κ | 70 | 8,557 | 9,547 |
| 八个完整 catalogue | 8×1,703 | 8×1,802 | 37,587 |
| 八 root、64 public 终检 | 1 | 0 | 37,588 |
| output physical path 检查 | 1 | 0 | 37,589 |
| fresh output directory 的 need 入口 | 1 | 0 | 37,590 |

每个 context 的 1,703 次结构检查为 4+9×9+2+8+1+73×22+1。index3 的 69 次为 1+7+5+40+2+1+1+2+1+5+2+1+1。read_raw=3、read_pin=5、words=2、rational=2，包含嵌套检查。

## 37,590 的执行边界

局部源码依次为：

```python
path = physical(sys.argv[4]); need(not path.exists(), "fresh_output_directory")
path.mkdir(mode=0o700); OUT=path
budget()
import torch
need(torch.__version__ == SPEC["runtime_profile"]["torch_version"], "exact_Torch_version")
```

not path.exists() 在调用 need 前求值。计数增加不证明 need 已返回：信号可能发生于加一后、条件分支或返回前。允许区间包含最后一次 need 内部、返回转移、mkdir、OUT 赋值、budget、import torch，以及 import 返回后的版本比较到下一次 need 加一之前。因此 mkdir 成功、OUT 已设置、Torch import 已进入或已返回都未单独证明。

所有更早的 runtime admission、闭合输入表、原 ZIP、固定 index3 和八 catalogue 接纳已经走过。原 cgroup/affinity/nice/AS 门已返回，证明的是接纳时限制，不是 85 秒内每一时点的完整资源历史。

下一个 need 入口将计数增至 37,591，故可以排除其后的 thread settings、四个固定源码的 load_module、model.from_checkpoint、ADMISSION 保存和 policy 查询。不能扩展成“第三方 Python 初始化都未发生”，因为 import torch 本身仍在允许区间。

## 空产物和后续观察

原 stdout 为 Limited / self_alarm85_not_outer_watchdog，科学产物为空。异常处理先复制计数和 WRITTEN，再尝试保存失败 RESULT。save 首先执行 publication budget；其 wall 门为 80 秒，早于 85 秒 alarm。即使 OUT 已设置，失败 RESULT 仍可能在写文件前被拒绝。空产物不证明目录从未创建。

原 carrier stderr 的 service 90.128 秒、CPU 8.600 秒、memory peak 2.4M 不提供触发点栈，不能据此宣称 OOM、import 死锁、网络等待或具体安装问题。ROOT 后续独立只读诊断看到了 run_01 存在、七个科学文件缺失和原 unit 当前不存在；那是较晚时点状态，不重建原失败时点。当前机器资源空闲程度也不能追溯解释原 alarm。

下一项 import-only 诊断必须使用独立身份，保留原 Python 路径及 CPU0/nice15/1GiB/100%/继承 AS，记录 import 前后阶段与有限栈。它不读取模型、权重、候选或训练数据，不重试原 science，不更改原 85/90 秒预算。新诊断成功或失败都仅描述自身，不能单独确定 c1b8 历史根因。
