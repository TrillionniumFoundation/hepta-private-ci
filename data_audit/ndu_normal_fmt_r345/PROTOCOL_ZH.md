# R345 正常格式门：SOURCE_ONLY 冻结方案

## 具体结论及范围

冻结 HEAD 为 `98898ccd5608ab49821c09b44d8cd6f991742034`，base 为此前已发布且观察到的 `114e61e566e16f945b99fe5f12085bbbf27de7af`。该 base 保守覆盖本轮 R345 及其连续依赖发布，不只选择最后一个文档提交。完整单亲链为 53 次提交；54 个非递归 Git tree 原文完成差异遍历，得到 203 件（201 added、2 modified、0 deleted）。独立 compare 返回同一 203 个路径，merge-base 等于 base、ahead 53、behind 0。完整树遍历消除了 compare 截断的不确定性。

四个正常政策文件 AGENTS.md、justfile、scripts/format.py、scripts/just-shell.py 都从固定 Git blob 读取，base→HEAD 对这些路径以及 scripts、codex-rs、.github、sdk 都没有改动。改变的根仅为 data_audit、docs、experiments。修改的既有文件仅 docs/learning/ALGORITHM_SPECS.json 与 docs/learning/NDU_FBSDE_SPEC.md。48 个新增研究 Python 在 experiments 下；当前 formatter 的 Python 范围为 scripts、.github、sdk/python，这 48 个不在其范围。

按原 formatter 全文规则，just、Rust、buildifier、SDK Python、scripts Python 和格式配置变更组均为空。预测正常命令输出“ No changed files need formatting. Use --all for a full repository check.”（实际原句没有前导空格）。这只是 SOURCE_ONLY 预测；本包没有运行 just、formatter、Git checkout 或任何远端进程。未来无改动成功只证明原政策对该真实完整差异的正常处理，不能称这些研究 Python 已格式化。

## 唯一正常命令和独立 checkout

拟新根为 /home/qian-qi/ndu-r345-normal-fmt-98898-282018-v1；checkout 是该根的独占子目录，日志、INPUT、RESULT 全在 checkout 外。先用正常 git init / remote add / fetch --no-tags --depth=54 origin HEAD / checkout --detach HEAD 建立完整工作树，不使用稀疏目录、不修改 wrapper、不伪造 Git diff。remote 为标准 GitHub repository URL；只依靠主机现有正常凭据配置，不读出、复制、创建或绕过凭据。远端 Git 可达性、认证、just 可用性本次尚未观测；任何失败留下原输出、fmt_attempts=0 或对应真实阶段，不能记成格式通过。

命令在 checkout/codex-rs 执行：

```
just fmt --base 114e61e566e16f945b99fe5f12085bbbf27de7af
```

实际 executable 由正常 PATH 解析并记录，不替换 just 或原 scripts/just-shell.py。justfile 自己设 working-directory=codex-rs，以其 Python shell 入口执行 ../scripts/format.py。参数 --base 按原 format.py 验证为 commit，再使用真实 git diff 与 untracked 文件集合。不是 --all，不调用 fmt-check，不新增测试、模型、参考、科学、训练或数值入口，不推普通 Git ref。原 AGENTS 的正常 fmt 要求采用；本轮仅准备执行请求，Root 唯一派发。

Owner 在调用前核 HEAD/base tree、真实祖先关系、完全干净工作树、完整 203 路径差异、四政策全文 Git blob/SHA256；调用后核四政策全文和工作树。所有正常命令 argv、完整允许范围内 stdout/stderr、返回码、首错和清理错均保留。任何非预期 formatter 修改留在该独立 checkout 中并拒绝，绝不写回冻结研究目录或 refs。原依赖文件本身不经格式转换。

## 资源和诚实边界

候选唯一 H：300 秒，CPU 100%，MemoryMax 2 GiB，nice 15。准备总线 240 秒；normal fmt 270 秒观察线；最后只读 Git 收口 280 秒；H300 为全生命周期硬帽。日志合计最多 16 MiB，超帽明确拒绝并保已有前缀；原命令的超帽块不冒称完整输出。磁盘启动要求至少 4 GiB 空闲。由于没有现成可访问 checkout，本方案需要正常完整 checkout；远端 pack/工作树精确字节未知，本方案不虚称其有已证明的总磁盘上界。Git/network 缓慢或体量超过时间资源会正常失败，不延时、不自动重派，不降低 diff 范围。

三个对旧 /home/qian-qi/ndu-point-qp-integration-f796-282018-v1/checkout 的只读查询（.git/HEAD、.git、justfile）均返回 Path not found，原响应在 OLD_CHECKOUT_READS.original.json。没有据此猜测另一个缓存位置。

## SOURCE_ONLY 验证

本次只做本地文本/JSON、身份算术、AST.parse 和完整 Git 已保存 tree/compare/commit metadata 对照。没有 import/执行 NORMAL_FMT.py 或原 formatter，没有 H/process_start。STATIC_REVIEW.json 记录独立检查，BUNDLE.json 保存完整来源和请求。真实执行结果尚未存在，RESULT 不预填。

## 可复用的最小下一步 HIA 入口建议

下一 HIA 入口可只评估一个预先冻结的 Hamiltonian jet（固定 law、真实费用、梯度及协方差），输出其值和控制偏导，不先加入优化器或训练。现已资格的 add/mul/div 叶只能证明相应代数步骤；sqrt/norm 若由 host 提供，须显式绑定 witness 与其来源，不能宣称已有完整 native 非线性评估器。固定 jet 的作用域也不等于真实模态质量；这个建议不改变本格式门请求或任何科学菜单。
