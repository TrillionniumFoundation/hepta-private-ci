# 固定执行顺序

所有下面命令当前均未执行。root 先实际发布本 source 并保存
`ROOT_ACTUAL_SOURCE_PUBLICATION.json`，并把真实离线26 v3 原正常控制放入
`ROOT_ACTUAL_OFFLINE26_CONTROLS.json`。MF、SHA 参数只能填写原件实际值。
WORK 固定为 `/home/qian-qi/work/ndu-cloud-readiness-release-29c21622-20261226-v1`。

## 1. 一次 owned candidate build

normal h_process_start，executable /usr/bin/python3.14，args：
`-I -S -B WORK/source/build_candidate.py --source-manifest-sha256 MF --qualification-controls WORK/ROOT_ACTUAL_OFFLINE26_CONTROLS.json --qualification-controls-sha256 ACTUAL_SHA`。
cwd WORK；120秒/CPU100/512MiB/nice15；稳定 key 见 PLAN。任何失败停本次。

## 2. 一次不可变新目录发布

读取 build 的原 RESULT SHA，normal 同解释器/flags 调用 publish_candidate.py，增加
`--candidate-result-sha256 ACTUAL_BUILD_RESULT_SHA`，其它 source/qualification 参数同一原字。
120秒/CPU100/512MiB/nice15。该步不修改 wrapper/map；保存 normal request/start/status/logs
与 published_release_v1 完整原件。失败不删除、改名或重新运行。

## 3. 三个 normal CAS step

normal_operator.mjs 是 functions.exec 原样源码，不是 Python 程序。先在
`cloud_release_operator_v1/input` 放当前实际 INPUT：
action=apply，mode=activate，step=0/1/2，以及 source_manifest_sha256、
module_sha256、source_publication_sha256、candidate_result_sha256、
published_result_sha256、qualification_controls_sha256。
step0 previous_decision_sha256=null；其余填刚才真实 decision SHA。
每次加载的代码须逐字匹配 SOURCE_MANIFEST 中 normal_operator.mjs。
代码每次最多一个生产 CAS，不能用同 input 重试已开始的 step。

三步实际 decision 由 root 原字绑定成 ROOT_ACTIVATION_INDEX.json
（完整字段见 QUALIFICATION_CONTROLS_SPEC）。未知状态只 action=observe，原 step，
不自动形成成功 decision。不要把 stdout 简报当全部原 tool return。

## 4. 每平台一次正常观察

normal executable /usr/bin/python3.14，flags -I -S -B，脚本 observe_readiness_once.py。
source/candidate/published/qualification 的 SHA参数同上，再加
`--activation-index WORK/ROOT_ACTIVATION_INDEX.json --activation-index-sha256 ACTUAL_SHA --provider colab`；
下一次 provider=kaggle。每平台独立固定 key，270秒/CPU50/2GiB/nice15，顺序执行。
实际 CLI 为 `hepta-compute evaluate --provider PROVIDER --account qiqian --accelerator T4 --timeout 20 --json`。
这两个正常请求只能在资格与发布门真实通过后由 root 发起，不能凭本文件运行。

每次 output 固定 observations/PROVIDER_v1，原件已有则拒绝，不自动新目录。
保留完整 stream/PROCESS/RETURN/RESULT/MF/ZIP 和外层 normal control。
返回是否 ready 必须读取实际 payload；没有成功容量推断。

## 5. 恢复

同 normal_operator，mode=restore，step0/1/2依次是compute/kaggle/colab。
传同发布身份，以及对应真实 activation_decision_sha256；第二三步还绑定本次 restore
前一步真实 decision SHA。已是原字只保存 skip decision，第三方字或未知先前写入阻断。
恢复过程不删除任何 source、candidate、release、旧失败或原控制。
