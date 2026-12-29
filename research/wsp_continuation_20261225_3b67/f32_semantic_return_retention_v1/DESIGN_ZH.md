# F32 semantic 返回原件保全：独立维护 revision v1

## 缺口与最小修改

固定来源是 hepta-private-ci 的 11d2197b359893bd3294b83feee5c4ff7626490e，原 SEMANTIC_HEAD.py 的 SHA-256 为 1db7e90aea88e017e53724a28b84c0046bb508f2108cf85c26711924761d61a9。原成功 72+72 head、两次 owned 编辑/逆编辑及原失败原件均不修改、不重放。

新副本只改变 evaluate：新增已校验的 RETURN_RETENTION.py，创建独立返回目录，将唯一 head(x) 放进返回保全调用；原有 finite、shape、dtype、base hook、zero-B、v2、诊断和最终 gate 均在该调用返回后按原逻辑执行。其它顶层函数保持 AST 相同。新增模块不修改权重、采样或动作律。

每次物理调用前，先固定 input identity：phase、完整 features 原件身份、行序号、1024 字节切片身份和模型/来源身份。这里不引入 labels 或 realized target 控制输入。返回后记录 returned 标记，取得原 tensor 的 dtype/shape/device/layout/strides 与逻辑连续元素字节，持久化 raw、metadata、complete；这些完成后才把同一个 tensor 对象交回原验证代码。

complete 的含义仅为“返回原件已保留，语义验证尚未执行”，不能当作 accepted。原 RESULT 新增 head_return_prefix 汇总，分别报告 operator_started、operator_returned 和 complete_returns；调用未返回与返回后捕获/存储失败分开。计数在实际回调调用前后更新，intent 文件本身不冒充已执行模型。

## 保全与失败边界

文件固定以 HEAD_0000 等序号命名；create-only、NOFOLLOW、0600，文件及所在目录均 fsync。run 目录必须新建，已存在目录和重复序号在回调前拒绝。没有覆盖、自动恢复或重试。

合法原 profile 是 dense CPU F32 [1,2]，连续元素原字节不会先转换成浮点 JSON，因此 NaN payload、负零和错误形状可在内容验证前保存。捕获适配支持 dense CPU 的逻辑连续元素序列；metadata 明确原 shape/strides，保留的是元素字，而非任意 tensor storage 的填充字节。错误 dtype 的 CPU dense 返回也先存原字，再由原 words/finite 合同拒绝。

每次捕获上限 65,536 字节、最多72次；输入/metadata 单项16 KiB。非 dense CPU、超上限或捕获函数本身失败时，只能保留已完成前缀、当前 returned 标记与失败记录，不能声称当前完整数组已保存。磁盘/内核 I/O 故障也不能由软件承诺全字节成功；可读原件及明确 incomplete 状态必须保留，原异常不被二次记错掩盖。本片不证明任意 SIGKILL 时当前尚未完成 fsync 的返回必然完整。

v2 的异常不再丢失已经保存的 head 原字；本片没有新增对任意非 JSON v2 返回对象的序列化合同。实际未来的 head prefix 含模型输出，应依原私有原件规则保存，不能因纯夹具可公开就公开真实模型 payload。

## 首次资格计划（尚未执行）

只运行12个固定标准库夹具，不加载 Torch、NumPy、模型、旧缓存、HIA 或旧144 head。共25次虚拟回调调用、24次虚拟返回、22个完整保全记录。所有 case 在比较断言前保存 AFTER_CASE_BEFORE_ASSERT，原目录/原字全部保留。

| Case | 注入点 | 调用/返回/完整保全 |
| --- | --- | --- |
| normal | 三个正常字节返回 | 3/3/3 |
| nonfinite | 第二返回含固定 NaN payload 与负零 | 2/2/2 |
| shape | 第二返回为 [1,3] | 2/2/2 |
| dtype | 第二返回为 F64 元素原字 | 2/2/2 |
| hook | 第二返回后 hook 数量验证失败 | 2/2/2 |
| semantic | 第二返回后 zero-B 类字节门失败 | 2/2/2 |
| v2 | 第二 head 已保全后，v2 类处理失败 | 2/2/2 |
| head | 第二回调抛错，没有返回 | 2/1/1 |
| capture | 第二回调返回后捕获函数失败 | 2/2/1 |
| storage | 第二 raw 已写，metadata 写入故障 | 2/2/1 |
| aggregate | 三个返回完成后，最终汇总故障 | 3/3/3 |
| admission | 一个完整返回后，重复 index/目录拒绝 | 1/1/1 |

每个已交回调用者的值，验证 raw/metadata/complete 在验证前已经存在且对应同一输入。原字引用逐 SHA 绑定；两个 admission 拒绝不调用新回调、不改变已有文件。捕获和存储失败不伪装为完整保全。纯 AST 检查绑定补丁确实只有一个 head(x)，并且保全调用在原 validation 之前；这不是新 Torch 数值资格。

## 版本与执行边界

新 SEMANTIC_HEAD.py 不允许以旧 source hash 冒充原冻结源；未来实际调用需要新完整协议的 new_sources 绑定新文件及 RETURN_RETENTION.py。旧 coordinator/原575成员核验器没有自动升级到新返回文件布局，本片不声称已经完成该未来端到端装配或生产采用。

当前只冻结源、精简 diff 和固定纯故障计划。实际首资格必须在 root 发布全源码及执行器后启动一次；首次失败保留，不改门、不重跑旧数据。新增存储与捕获有真实 I/O 成本，未测时不声称等价性能。Library 正常上传入口的原失败继续保留，依 root 授权按 Git 项目存储例外发布。
