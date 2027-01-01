# 固定 Pythia Provider：新增有限边界控制协议 V1

## 状态与唯一对象

状态为 SOURCE_ONLY。此协议和 control 只准备，尚未执行 Python/import/AST、控制、checkpoint 解码、模型 forward、旧 gate query、旧 NPZ 或任何旧资格。控制对象是本包 prepared/workers/weight 的 18 件 Python 及固定 profile；原 Runtime 与旧科学源码均未就地修改。测试源码为 controls/test_pythia_field_boundaries.py。

完整 package-map 摘要为 `7ab1562baaaf307ba7fe6407259543e922a20a5ed13590cba8f1ff2c533faafc`，按原 Runtime 的 `digest({相对 Python 路径: SHA256})` 计算。profile 21,824 B / SHA256 `a4bab45de3e252b5e841002dfd3f9500f54d3f07b1154e85a96dfb04427b65df` 独立固定。脚本执行前后检查全部 18 源和自身 SHA；不是仅检查新模块。

## 1. 环境与启动

只在 Root 全文审阅并明确准入后的一个新独占目录执行一次。解释器必须满足 profile 中 Python 3.13.18、x86_64/little-endian 与五个精确 package 版本。该检查使用标准库 metadata，先于本控制导入 Torch。控制不安装或降级依赖，不降低软件门以求通过。prepared Python 与 profile 仅按冻结字节物化，不下载真实五资产。

未来命令形状（本文件不是启动请求）：

```text
<qualified-python> -I -B <frozen>/controls/test_pythia_field_boundaries.py \
  --worker-root <frozen>/prepared/workers/weight \
  --out <new-owned-directory>/controls
```

调用方必须创建独占父目录，并确保 out 尚不存在；脚本自己 create-only 建 out。所有合成文件、原 JSON/张量/原字节工件只写到 out。源码目录不写；-B 禁止 pyc。不得把真实 checkpoint、旧 NPZ、真实 gate body 或旧 query 文件放入测试输入。固定 profile 中只读到的是已发布摘要，不是模型张量。

## 2. 固定八组及独立预期

| 组 | 实际待调用接口 | 预先手写的判据 |
|---|---|---|
| 1 | RequestBudget.begin/event | [1,2] 是 2 positions/1 example；错误 generation、bool token、累计 positions 与第二次超 attempt 分别拒绝；正常 owner timeout_ms=120000 被接收；最终九计数与字面 dict 相等 |
| 2 | merge_retained_budget | 完成计数 max 合并不归零；poison 不复位；binding 不同、returned 超 invoked、bool 计数拒绝 |
| 3 | read_exact | TEST_ONLY 固定 bytes 完整返回；错 SHA 拒绝但已读字节计入；symlink 在 open 前拒绝；returned bytes 与 validated 次数明确不同 |
| 4 | ArtifactStore.put_bytes | 50,304 个 F32 1.0 的 201,216 B 原件逐字保全、原 SHA 与实际 ref 一致；非法扩展名拒绝 |
| 5 | HeadTransaction + synthetic Module | 手写 128 维 embedding；完整 50,304 行 Linear；只有 3 个非零 candidate 元素 2/3/4；正 hidden route1、负 hidden route0；完整 logits bytes 与独立 literal 相等；每次 body/head 恰一；全部 76 字段恢复 |
| 6 | 同一 engine 的失败收尾 | body 后普通异常、head 前蓄意修改 aux 的状态门拒绝；保留原错误且 76 字段与 hook roster 均恢复 |
| 7 | strict_state_copy | 自制 76 字段输入仅 embed_out→lm_head 唯一 rename 成功；空 roster 与其他 head 名称拒绝；不是实际 checkpoint SHA 正路径 |
| 8 | 真实 Session/ArtifactStore + TEST_ONLY InterfaceDouble | lease 覆盖 prepare、一次 stub forward、原 Session evidence、最终 generation receipt；显式退出后 released，1 example；不假装实际 Pythia loader/Provider 正路径 |

所有预期 raw bytes/常数来自源码中的 `struct.pack`、零字节与手写标签，不由待测函数的返回结果生成。full-head 50304×128 是形状接线的必要部分；synthetic body 仅 3×128 embedding 加 74 个单元素 aux，从而有恰好 76 个 state 字段。这个夹具不等于任何预训练模型。

总计固定 4 次 synthetic body 调用：2 次正常 full-head 返回，1 次 body 后失败，1 次 head 前状态门失败；另 1 次 InterfaceDouble.forward 返回手写 [1,2]。真实 checkpoint 加载、真实 gate query、tokenizer encode/decode、训练、旧 suite/旧模型/旧 NPZ 均为 0。不另加随机例、搜索、自动重试或梯度验证。

## 3. 有限预算与成本

子进程主动设置 CPU soft30/hard35 s、AS8 GiB、单 CPU affinity、nice至少15、FSIZE8 MiB/件、NOFILE128、CORE0、alarm60 s；若外层限制更小，只下调不放宽。Torch intra/inter-op 均1线程。源码 18 件每件至多1 MiB，profile严格21,824 B。两个 ArtifactStore 各总8 MiB/单件1 MiB，合成 raw 控制文件很小。CONTROLS.json/stdout 同一 JSON 原件上限262,144 B。

Root 的唯一外层应实际 fork/exec 或 Popen 一子进程、独立 session/process group，wall65 s 后只进行同一原 child 的 kill/reap，cleanup共用额外5 s绝对截止。必须保留原 stdout/stderr、权威 exit/status、wait4 user+system CPU、maxRSS、wall 和 source/env pre/post。没有得到 child handle/权威终态则完整费用未知，不得填0。任何 timeout/输出超限/源变化/失败都保存并终止，不更改门、不再调用一次。

脚本内 `cpu_seconds_before_serialization` 与 `elapsed_seconds_before_serialization` 明确不含最后序列化/写出/解释器退出，不能替代 whole-child 费用。脚本中 whole_child CPU/RSS 保持 null，交外层补独立观察，不能改写原 JSON。最后结果写失败仍先尝试保留 stdout；若进程被 kill 或无法序列化，外层必须保留已有字节与 UNKNOWN/失败，不能补造完整控制记录。

## 4. 通过口径与范围

只有八组全部实际完成、0skip、前后源一致、stdout/CONTROLS.json完整且权威exit0才是本边界控制通过。准备本协议不等于通过。失败先冻结原件，不重复调用以获得绿色结果。

本八组覆盖新增 IO/计数/恢复/原 head 形状/Session lease 接线，不包括真实 PythiaFieldProvider 的完整模型正路径、五资产加载、官方 Transformers forward、真实 boolean field 的后验 logits 或跨进程 owner 恢复演练。它们不构成模型质量/NDU Outcome、真实 owner 采纳、跨 host CAS、原生算术图或新输入泛化证明。实际模型准入必须另立固定输入与完整输出保全，不能把这套合成结果迁移成模型通过。
