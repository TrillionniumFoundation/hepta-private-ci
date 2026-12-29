# Native bridge V2 工程修复交付

固定基线为 `6f9c1d5adba582098378573a56cee66a112c15ec`。此分支修复两个实际工程缺口：Python 外层现在在任何项目导入或子进程前记录并拒绝优化解释器，所有准入/终态使用不可被 `-O` 移除的显式检查；Rust fixture 使用同一已打开描述符和 `limit + 1` 有界读取，并保留 regular/no-follow 与读取后路径身份检查。缓存保证仅覆盖同一保留 cache。

## 实际验证

四个Rust控制与五个Python控制首次实际全部通过；原有重试策略保留（retries=1），本次实际重试次数为0。`just fix` 和 `just fmt` 都返回 0，1,674 个被绑定输入在控制前、控制后和首次套件末尾逐字不变。测试源始终记为 `1289aad5ddb62add6c61eb651b9bd3c0193923d8`。没有重跑旧 body 模型、旧 45 项资格或旧训练轨迹。

首次整套执行仍是 exit 1：最后普通 Bazel 门禁遇到 sparse 输入及共享展开缓存缺件。后继补入 fixed Git 原始 entry 文件，使用独占 output/download/contents cache 与同 pin distdir，第一次后继因 BCR 网络连接超时返回 37。第二次后继只预置经逐 SHA 验证的 264 registry 与 43 archive/patch 原件，版本、哈希、TLS、正常 rc 与检查均保留；实际最终状态和退出码见 `RESULT.json`。没有把原 just 失败改称首次成功。

## 超时前缀修复

三个 qualifier 源已普通提交到 `226365e3f3b20dcc6547acce5037250bc201cade`，当前 `source_git_applied=true`。原封包中的 false 是当时尚未应用 Git 的事实，原件不改。原 helper 控制是 3 PASS / 1 FAIL，T04 把 create-only 的实际 `FileExistsError` 误期为 `IsADirectoryError`；另行只读后继核对原始 timeout、两流和次级失败后通过，新增子进程和模型调用均为 0。不能表述为四项首轮全绿。

## 原件与范围

`nine-controls` 与 `governance` 的 `PARTS.json` 指定精确分片顺序、长度和 SHA-256；按序拼接后校验完整 ZIP。九项 ZIP 不重封，包含 R04 真实符号链接类型/目标和 P04 实际碰撞目录。后续独立完整 archive 审阅及成本附注单列在治理补件中。`fixed-fetch` 保留正常固定对象获取原件；`timeout-retention` 保留原测试失败和零重演复核包。

CPU 是实际 owned process 的 wait4 归属资源。Bazel detached server 的完整 CPU 未归属计量，不补 0；补件内单点 ps 观察不代表全阶段成本；嵌套成本不能重复相加。原始二进制和下载缓存载荷只保留精确 pin/原路径，不冒称全部嵌入。此次不产生生产授权、效用证明或新的 foundation model 结论。
