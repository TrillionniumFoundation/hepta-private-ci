# 正常诊断 release：源码候选 v1

## 当前状态和前置门

本包仅为源准备。固定四 overlay 来自离线26 v3 source manifest
`03c0e44789470d493c7fe302f9bb62d76337087ca7139f9ef7a747dfb2062786`。
其 v3 资格在本稿产生时尚未执行；v2 的 K03_os 失败仍为失败。
本包不包含假的通过回执。build_candidate 的入口先要求该 v3 的真实 Git publication、
同一 normal job 的实际 succeeded/exit0/完整 durable 日志、实际26/64原件验证和完整 ZIP，
才允许生成 candidate。随后还必须核本发布源码本身的实际 Git blob/source receipt。

先前六对实际均不 ready，只保存上游概括错误。四 overlay 增加有限诊断信息；
它们不等于修复了云端会话、认证或配额。新 release 的两次正常观察用于取得具体原返回，
不得将正常进程 exit0 直接写成 ready=true。

## 正常发布机制

已原字读回当前 normal release_dispatcher.py，31,582 B，SHA
`17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264`。
其原合同明确 release-map 是 operator 维护的完整 allowlist，并由原校验器核全部 Python
成员与解释器。没有找到独立 publisher CLI。本包使用该正常清单格式，不修改 dispatcher、
其 wrapper 内校验 hash 或原科学 registry。

1. compute：复制原 v22 的23个 manifest 成员，加原 bootstrap 和 manifest；仅替换已资格
   base overlay，bootstrap 的固定目录字面量迁移到新 v23，重生 runtime-files 的一个新摘要。
2. Colab manage：复制完整25个 control Python，仅替换 manage overlay；生成新 control
   label/directory/files/hash。schema3 的 observation 继续保留原 job_ids/源码/命令，
   只重算它明确绑定的 original-routing 摘要及包围摘要。
3. Kaggle qiqian batch：复制普通 batch7源码和普通 launcher；transport 为已资格普通版，
   launcher 只迁移 batch 路径。wrapper 在旧 qiqian:batch:input-diagnose 特例之后添加
   qiqian:batch 指向新普通 launcher；sunfo 和其它账户分支原字保留。
4. 第四个已资格 sunfo transport 随完整7源码保存在 candidate shadow；本次不发布到
   canonical 路径、不接入其 wrapper，也不观察 sunfo 账户。

SDK 路径与正常既有依赖保持原合同。原 dispatcher 的 SDK 信任边界不被描述为本次
完整重建/全包重新资格。所有复制的项目源码有实际安装读取 SHA，见 PARENTS。

## 构建、发布与激活分开

build_candidate 只创建固定 owned candidate 目录，完整读取指定 parent bytes，
保全 before/after 原字，先调用原 _routing_envelope，再以原 _verify_release 校验 staged
Colab 源闭包和解释器。staged 目录不是生产路由；正式 canonical publication 后再次用
原 validator 检查真实新目录。

publish_candidate 预检四个新 canonical 目录全部不存在，再 create-only 写入完整文件。
任何第一失败保留部分目录，不换名自重试。新目录暂时未被 wrapper/map 选择。
随后 normal_operator.mjs 每次至多做一个正常 h_binary_write CAS：
colab_map → kaggle_wrapper → compute_wrapper。每个当前原字和 version 必须匹配，
先持久化 intent，再调用正常工具，保存完整原返回和逐字 readback，最后写 decision。
三文件不是一个原子事务；在这个短窗口不并发安排其它新的云控制工作。

恢复顺序为 compute_wrapper → kaggle_wrapper → colab_map。仅将我们已知成功发布且仍
完全相同的 candidate bytes 换回原 bytes；本来就是原字可记为 already_original 并跳过。
若第三方改动任何文件，拒绝覆盖。新不可变目录与全部旧目录保留，恢复不删档案。
正常 h 工具保留原 ownership/mode/xattrs/ACL；脚本不自行覆盖生产文件或替换校验器。

## 未知结果和首失败

所有工具原 text 都先放入 functions store，再作解析；intent、WRITE 原返回、readback、
decision 另外 create-only 保存到 owned journal。原 text 中的 u64 不经 JS 数值改写。

工具写入没有 durable job id。若响应/保存未知，立刻停止此 step，不换 key、不重新
apply、不假设旧目标字节意味着未发生。observe 只读原 intent 和原目标 version/bytes，
可标明当前是 old/candidate/third-party，但不宣称原工具已终态，也不自动开后继或回滚。
需要 root 按原返回和观测明确下一动作；本包没有靠新 invocation 隐式绕过未知状态。
已确认 CAS 拒绝或本地逻辑失败同样保留原件并停下；这不是另一轮资格。

## 每平台唯一正常观察

只运行 normal hepta-compute evaluate，provider 分别 colab、kaggle，account 都为
qiqian，accelerator T4，requested timeout20。该20秒是要求的计算期限，不是网络
deadline；正常 Router 内部 launcher 本来可有两个90秒等待。这里明确本地 child
210秒、最多10秒本地终止宽限，normal outer270秒；每个仅一次 CLI 调用，不自重试。
这不申请 allocation，不运行 plan/execute，也不调用 authorize/unlock。

原 normal OAuth/account 实现可能按既有规则读或刷新自己的缓存；本脚本不读取、
打印或改写凭据原字，不声称 normal 认证过程绝不写缓存。底层实际 RPC 数未插桩，
不得把“一次 CLI”错误等同一次网络 RPC。actual stdout/stderr/process 在 JSON解析前
完整保留；超界/解析失败保留原前缀，不给 ready 结论。成功观察也只写
observation_complete，并让 root 从原 payload 读 ready/错误。

## 范围

不重放先前六对 readiness，不重跑旧 v2 资格，不改其它账户的 release owner，不读凭据，
不 raw SSH，不修改共享 runtime，不改变云预算/付费/资源授权。Git API403时无新 API请求。
source/静态准备与未来实际运行明确分离；本包不宣称云资源已恢复。
