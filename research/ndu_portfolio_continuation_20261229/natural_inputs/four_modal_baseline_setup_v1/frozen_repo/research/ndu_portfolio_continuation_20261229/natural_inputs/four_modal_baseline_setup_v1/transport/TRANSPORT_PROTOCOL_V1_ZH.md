# 四模态完整 setup 对照：独立运输协议 V1

状态：SOURCE ONLY。本包装只绑定和搬运既有冻结字节；构建阶段不导入科学模块、不调用模型/native、不分配运行实例。最终包及唯一实际命令须经过 root 末审，由 runtime 单独执行。

## 科学与实际输入身份

科学源是已审79件 SOURCE_FREEZE_V1.json（19,921 B，045ac8cdb16feb58caf7208392c644cee7ac2ce6af089273b7f727ffb405e979），canonical目录为 research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1。它保留原57源，新增对照源单独命名；不重写原 A。

模型来源是原15个私有文件共1,605,515 B，内容、权重选择、seed均不改变。新增14个实际取证/审计原件由 f0df07afb6f748351e12d68f8d9fdc484c70999eece915904ecb5690265eb9d1 原 manifest 冻结，共26,964,542 B；包括 A 原终态私人 Tensor 和原 finite binary ca7ae31b…的23,645,016原字节。共29件、28,570,057 B。构建只hash/copy，不反序列化原终态或运行二进制。

原14件manifest保持原样。ACTUAL_INPUTS_EXECUTION_V1.json只把14条绝对路径映射到新的隔离 prerequisites；每条bytes/SHA不变，另有完整path revision。原A自身的七前置manifest作为原字节证据保留，不重写其内部历史路径。模型old/video输入仍按原basename分组。

## 唯一科学入口和预算

薄entry只解开源码packet和driver，在新的OS进程启动driver。driver逐项验证并落盘canonical源码、模型输入、14实际原件及运行freeze。它读回真实cgroup v2 memory.max=2,147,483,648 B及自身成员身份，再给子进程继承AS2GiB、实际affinity1或2、Torch2threads/interop1。AS和aggregate分别记录，不互相替代。

唯一科学argv是 evaluate_baselines.py --mode full，带明确 --repo、--three-inputs、--video-inputs、--output、原science freeze/SHA和执行actual manifest/SHA。科学入口原参数不变：26独立baseline子进程、原A只读复用、3次原finite事后audit、全部输出seal后999个Decimal请求；没有新的NDU部署求解、原A重跑或训练。严格优势不是通过条件。

新科学协议已声明600秒整树、540秒entry、各baseline40秒内部/45秒外部、各native30秒/10^7工作/45秒宿主。原ff8d helper硬拒绝大于240，因此不能假称它逐字支持600。新 baseline_setup_supervisor_v1.py 只改该输入上限及错误文本240到600，SHA8ab67a16…；原ff8d完整字节保留source_history，精确diff保留。收养、杀进程、ECHILD和失败行为完全沿原已资格机制，不修改provider限制，不因此重跑清理夹具。

driver等supervisor最多608秒，加固定终止/回收边界；只有其complete_tree_quiescent=true才读取最终日志、hash或归档。原生另session/leader先退出仍由独立subreaper收养并清理。算子、子进程或总树失败均留下原件，禁止重跑来补成功。独立 operator 外层900秒覆盖构建输入/归档/有界清理；它不是把600秒科学门抬到900。

## 正式路由边界

包绑定本阶段新 PROFILE_COMPATIBILITY.json 和 INSTALLED_PROFILE_SOURCE_EVIDENCE.json。真实正常只读核验表明已装private Colab profile无aggregate cgroup保证，原finite ELF超过4MiB单件与8MiB总帽；29输入还超过16件。没有提交plan/分配实例，也不称收到provider拒绝。Kaggle对应合同未建立。原provider帽不变，原ELF不strip、不拆进源码或公开包。唯一拟执行根为 continuation-20261229/execution/four_modal_baseline_setup_actual_rog_v1。

ROG源码入口有独立512KiB文件帽；最终manifest记录实际字节及是否满足正式provider的256KiB源码帽。这只是ROG文件边界，不声称改变正式云合同。所有能力不兼容证据和原始身份保留。

## 公开白名单和失败保存

公开结果白名单精确402条：root资格/来源/环境/A重用与轨迹seal；26子进程各自结果、费用、来源、环境、prefix元信息及父进程日志/回执；三个固定链的原始TSV/layout/native stdout/stderr/receipt；Decimal完整原件、失败原件和所有比较。最终资格只按固定schema、26路径/27策略、0部署native/3事后audit、999参考请求及原来源/输入不变判定，不看优势符号。

所有PT、SQLite及sidecars、未列文件默认私有。科学源79件只一份；包共96来源项另含source freeze、manifest映射、两路由、运输、旧supervisor及RUN。原raw、权重、原A私人终态、ELF不嵌入公开source。运行产生的prefix/final/FAILED_LATEST_STATES Tensor分入私人Tensor ZIP；owner及其它未列取证进入私人state ZIP。

三个分类保留原ZIP，逐个CRC/hash；若输出ZIP超过4MiB则按2MiB连续byte parts保存并验证重组SHA，不重压/替换原件。这仅是已授权ROG输出封装，不是入站绕帽。总输出parts帽96MiB，越界或封装失败仍保留科学结果且不重跑科学。只有科学树先静止才读这些内容。

包装会再次核对隔离和原始29输入、所有96来源、cgroup上限；最终RUN_RECEIPT同时记录科学/运输壁钟、返回码、whole-tree清理、每进程AS和实际cgroup。科学失败、证据写入失败和运输失败分开记录。原 A 的TAIL/coverage false不在本阶段改成true；模型数值前缀比较不伪造A缺失的中间状态或声称完整Binding相同。
