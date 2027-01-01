# Indexed12 Actions：接口先行、精确供应、一次模型组合

这是独立的 **SOURCE_ONLY** 候选。没有运行本包、供应下载、安装、接口控制、模型、ELF或任何云任务；没有写分支或触发CI。Root 负责最终准入与唯一 fresh push。本包不改已发布的381个绑定源及其模型、路由、ownership或阈值合同。

## 审阅入口

- `source/actions_once.py`：两种独立模式的真实 Linux owning supervisor。接口模式只有原owner的一次调用；模型模式先重核同run接口原件，再依次完成A、B、venv、install、pip_check、installed和原model152 owner。
- `source/env_supply_worker.py`：原成功Native176供应器的有限资产清单改动；39wheels和Python源包逐字同锁，新下载合计44对象306218450字节。
- `source/seal_delivery.py`：已知owner终态后的纯字节manifest，未再次调用接口、模型或ELF。独立delivery副本纳入每模式160MiB预算。
- `pft-runtime-indexed152-v1.yml.template`：只有新admission路径push触发。固定checkout/setup-python/upload action；接口完整上传成功后才可进入模型步骤。模板尚缺Root最终admission SHA，不是已安装workflow。
- `ROOT_ADMISSION_TEMPLATE_V1.json`：两个具体授权均为false，fresh parent待Root填写。不可把本模板当实际准入。
- `source/SOURCE_FREEZE_ACTIONS_V1.json`：精确12个新bound文件；上游381源由其原freeze独立约束。

完整预算、负结果语义和失败留存边界见 `ACTIONS_PROTOCOL_V1_ZH.md` 与 `RESOURCE_BOUNDS_V1.json`。所有最终文件在交付manifest逐项绑定。

## 保留的真实历史

`history/local_interfaces_before_child_v1/`保存Root唯一的本地接口尝试原件：原owner在`/proc/self/task/5/children`得到ENOENT，尚未创建child，API/model/ELF均0。它是ownership环境失败，不是接口资格结果。该原件没有被新Actions候选替换，也不绕过原proc检查。

`history/upstream_publication_v1/`保存Root已发布f873bf1a的完整receipt、路径计划及状态说明。它证明源的发布，不证明实际模型组合通过。

`baseline/`与三份`NATIVE176_TO_INDEXED152_*.diff`保留成功供应器到新namespace的完整文本变化。`history/pre_freeze_review_snapshot/`与三份`PRE_FREEZE_REVIEW_TO_FINAL_*.diff`保留最终封存前的边界强化，避免把早期已读快照冒充最终版本。准备时的临时生成文件只纳入私有Library保全，不是本次运行输入。

## 结果解释

模型正面预期为152forward/2032positions，其中88个field请求最多调用88次固定Hepta native runner。完整native stdout/stderr和独立native CPU/RSS仍然未知；原runner只提供SHA及解析report，不能从新外层wait4推造这些字段。每次真实模型/路由原件、Session safetensors、父参数恢复及代价由原冻结owner记录，新外层只做全量保全与逐层成本区分。

固定fixture完成但科学门为负时，应原样保留`completed_negative`。只有完整已知终态、来源前后相同、完整库存、实际artifact收取才构成技术完成。UNKNOWN、满盘、输出超限、上传失败均不得自动重跑或宣称完整。该单runner实验不证明生产adopt、多运营商网络效率或全分布知识保持。
