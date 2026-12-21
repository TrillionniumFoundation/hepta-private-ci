# Critic 科学 V2：身份准备修订 V2 协议

本组只生成将来的身份冻结，不运行 62 例、366 项数学检查，不导入四个 critic 科学模块或旧 finite_oracle。编写和 AST 解析不构成执行授权。

准备程序 V1 已真实 failed/exit1，错误为拒绝标准库链接，未生成 freeze、未运行科学。原源码、实际回包和输出保留。只读诊断在固定 stdlib 中发现下列三个入口；本修订尚未执行，须重新审阅、发布与明确新版本授权，不复用失败 V1 的 key 或输出。

## 固定内容

科学源固定于 d61c6bb6a834cc6c222c7ac8c47755e3b01dcc48，共六项。prepare_freeze.py 内嵌这些已回读的 bytes/SHA。INPUT_BINDINGS 的六文稿与旧参考七项保持原身份；PLAN 的组数 T18/H9/N4/U31、18 次旧参考、126 节点、48 方向、4 反例、31 更新不变。9 个负增益与 6 个正增益但保守拒绝案例不删改。

复用的 ownership.py 必须为 7343 B / a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372。准备程序只读它的字节，不导入 Owner，也不创建子进程。

本组候选清单位于源目录之外，files 恰含 runtime_identity.py、prepare_freeze.py、PREPARATION_PROTOCOL.md。未来外层候选清单也在其源目录之外，恰含 collect.py、outer_common.py、EXECUTION_PROTOCOL.md。两份清单的 SHA 必须由独立参数传入。准备程序先验证自身全部三源，再导入唯一已校验的 metadata helper。

## 运行时元数据合同

目标 ROG 的 CPython 3.14.4，实际解析后可执行文件固定 7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。版本号不能替代文件身份，也不能继承旧 3.12 资格的标准库记录。

准备、外层和科学进程均使用 -I -S -B -X pycache_prefix=<新任务空目录>，保留 assertions。-B 只禁止写入 pyc，因此额外空缓存前缀用来避免读取旧未绑定 pyc；不修改用户全局缓存。缓存目录必须 canonical、普通目录、首末为空。-S 明确关闭 site 初始化，不删除或伪装现有环境变量。若非空 LD_PRELOAD、LD_LIBRARY_PATH 或 LD_AUDIT 存在，拒绝并只记录键名。

runtime_identity 只做正常标准库导入（包括 fractions/decimal/ctypes 的模块加载），不生成数学案例。固定 stdlib 根为 /usr/lib/python3.14，枚举全部普通文件，排除任意层级的 site-packages 和 __pycache__，界限仍为 4096 普通文件、256 MiB。仅允许精确入口 _sysconfigdata__x86_64-linux-gnu.py、sitecustomize.py、config-3.14-x86_64-linux-gnu/libpython3.14.so 的既观察 readlink 首层文本；最终目标分别必须为同树 _sysconfigdata__linux_x86_64-linux-gnu.py、/etc/python3.14/sitecustomize.py、/usr/lib/x86_64-linux-gnu/libpython3.14.so.1.0。第三条唯一额外链节点允许 /usr/lib/x86_64-linux-gnu/libpython3.14.so.1。

每条链逐层记录路径与原 readlink 文本；拒绝未列链节点、循环、超过8层、链接目录和非普通最终文件，父目录也不得通过链接。冻结包含全部链与最终普通目标的 bytes/SHA，首末必须相同；读取权限错误直接失败，不扩大权限。三个入口必须恰好出现，其他链接继续拒绝。-S 保持，且 sitecustomize/usercustomize 必须不在 sys.modules；读取其文件身份不等于导入或执行它。实际导入的非内建模块仍须在 stdlib 树中；可选 stdlib zip 若用于模块来源而不满足文件归属门，将失败。

同时保存 isolated sys.path、缺失的可选查找路径、模块来源、builtins 及本进程 /proc/self/maps 指向的实际文件身份。只读自己的映射，不枚举其他进程。冻结范围是 stdlib 普通文件、三条显式链接链及普通目标、声明 zip 和元数据导入后的已映射文件；不声称冻结 OS 服务、未来任意动态库或整个操作系统。

## 持久布局与输出

本修订建议使用全新任务根 /home/qian-qi/.cache/ndu-recursive-critic-282018167c22-v2；V1根不变。fixed 下是 recursive_critic_qualification_20261221、recursive_critic_bounds_20261221、recursive_reach_adjoint_20261221、execution、ownership；其中源码和旧参考目录继续只允许所声明普通非链接文件，三个系统链接例外绝不扩展到源码或 Owner。准备时科学/外层目录尚无 SOURCE_FREEZE.json。

准备 output 必须是全新目录且位于 fixed 树之外；pycache_prefix 也应使用任务根下的独立新空目录。将来 qualification_v1 与 fixed 同级，满足科学程序禁止输出落入其 source parent 的条件。

准备输出 SCIENCE_SOURCE_FREEZE.json、EXECUTION_SOURCE_FREEZE.json、LOCATIONS.json、RESULT.json、MANIFEST.json。科学 freeze 的 runtime 来自当次真实元数据，外层 freeze 绑定它的完整字节身份、三外层源、原 Owner 及资源合同。首末全部源/输入和运行时快照必须一致，失败保留部分文件；不覆盖、不自动修复、不自动重试。

准备进程的真实退出、完整 stdout/stderr、精确请求及父工具终态另保存。RESULT.intended_exit_code 只是内部意图。当前本组尚未执行，不能填写实测 runtime 文件清单或成功状态。

## 后继门

根先审本组和独立外层，发布并逐字读回，随后单独授权一次 metadata 准备。真实准备完成后根审两 freeze、发布并逐字读回，再单独授权 SOURCE_FREEZE 的 create-only 放置和唯一科学执行。准备程序不会自行启动下一阶段。

科学原预算为 child wait 180 秒、H whole-job 300 秒、512 MiB、CPU 100%、nice 10。180+5+5 是 child wait/reap/drain 窗口，不是包括哈希、文件系统阻塞和所有 I/O 的绝对 wall 上限；H 监管是另一层实际约束。有限数学与零数据范围保持不变。
