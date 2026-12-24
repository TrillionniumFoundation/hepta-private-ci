# 历史 v3 source-only 冻结说明

下文为 v3 发布时记录；实际 prepare 因共享来源首个归档缺失失败，见 V4_CHANGE_ZH.md。v3 仍未执行任何子 Git/Cargo。

# v3：仅修正已观察到的子进程 stdin 打开方式

v2 prepare H 1a2a56dfe73-d253-16e02 actual exit 0，原 RESULT 24897 B SHA 1456fbd17963ca46c6940c55920ce5bbf0dde639f750d6740b2eae87d628cca6。
固定 cache 2511 文件 / 411184266 B 与 harness 47 文件 / 1174726 B 已完整复制并逐项核目标 SHA；此事实来自该 RESULT。
v2 core_metadata H 1a2a5742f1b-d253-16e74 actual exit 1，原 RESULT 8719 B SHA ffe7e2c03dde2e6f97b0049afa4a7f90d4eda1041675c837f501032c6cd2717b。
第一次 Popen 启动只读 git_head_before 时发生 PermissionError: [Errno 13] Permission denied: '/dev/null'；returncode=null、child CPU=0、子命令 EOF=false。
H 外层输出是 complete/durable/confirmed 且双 EOF；不能据此外层终态把未启动的子 Git 标成执行成功。Cargo 与 state_id 未运行。
完整公共原件包为 /home/qian-qi/.cache/ndu-native-offline-admission-execution-review-282018167c22-v2/MANIFEST.json，SHA a00718efa33d00f1f3c886f05f8dc5eb5cacec5272a18e4a9c6e763ee249d74f；原始 H nonce 回包仅在私有审阅目录。

## 唯一运行逻辑改动

source/bounded_process.py 原 stdin=subprocess.DEVNULL 改为：
```python
with open("/dev/null", "rb", buffering=0) as null_input:
    process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=null_input,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
```
父进程提供已打开只读 fd；Popen 正常返回或抛错都由 with 关闭父 fd。子进程接收常规 EOF 输入。
这避免本次由 DEVNULL 路径造成的隐式读写打开；不增加 /dev/null 或其他外部路径的写权限。
source/isolate.py、source/owned_copy.py、source/supervisor.py 保持 v2 原字节；timeout、进程组 TERM/KILL、EOF、资源计量、lock verifier 与固定缓存集合不变。

## 新身份与仍未证明的项

独立新根 /home/qian-qi/.cache/ndu-native-offline-admission-supervisor-282018167c22-v3；只在此根后续新建 execution_v1。原 v1/v2 源、失败记录、原 Native、原 tests 和已存在 caches 不改。
CONFIG/REQUESTS 只更新新根/固定 key/历史来源；限额不提高，新一轮 prepare 只是同一固定字节集合的独占复制。
v3 当前仅 AST/JSON/字节冻结；0 v3 prepare、0 v3 metadata、0 build、0 Native、0 原 Rust tests。根审阅发布后逐阶段授权。
修正不能预先证明 Cargo 实际解析/内部文件打开/编译或原生 readback 成功。任何未知终态保留原身份，任何确定失败保留原结果，不换 key 重放。
