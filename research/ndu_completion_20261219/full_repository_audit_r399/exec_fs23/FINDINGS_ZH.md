# exec / filesystem 23：源码语义结论
固定 canonical 85f378d4738b655294ff3b31647a2817ba87232c，23件/10401行/362635字节。全部44段连续至EOF，逐件notes；没有运行Rust、H、模型、AST或新fixture。
目前root正式2086/3898。本包仅申请23个未读路径信用，不改变正式计数；1812→1789逐字段保序减集已封独立blob。
## 1. 有界walk在界限检查前枚举整个目录（P1，源码可达，非实测OOM）
实际链：FsWalkParams(无另加帽) → ExecServerHandler::fs_walk要求initialized/session → FileSystemHandler::walk原样传WalkOptions → LocalFileSystem(按sandbox分派) → DirectFileSystem::sync_walk。
共同合同MAX_WALK_ENTRIES=50000，WalkOptions::max_entries明说可examined的directory entries。
sync_walk815先调用walk_read_directory1153–1172；helper对read_dir每项执行file_type、必要symlink metadata并分配文件名到Vec，至EOF才返回。831对整Vec排序，835才检查entry_count。故max_entries=1、同目录N个有效entry时，中间至少N个文件名且全部枚举，与N无关的请求帽并未生效。
反证边界：请求的depth/dirs/entries最大值确实校验，返回4MiB估计帽和spawn前drop_guard/每项cancel确实存在。问题不是无取消、未受控权限、输出无限或已观测损害。
最窄后继需把真实枚举计数与缓冲约束放进helper，明确有截断时的排序/前缀语义；不自行造新的数值cap。要核调用者依赖后再冻结变更。
## 2. stdio父进程及时退出时留存后代的清理缺口（P1，源码可达）
实际client_transport491–528持有spawned child，经JsonRpcConnection::with_child_process监督；stdio_command_process550–551为Unix设process_group(0)。
connection154–190中正常自然退出分支160与TERM超时分支187都会kill_process_tree。唯独terminate_stdio_child的timeout(2s,child.wait())返回Ok时183–185只log。若同进程组后代忽略TERM而父进程及时响应TERM退出，它不再被该分支KILL。
这是完整拥有关系下可构成的调度，不是已运行泄漏。最窄修复可保持原2s/PGID/权限，只在成功wait后执行已有group清理；独立真实parent+child信号握手fixture仍待源码实现/正常门。
## 3. 旧file read错误关闭新同名handle：已在研究分支修过，不重复改
baseline/main19ad85中read_block持有旧Arc并spawn_blocking，错误后close(handle_id)仅按字符串；Concurrent普通/控制lane允许close与再次open并行，参数仅限制ID长度32B，无代次拒绝。
反证：普通RemoteFileStream用UUID且Drop/EOF会清理；因此不声称普通caller每次可重复或自然必发。
research49df34ae37c08d481d0fb896a3cde49e7c9a2052完整read_file对比已有Arc::ptr_eq身份检查，file_read_tests两真实descriptor回归定义也已全文读。它是现有修复接合，0新增实现/信用/执行。
## 4. 狭义观察，尚不扩修范围
- remote.rs的非2xx body读取失败unwrap_or_default会丢该错误；成功body失败仍typed保留，现有中断/坏JSON重试反证成立。preview常量名BYTES实际取chars，且整个body先被读取；没有凭名称新造HTTP传输cap。
- shell_snapshot键没有请求env，capture却克隆准备参数；跨请求cache语义需继续查真实caller，不凭此声称权限泄漏或立即改缓存。
- Windows sandboxed_file_open先存复制/解码Result，后wait的?可能覆盖它；需具体双故障与Windows正常门，不泛化为实际失败。
- 已知stderr无界lines路径在research被既有StdioStderrReader替换，保现有修复，不重复。
## 5. 当前漂移
本次只读main冻结19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0，23件18相同、5有完整diff：lib新增stdio test模块/HIA feature模块；Unix no_follow加受feature控制的write_all；Windows create_directory改从目标向父回探；remote/handler测试修握手。5份完整diff已读，额外模块内容没有因为import存在而被冒称全面审读。
研究49df34的六相关生产文件也独立whole获取并接合；file_read/client_transport差异如上，connection/localFS与baseline全同。
## 6. 研究范围
本批是实际executor/IO/取消基础层。它不提供encoder、训练收益、净费用、HIA数学或NDU费用账的新增证明。所有crypto相关内容仅为已有库认证接口/功能正确性接合，无保护强度评估或密码分析。
