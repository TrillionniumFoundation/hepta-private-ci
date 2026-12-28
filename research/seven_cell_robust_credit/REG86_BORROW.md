# 记忆库打开时复用一个 SQLite 连接

[修改与回归用例](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f5954100e904aec95b0e46801109e80b3b59f9e6) · [上轮基线](REG76_STARTUP.md) · [计时构建](reg86_build.py) · [依赖与程序摘要](reg86_build.json) · [启动器](reg86_launch.py) · [预跑](reg86_pilot.json) · [原始八对](reg86_full.json) · [校验](reg86_review.py) · [复算](reg86_review.json)

## 改了什么

CognitiveStore 在每次打开时验证存储。原流程从池里逐次取得连接。新流程在 verify_store 开头借一次，复用到当前投影指针检查完成，随后显式归还。前段 15 次查询包括迁移账本的两条和一次结构清单。保留原语句、顺序、错误类型、自动提交和验证职责。没有增加覆盖全程的事务，因此各查询仍可能观察到不同提交。不能据此主张一致快照。较长的单次占用对其他并发使用者的延迟影响仍需测试。

后面五个验证器可向同一池另借连接。若池只有一个槽，必须在调用前释放前段的借用。错误分支依靠 Rust 返回时的析构归还。新测试实际核对最大连接数为 1，并在同一池中完成成功、拒绝错误所有者、再次成功、关闭。十秒上限只用于发现卡住的单元测试。服务时限仍为四秒。

## 包级验证

在原 Rust 子树 c900ea4076c01ef2268afdc0066a858e373ea042 的独立副本只改变两个文件。经格式化、暂存和差异检查后，测试子树为 d6d670b8683aecfec6836f0f0629ad8641c397e4。发布后重新从分支树核对，子树相同。第三方依赖编译有警告。

|步骤|实测|
|---|---|
|独立构建和包测试|1174.34 秒，含依赖编译和主机额外压力|
|nextest 运行|21.194 秒，307 通过、8 跳过、0 重试|
|JUnit 复核|307 个用例，无 failure 或 error，含新增的单连接用例|
|独立同树副本执行 just fix|116.14 秒，成功，未改动文件|
|格式化|干净副本没有待编辑文件。另在包含两个已暂存变更的副本执行 just fmt，工作树与受测索引仍相同|

测试日志 SHA-256 为 b266395554e9ac5aa3c4d36ccbfa9070cf42e976928bc8e77ab1d626e9ee3fea，JUnit 为 eba745169966881c7c04eb8ca102bf7901d31849720cad0351867ce521f53f70。日志在运行端，包含机器路径，仓库仅记录摘要。此处没有重跑下游代理包或整个工作区。

~~~bash
cd codex-rs
just test -p codex-hepta-memory --cargo-profile signedcheck --locked --offline --test-threads 4 --retries 0
just fix -p codex-hepta-memory
just fmt
~~~

## 启动费用

两库单独构建，链接同一组 22 项直接依赖，使用相同的 REG76 模板助手和计时源。两边都从一次独立进程的封存空库复制到自己的可写文件。每批 16 个进程，每个进程四次初始化、检查和关闭。每次有代理和观察者两个记忆库。共计每批 128 次记忆库打开。配额为 0.25 CPU、100 毫秒周期、2 GiB、零交换、256 项，绑定同一个逻辑 CPU。试验用单连接配置。默认多连接环境的收益可能不同。

预跑的单对结果略有倒退。原版 CPU 为 1.169004 秒、墙钟 4.694 秒，新版为 1.186884 和 4.779 秒。正式比较沿用既定交错顺序，共八对，无剔除。启动过程中读取的系统事件计数为字符串，首次复核把零字符串误当成非零，改为先转整数后复核原始文件，未重跑测量或改动数据。

|整批均值|逐次借用|复用连接|降幅|改善对数|
|---|---:|---:|---:|---:|
|配额组 CPU 秒|1.238714|1.166023|5.87%|8/8|
|墙钟秒|4.947602|4.662873|5.75%|8/8|
|两类记忆打开 CPU 秒|0.674106|0.617938|8.33%|8/8|
|墙钟四秒内|0/8|0/8| | |
|CPU 1.025 秒内|0/8|0/8| | |

依次去掉任意一对，总 CPU 的降幅在 5.29% 到 6.51% 之间。新版最快的一整批仍为 4.305 秒，最少 CPU 为 1.078587 秒。每次测试只覆盖启动和收尾，不包括真实任务、签名、采用、观察持久化和新进程恢复。Linux 实际计量，Linux 和 macOS 各自复算相同。四秒门保持开放。

## 复现费用对比

用有匹配依赖指纹的原始 signedcheck 目录。RS 指向旧子树的 codex-rs。NEW_RS 指向新子树。将本目录的脚本、REG76 的源和摘要复制到干净的临时目录，使用绝对路径变量。新计时在另一个工作目录中使用自己的程序摘要，避免覆盖原表。

~~~bash
set -eo pipefail
python3 -B reg86_review.py | cmp - reg86_review.json
cp "$NEW_RS/hepta-memory/src/cognitive_store.rs" candidate.rs
python3 -B reg86_build.py "$RS" "$TARGET/signedcheck" > reg86_build.json
mkdir pilot full
for label in pilot full
do
  cp reg86_launch.py reg86_build.json reg76_launch.py lineage_source.py "$label"
  (cd "$label" && python3 -B reg86_launch.py .. "$label") > "reg86_$label.json"
done
python3 -B reg86_review.py
~~~
