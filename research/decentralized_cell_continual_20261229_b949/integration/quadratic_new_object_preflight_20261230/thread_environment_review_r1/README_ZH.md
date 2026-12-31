# 四种子诊断环境闭合：原件索引

本目录保存旧 Colab r1 失败后的只读环境发现、缺依赖拒绝及独立环境准备。旧 request/profile、冻结源、输入、四 seed、2 线程及精确 cache/moments/validation 门保持原样。没有通过环境准备自动准入科学。

- `ENVIRONMENT_GATES_REVIEW_ZH.md`：冻结代码逐件摘要、环境硬门与四种子屏障顺序。
- `ISOLATED_ENVIRONMENT_LOCK.json`、`requirements.lock`：13 个官方固定 wheel，完整 URL/SHA/字节/依赖，共 225,398,633 B。
- `prepare_isolated_environment.py`、`PREPARATION_PLAN.json`：root 已逐字审核的 create-only 准备、完整命令/资源/21项回执。计划文件保留原审核时状态，执行结果另记。
- `STATIC_PREPARATION_CHECK.json`：实际 AST 和全部 Python/活跃依赖约束检查；不是模型实验。
- `pure_dependency_preflight.py`、`PREPARED_ENVIRONMENT_PREFLIGHT_PLAN.json`：只有准备真实成功才执行的独立依赖/线程观察；不读取 checkpoint/原输入，不调用模型或 fit。
- `evidence/`：每个实际 job 的 launch/status/read/stdout/stderr；保留元数据阶段的真实拒绝，不将工具 exit0 等同科学成功。

## 关键已观察事实

Kaggle 正规 readiness job1a2ca20d967-13a23-94d 返回配置账户 refresh 401/UNAUTHENTICATED，未轮换或提交。已注册 cpu08 仅120秒，不能替代本科学600/570秒合同。原 Colab CPU600 affinity 固定1，无普通两CPU参数。

H 在 pocket4 job1a2ca2c8977-13a23-aec 实际给出 cpu.max=200000 100000、Memory1GiB、affinity[0,1]；旧 Laya venv 因缺 threadpoolctl 在数值包导入前 exit2。ROG 已观察解释器为 /usr/bin/python3.14、3.14.4，原repo磁盘可用21,018,128,384B。只读定点检查没有修改 Laya/语音环境，也不据此断言整个主机不存在其他环境。

官方元数据查询保留两项修正：索引实际指向官方 download-r2.pytorch.org；SymPy1.14.0 要求 mpmath<1.4，因此不用观察到的最新1.4.1，固定为1.3.0。ensurepip 不具有预想的 _bundled 目录，方案使用已存在 pip25.1.1 的正式 --python 接口，目标为全新无pip venv。

## 执行身份与边界

create-only staging job1a2ca3da3d2-13a23-d35 实际exit0，5文件摘要/字节精确。准备唯一key b949-quadratic-isolated-env-prepare-20261230-r1，job1a2ca3de4a7-13a23-d3f；最终结论以实际终态及原件为准。新目录为 /home/qian-qi/hepta-decentralized-b949-20261229/quadratic-isolated-cpu-env-20261230-r1。

H准备420秒/CPU100%/Memory1GiB/nice15；390秒是阶段/子命令期限，不声称独立证明的全树硬杀。CPU rlimit是每进程；3GiB目录界是完成后检查，不是内核quota。原科学600/570预算不用于伪装这次准备。PIP_CONFIG_FILE=/dev/null、--isolated、空配置门、离线 no-index/require-hashes/only-binary/no-deps、完整13包集合和新venv逐文件摘要均在原driver中。

官方参考：https://pip.pypa.io/en/stable/topics/python-option/ 、https://pip.pypa.io/en/stable/topics/configuration/ 、https://pip.pypa.io/en/stable/topics/secure-installs/ 、https://download.pytorch.org/whl/cpu/torch/ 、https://pypi.org/project/numpy/2.4.6/ 。

## r1 终态与 r2 独立后继

r1 准备实际 exit2，345.69315053秒；前12个wheel（含完整Torch）精确SHA通过，最后45,571B typing-extensions的TLS握手超时。commands为空、0venv/0install/0model/0science。原4558B回执在 execution_r1/PREPARATION_RESULT.json，SHA be9996d948e62f4a68526b87b4de16947f1bd786c998521649478ec30cca8948。

r2 由root逐字审核，只读复制并重新完整核验原12份wheel，固定13包版本/URL/内容SHA不变；新root/new key，补取仅45,571B。source/plan/diff见preparation_r2；此源码checkpoint仍不把尚未执行的准备或科学记为通过。
