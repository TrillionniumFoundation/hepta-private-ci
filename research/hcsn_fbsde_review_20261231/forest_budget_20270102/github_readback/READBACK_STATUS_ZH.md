# 独立 GitHub 原件读回：排队阻塞

唯一 run 53278052494 / job 164994091440 在 2027-01-02 09:34:29 UTC 仍为 queued，距创建时间 09:24:17 已 612 秒。步骤与 logs_url 尚为空；专用 job logs 接口返回 404 BlobNotFound，run artifacts 为空。尚未获取 HCSN_GIT_ORIGINALS_MANIFEST、SUMMARY 或任何科学输出。

因此远端断言数、案例数、源码 before/after 和科学成功状态均不可确认。不能把本地 1977 检查结果写成这个 GitHub run 的结果。GIT_TREE_ENTRIES.json 为空，尚无可以直接挂载的远端原件 blob。

已独立读取冻结提交 173981a582ac9990a39440c8823e7fa51cb74355 的九个科学输入文件；每个文件的 UTF-8 字节 SHA256 与 SOURCE_FREEZE 一致，Git blob SHA 也复算通过。详见 REMOTE_SOURCE_VERIFICATION.json。冻结输入验证不等于远端运行通过。

全部查询保持同一 run/attempt，未 rerun、未触发任务、未写分支。达到十分钟排队阈值后停止重复轮询，保留真实状态，待该唯一 run 有实质状态变化再继续原件读取。verify_readback.py 已准备好，读取真实 manifest 与原件后可核对逐文件 bytes/SHA256/Git blob、源身份、实际检查及覆盖计数，并生成直接 Git 树条目。
