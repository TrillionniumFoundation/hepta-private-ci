# 接入接口与可执行边界

## 新生产源码

`NodeInputs(probabilities: tuple, continuations: tuple, additive_reward, delta, rho, lam, beta, bound)` 接收真实 binary64 值，拒 bool/int 代替已保存 float。`PublicContext(...)` 接收完整 immutable receipt bytes、每 atom 的 child ID/kind/receipt、明确 law role。字段与准确顺序见 `source/ndu_bridge/identity.py`。

`owner = NodeOwner(native, meter, journal, source_binding, session_id)` 绑定已经准入的实际 ELF port 和 caller 的原 `charge(units)/checkpoint()/reject(error)` 端口。`meter` 不在 NodeOwner 内生成；在一个请求中所有节点与 reference 使用同一对象。`journal.event(kind, body)` 要保留原始 pending/return prefix。

`tape = owner.forward(inputs, context)` 执行本节点真正的 mixed-native forward；`tape.value`、`tape.forward_id` 为只读接口。父节点的 owned child 必须来自该 owner 的真实已发布 tape，并逐字匹配 Y。

`result = owner.backward(tape, seed, expected_forward_id=tape.forward_id)` 只允许一次。完整 result 包括 partials、observed、forward_id、pullback_id、law role 与诚实 scope。`owner.attempts` 保留所有原始 inputs/context/witnesses/root iterations/native receipts，以及首错/失败前缀。返回成功不代表外部数据或 policy improvement 已被证明。

导出的 p partial 是单纯形切向代表。用 softmax probabilities 作为 Torch 输入时，返回该代表后让原 upstream softmax 自动传播；不能同时再手加 probability_logits。未知 forecast 采用 detached role，不把收益 surrogate 用来训练其 law。

## 可选 Torch 接口（尚未资格）

`moment_value(p, Y, driver, *, bound, context, owner) -> NodeTensor(value, forward_id)`，driver 次序严格为 `[k,Delta,rho,lambda,beta]`，CPU float64，p/Y 一维长度一致。实际 tensor values 一次 ingress；原 tensors 的 version counter 在 backward 检查。返回的 child value 通过普通 Torch stack 进入父 Y，child forward_id 进入父 context，因此 autograd 的共享叶求和对应同一真实 forward 图。

本包的有限 HIA 菜单不 import Torch。本接口为 SOURCE_ONLY 待独立 Torch/模型资格；不支持 double backward、vmap、torch.compile 或任意 replay。不能构造新的 tensor 却借旧 ID 冒认同一 forward。

## 固定一次资格入口

`source/qualify.py::run(root, freeze, created, bootstrap, begin)` 复用父 `Evidence` 与 `runtime_bindings` 原字。入口由本包的 create-only bootstrap 调用。Root acceptance 必须是真实的 `/root` 审阅对象，绑定完整 source freeze、menu、image binding 和独立 session ID；`ROOT_ACCEPTANCE.template.json` 为 false/null，不能派发。

一次运行的顺序是：本次新 source/原129 preflight/原31 runtime/5实际 images 身份门 → 5 image retained-load → 8新 forward 与8父原函数对照 → 反拓扑8新 backward 与8局部 helper 对照 → 27 contract-only mock → 前后 source/runtime/image/auxiliary 核与完整保留。没有 compiler/assemble/emit，也没有旧96/118菜单或其他旧科学入口。

有界固定根是 `/home/qian-qi/ndu-hia-same-forward-node-282018-r343-v1`；原三叶/division 目录仅按精确文件读取，绝不覆写。新的 root 存在即拒绝，不借新 key 重试同目标。

## 真实来源已具备与仍待绑定

五份 image 的路径、bytes、SHA256、九字段 metadata 均来自原实际 RESULT 的 file reads，见 `ARTIFACT_BINDING.json`；两父 RESULT 全文也在包内。新的 Root source acceptance/session/raw H 身份必须来自未来实际审阅和唯一派发。本包不填 future accepted=true，不宣称新 root 当前已经存在或不存在。

冻结 pure binder 只把 Root 自己提供并核验的 acceptance bytes 填入请求，不自发网络或 H。Root 若暂不执行，可以只审源码、算法差分和两个父 actual；所有新计数仍是设计上限。

## 与两个并行接口的连接

局部 law/VJP 以原 `moment_partials.py` 6319B / `7e56d30025305f259343bf03d87976b7b521cb84c978f8f1b99802b164add5ae` 为直接源码父。其已有接口文档原字保留在 `authority/LOCAL_VJP_INTERFACE.parent.md`。原 helper 自身不生成 forward tape，也不提供本桥的 residual-first 顺序。

上层 scalar/full20D 控制器的真实 solver、public law、parameter source、cost/clock、合法动作与 child history 仍由对应 owner 提供。NodeOwner 只固定一个节点的数值与内容；不偷偷执行 argmax、改变 fixed preference、重拟合 law，亦不把传入 forecast 当真实 law。下一步真实训练调用必须同时绑定这些上游对象与本桥原 native receipt，不能只重放本包 synthetic menu。
