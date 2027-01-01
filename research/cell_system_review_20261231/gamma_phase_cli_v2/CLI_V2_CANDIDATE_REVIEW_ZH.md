# Gamma 资格 CLI v2：源码候选与独立验证范围

固定预像：770c35ce298cc06046ce1b9ce748aa5453f484e0。原 qualify.py、freeze_manifest 与科学源码仍等于 3592f311 的已发表字节。当前候选只做源码/AST检查，未执行进程 fixture，未执行原科学驱动。

## 改动

新增 qualify_cli_v2.py。后续受支持命令明确为 python3 -I -B qualify_cli_v2.py；当前 README 原裸入口命令已在候选中替换。原 qualify.py 保留为历史数值驱动，旧裸 CLI 的退出语义没有被重写，也不再作为后续接收资格的受支持命令。

新入口强制 isolated mode，在任何候选/oracle 执行前核原 manifest 固定 SHA 与六份原源；随后直接编译已核字节，显式注册 model/oracles 模块，因此不会从当前目录、PYTHONPATH 或候选 pyc 选择替代代码。NumPy/SciPy 仍来自隔离解释器的受信依赖环境，这不代替未来执行封套的完整环境身份验证。

原科学代码和异常处理器不变：完整结果或原失败报告先保存，新入口才读取结果并决定退出码。九个 gate 必须是精确集合，逐个为 JSON bool；all_gates_pass 必须是同样严格、一致的 bool。全部 true 返回 0，正常数值门 false 返回 1，缺失/类型错/集合错/重复键/非有限常量/来源不符等返回 2。所有原输出存在时拒绝覆盖，不重试。

--check-saved 是独立的只读合同模式。它可接收任意指定结果文件以检验 JSON 与 gate 退出合同，但不认证该结果的签发者、科学来源或执行事实。不能把它的 0 当作重新运行或重新验证原 6708 项科学门。

## Caller 和文档边界

已直接读取固定提交目录清单与 README。索引搜索 python -u qualify.py 找到该 README，schema 搜索找到原 qualify.py；两者返回 blob 均与固定预像相同。索引搜索不保证覆盖未索引或外部调用者，因此这里只声明已找到的官方文档入口改向严格 launcher。

artifact_hashes_v1.json 仅同步当前 README 的 bytes/SHA，不更改原六份冻结源、任何结果/日志/数组的身份，也不将新 launcher 加入原科学运行的 source manifest。旧 README 和旧 artifact 清单预像完整保留在 transport 中；固定 3592 原件仍可按其提交取得。

## 独立验证范围

新增 check_cli_contract.py；十三个全新进程只消费明确标记 fixture_only 的合同记录，包含 true、false、缺 gate、额外 gate、数字1、字符串、aggregate缺失/冲突、重复键、NaN，以及未开启 -I、源码不匹配、原输出已存在三种运行边界。

子进程在含 hostile json/hashlib/model/oracles/numpy/scipy 的工作目录、设定同目录 PYTHONPATH 条件下执行；隔离运行必须不导入这些 fixture，并保留输入报告原字节。两个默认入口负例分别因源不匹配或原输出存在，在候选导入之前拒绝。它们不会执行科学驱动。

每子进程5秒、观察循环60秒、最终保管65秒、外部75秒加3秒退出宽限；一次实际执行，不自动重跑。验收同时要求十三个实际退出码、完整原 stdout/stderr、无候选 namespace 导入、原来源与 launcher 字节不变，以及最终父进程 exit0。RESULT文件单独存在不算通过。

此切片不修改数值阈值、不重跑原面板、不改变 Gaussian projection 的 UNKNOWN 身份，也不给任何 owner、HIA、采用或真实 RSI 权限。原 Rust工作树不修改；不存在可转移的 Rust测试成绩。
