# 固定父树物化与一次隔离资格（V3，SOURCE ONLY）
## 来源与新目录
精确父提交是 TrillionniumFoundation/Hepta@17a779bd834e64f50acdef296e2813e9d23daea1，正常 HTTPS 来源为 https://github.com/TrillionniumFoundation/Hepta.git。
已核 progress_v1/SOURCE_READ_BINDINGS 只有 Git API 源；没有已验证的本地完整 checkout/object-store，不能补造缓存来源。固定父文件的既有 blob pins 继续保留于 SOURCE_BINDINGS。
新源根为 /home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3；执行时仅创建其 materialization_v1、isolated_checkout_v1、qualification_run_v2。现有 V1/V2、x230 安装及原请求不变；目录已存在就拒绝，不复用 partial、不换根自动重试。
## 实际物化步骤
git_materialize.py 先核 EXECUTION_BINDINGS、本脚本/其余输入和固定 /usr/bin/git、/usr/bin/python3.14 的完整字节身份，再调用普通 ls-remote --exit-code <URL> HEAD。该正常观察不是声称当前 HEAD 等于历史父提交。
随后在新 owned bare 仓执行一次 depth=1、no-tags、no-recurse-submodules 的精确 commit fetch。FETCH_HEAD 必须等于固定 17a，原始 commit 对象的 Git SHA1 也重算；根 tree id 取自该精确对象。
ls-tree -r -z --full-tree 给出整个 tracked tree，不只测试依赖闭包。cat-file --batch-check 先取得所有 blob 长度，--batch 按固定顺序流出全部原字节；逐 blob 核 Git object identity 和 SHA256，再逐文件复读。
不调用 checkout、archive、filter、setup、build、项目脚本或测试，避免 export-ignore/export-subst 或 smudge 改写父字节。Git hook/template 仅在新仓命令内指向新空目录；全局配置、TLS、正常认证未修改，原环境值不公开。
接收 100644/100755；相对 symlink 先作词法门，并在全部 blob 已物化后以 resolve(strict=True) 逐件检查实际最终目标仍为 TREE 或其后代。循环、缺目标和解析链逃逸均拒绝；该门同时用于 parent/patched 及资格首末整树检查。拒绝 gitlink/submodule、不安全路径和重复/前缀碰撞，不自动截取闭包或改版本。
两个已审 unified patch 以原位置/逐行原字节完整匹配、无 fuzz/offset 重建，再与完整候选字节相等；新 helper 必须原树不存在。父对象留在新 bare 仓；修改只发生于新的 isolated_checkout_v1。
PARENT_TREE_MANIFEST 与 PATCHED_TREE_MANIFEST 完整记录每个逻辑文件的 mode、长度、Git blob 与 SHA256。后者只含两个替换和一个新增；所有父内容均已经物化并完整核验。
## 资源与失败
物化共用 600 s 截止、每条子命令失败后的最多 5 s wait/drain；H 请求 660 s、2 GiB MemoryMax、CPU200。起始空闲至少 5 GiB；固定 tree 总量最多 1 GiB、单 blob 64 MiB、100000 paths、每份元数据 32 MiB。
新 bare object store 以每秒采样和末次复核控制在 1.5 GiB；这是采样拒绝门，不是硬磁盘 quota。未核清完整树的当前实际体积；若超限则 partial/失败，不声称完整物化。
每个普通 Git 命令保留实际 argv/stdin、完整限额内双流、returncode/EOF/wait/ECHILD/process-group 状态。cat-file 大 stdout 按精确对象序列转为各原文件，不再复制整份 raw stream；保存完整流计数/hash，可由对象序列与原字节重构，失败保留已落 partial。
普通 stderr 最多保留 8 MiB，元数据 stdout 32 MiB；超限明确失败并清理当前自有组。原错误和收尾错误分开；任何流、wait、组消失或时间门不完整均不准入。H/内层成功必须同时成立。
## 整树首末资格门
根须先核物化实际 H0/双 EOF 与 RESULT，随后仅将其真实 RESULT SHA 填入 QUALIFICATION_REQUEST.template 的唯一空位。不能手填成功状态；源码绑定 SHA 已固定。
qualify_owned.py 在导入候选之前核本身、run_isolated.py、完整 inputs 和物化 manifest；对子目录内所有 Python 文件作精确库存门，防止未绑定的 test_*.py 被 discover 导入。
测试前后对完整 patched tree 实际遍历并逐件读取文件核 SHA、长度、执行位/链接原字节，再对全部准备/测试输入和解释器/Git身份重核。RESULT 保存全库存摘要，完整逐件清单保留于已绑定 manifest；不是仅比较 HEAD。
资格仅启动一个隔离 Python 子进程，原 31 方法全部运行，FakePopen/killpg 不执行 Core、Native 或 HIA；真实文件写仅为新 TMPDIR 内 AgentStore/fixture。未扩大为真实 12 wordcase 执行或部署。
资格总截止 120 s 含入口核验、测试和末次整树复读，失败清理最多另 5 s；H 外层 150 s、512 MiB、CPU100。child stdout/stderr 各 4 MiB，合计最多 8 MiB retained bytes。
最终 RESULT fsync、stdout flush 后仍检查原截止；若此时超时，真实 H/退出非零，纵使早先 RESULT 含 passed 也不得准入。同步磁盘操作不声称可抢占；外层 H 超时保留未决/partial，禁止自动再跑。
## 当前状态
本交付没有执行 materializer、候选 import、AST、测试、Git、HIA/Native 或安装修改。Python/Git 单件二进制 pins 已实际只读取得；系统标准库仍属于既有 ROG runtime 边界，不声称完成其全分发来源审计。
两次未来正常请求均由根审查/发布/派发；实际执行记录由根回填真实原件，不写为本次源码阶段已完成。
