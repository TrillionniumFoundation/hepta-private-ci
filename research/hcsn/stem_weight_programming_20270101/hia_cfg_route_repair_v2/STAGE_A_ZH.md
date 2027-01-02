# HIA 固定 helper 闭包：路由合同修复阶段 A

## 真实首错

Pair PR 的固定 head `0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171`，HIA native owners run 53258592725 attempt 1，两个 consumer job 均在既有 57 项 validation_matrix 中产生同样 2 个错误。
`consumer_manifest.gaussian_owned_route` 仍要求旧 `#[cfg]` 文本，拒绝已审的固定 helper 编译闭包加 `if cfg!(...)` linking 分支。
这是本轮 cfg 变更关联的遗漏，不归因为无关基线问题。两个完整 decoded job log 随本阶段保留；其中负控打印的 FAILED 文本不另计为 CI 实际失败。
此前新增的 26 项 target_provenance 控制在该轮尚未获得执行通过证据。

## 最小路由改动

保留全部原 package、Cargo feature closure、optional dependency、entry/allocator profile、模块角色和 helper 路径检查。
读取一份 regular build.rs 字节，要求它精确匹配已审固定闭包 SHA-256，再核对一次无条件 helper include 和一次 cfg! guarded link call。
整文件身份使注释伪装、额外 wrapper、反向条件、inactive-only、额外调用及任意其它源码变化都不能复用这个来源授权。
不修改 build.rs、target_provenance、helper、编译器、Cargo feature、profile、native ABI 或 workflow。
这个固定源码合同只认证已审源形状，不把源哈希当作已执行 native 资格；实际 default/active 编译行为仍由原 26 项真实 rustc 门验证。

新增 3 个维护测试方法，通过既有 test_consumer_manifest_routes 入口加载：有效完整源的只读正控制；11 种条件/include/call/注释变化拒绝；同字节 symlink 拒绝。
原 Gaussian registration 的 wrong-cfg 负例改为实际 cfg! 字串，避免对新源码进行无变化的替换。
运行环境离线，本阶段未做 AST、unit、Rust、native 或应用执行，不移动 Git ref。

## 必须后续闭合的来源层

现有 Gaussian192 表的 27 个来源中，0fcb 有 6 个确定历史身份差异：Pair 的 BUILD/lib 注册；既有 Gaussian transport decode 与测试；本次 build.rs cfg 改动；owned object 数组格式。
Memory 的历史资格输入还指向旧 phase_belief_cell 源。
本阶段 consumer 修改又增加一处待审来源差异。
所有差分需经过独立固定的完整源逆投影，再进入不变的旧 Gaussian/Phase/Memory 来源链；不能仅改这些旧记录的 hash，也不能宣称旧资格自动覆盖新源。
阶段 A 保留这些后续门的拒绝，尚未宣称整条 CI 闭合。
