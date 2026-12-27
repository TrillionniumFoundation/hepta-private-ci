# 普通准入的 32 文件独立构建

前次[静态重建](ADMISSION_MERGE.md)已有组合补丁和身份清单。此次使用 Node 执行重建、两个补丁输出与负例检验，三次命令都成功。随后从基线重新提取 Rust 子树和命令所需的固定脚本，在独立 Git 索引逐项检查并应用补丁。与目标差异只有清单的 32 个文件。下表给出每次操作后的 codex-rs 子树。

| 步骤 | Git 树 |
| --- | --- |
| 9f1ae428 | 783ff0acc9bbb8b7323cf9403fda3ee2b4754878 |
| 目标交接 | e29337c2bbb6215047c68ad4152dafecadff9d9c |
| v4 预算及锁回归 | 87f064b8f3303d6dddf822e136eba8fe62d25048 |
| v5 清理 | aedb2d82acc7d945975a31e9cacf7197eb3be1da |
| 学习准入 | 34187341a6b6898be0170a0f7977daadd91cb477 |

ROG 核对 10443 个文件与链接、10314 个不同文件对象。重新构建 CLI，设置同树的 HEPTA_COGNITIVE_TEST_CODEX_EXE。构建用时 971.91 秒，整包命令用时 1264.73 秒，其中运行测试 32.634 秒。日志分别有 76 和 96 条 warning 标记。**347 个用例通过，6 个跳过**，JUnit 347 条，错误与失败数为零。测试前后再次核对子树和同一 CLI。[证据](admission_run.json)含全部 25 个相对研究分支新增的用例名。

这 25 项分属真实目标交接与超时 6 项、预算 6 项、清理 7 项、期限 2 项、学习准入 1 项、提示词登记读取 3 项。与[研究分支当时的 432 项](COMMITTED_RUN.md)按套件和名称比较，共有 322 项，另有 110 项没有在这个组合中覆盖。名称相同不能保证内容相同。不把两个套件加在一起作为一棵树的验收。这个组合验证了基于固定旧树的合成，未覆盖研究分支额外的 Cell 和持久化代码。独立的 GitHub Actions [52124931418](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52124931418) 在 19:10 UTC 仍排队中。

## 复核

[复核器](admission_run_check.py)在含两个基底与评审提交的仓库内创建一次性 Git 索引，不改变真实工作树或引用。初次核对器把无关路径也写入临时索引，部分克隆缺少这些内容，write-tree 中止。现按固定 Rust 子树提取，在原机复核成功。先比对 Node 输出摘要，再对四步应用结果分别比对 Git 对象。可选参数 --logs 和 --cli 核对原始运行记录与可执行文件。运行时使用独立目录，签名检查的构建设置见[先前构建](ARTIFACT_CREDIT.md)。

~~~bash
python3 -B admission_run_check.py
~~~

在上述 34187341 子树的独立工作副本中执行下列命令。CLI 必须指向此次构建的绝对路径。没有更改 GitHub 分支以部署这个旧基底。

~~~bash
cd codex-rs
cargo build --profile signedcheck --locked --offline -p codex-cli --bin codex
export HEPTA_COGNITIVE_TEST_CODEX_EXE="$CARGO_TARGET_DIR/signedcheck/codex"
just test -p codex-hepta-agentd --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
~~~
