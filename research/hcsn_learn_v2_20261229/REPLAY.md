# 本地复算与离线原生作业

仅使用 Python 3.12 标准库、现成 Git 工具、本机已装 Rust 与缓存的依赖。原生程序以临时工作区运行，不改日常检出。执行前需准备四个本地目录，分别把本研究分支、609a143a、32528c1、26686f18 的检出根记作 REPO、OLD、V2、HISTORY。前三个上游来源与三包基线分别绑定，[来源清单](SOURCES.json)列有 Git 对象和 SHA-256。检出应保留 LF 和原始字节。

~~~bash
cd "$REPO"
set -euo pipefail
T=tools/hcsn/learn_v2_20261229
D=research/hcsn_learn_v2_20261229
sha256sum -c "$D/SHA256SUMS"
python3 -BS "$T/verify.py"
python3 -BS "$T/verify.py" "$D/native.json" | cmp - "$D/CHECK.json"
python3 -BS "$T/test_verify.py" -v
~~~

第一条验证器命令给出独立整数参考，不读取运行记录。第二条核验指定的原生测试输出。独立参考使用无限精度整数和 Fraction 表示有理数，直接计算 (τx + Δt·u)/(τ+Δt) 的向零整数部分，不复用 Rust 里的商余修正。所有 Q24 乘法显式取最近偶数。复核器同时保留所有原始控制分支和重复。它能检查导出的数值、源码与测试结果之间的一致性，不能证明日志没有被伪造，也没有复建控制进程已清理的临时文件。

重新生成单文件原生作业时禁止修改已归档的补丁或树索引。生成器先只用固定来源在临时目录实际施加增量，再比较生成的补丁以及最终索引。资料齐全时，执行程序的显式位置参数为一个或多个含三包的 codex-rs 根。未给位置参数时才枚举本机主目录下名称匹配 hepta* 的检出根，在这些根中只接受清单指定路径和对象。组装采用原项目提供的三包 helper，未取远端数据。

~~~bash
work=$(mktemp -d)
python3 -BS "$T/assemble.py" "$REPO" "$OLD" "$V2" "$HISTORY" "$work/learn.py"
sha256sum "$work/learn.py"
python3 -I -B "$work/learn.py" --all "$HISTORY/codex-rs" "$OLD/codex-rs" > "$work/native.json"
python3 -BS "$T/verify.py" "$work/native.json"
~~~

执行程序将 Cargo 限定为离线、独立 target、单线程。先校验 183 项源文件身份，安装九文件补丁后核对 187 项，构建后列出全部测试。四项新增测试逐一用 exact 运行并读取限定格式的数值。只有显式传入 --all 才继续运行同一二进制的全库测试。未传该参数时，结果中的 all_library_tests 为 false。记录中没有封存模型、原始 journal、进程环境或目录信息。同一平台重跑可核对整数轨迹和树身份，耗时、内存、工具链、Cargo.lock 与整机环境可能不同。
