# 根执行顺序：新 ROG 两阶段；当前不含实际

本交付只提供源码和待审 normal。没有执行 installer、dual producer 或 saved。不得用源码安装成功替代 dual 算术结果；不得声称是 Colab。

## 1. 源码安装

完整审 SOURCE_ORIGINALS.zip、SOURCE_MANIFEST、9 新 active、3 原数学 active 和 INSTALL_SOURCE.py。`NORMAL_INSTALL_REQUEST.json` 是可审查的完整 ROG process_start 请求，实际 API 字段为 **stdin**；它原字包含 `INSTALL_PACKET.original.json`。安装器在任何 task 写入前核完整源 ZIP、全部 payload、MF 和所有 Python AST，不导入项目/数学模块。

create-only root 为 `/home/qian-qi/HeptaRuntimeTasks/ndu-finite-probability-dual-host-29c21622-v1`。已存在即拒绝；失败后保留原 job/key/前缀，不自动清空或换 key。安装 work90/close30/absolute120，H150、AS256MiB、H512MiB、CPU30/45、单CPU nice15。完整 terminal/start/status/stdout、INSTALLATION 与 receipt 原件由根另存。SOURCE_ORIGINALS 和 source 文件0400，source目录0500，task目录0700。

## 2. 原 producer

根安装准入后只派 `NORMAL_RUN_REQUEST.json` 一次，key 为 task key 加 `-producer-first`。它运行原三个数学模块中的 producer，不启动 DS、模型或 native。保留原正常请求、start、完整 status、全部 read 页和 `producer_once_v1` 的整个 archive/receipt。

正常 source 关闭、完整 archive 和 exit0 只表示 `PRODUCED_UNVERIFIED`。若工作/容量/关闭失败，原件保持，不升级资源、不追加 refinement、不换 key重放。相同 key 的正式平台 reconcile 如 reused=true，核同一旧 job 与原正常请求；不是新次数。全局首次执行没有声明。

## 3. 独立 saved 输入

从正式 H 原封套选取唯一原 content text，**不对其 JSON 数值重序列化**；Python 可以原样读取原文本。将 complete normal/start/status 各原文和 read 各页原文填入 `SAVED_INPUT.template.json`。`producer_archive` 的 path 固定，bytes/SHA 必须和实际 full receipt 及完整原档一致。unknown字段保持null时不可派发。

`PREPARE_SAVED_INPUT.py` 是可选的本地纯元数据助手：读取已有原件文本与实际 archive pin，create-only 写 `SAVED_INPUT.json` 和 `NORMAL_READ_SAVED.json`。它不调用数学核、不验证或伪造实际通过、不接 H。不要把 tool envelope 的重序列化投影当 content text。

最小用法（所有参数为根实际保存文件；不在此交付中执行）：

```bash
python PREPARE_SAVED_INPUT.py --normal NORMAL_RUN_REQUEST.json --start H_START.content.original.json --status H_STATUS.content.original.json --read-page H_READ_00.content.original.json --archive-bytes ACTUAL_BYTES --archive-sha256 ACTUAL_SHA --output NEW_LOCAL_METADATA_DIRECTORY
```

根将完整输入字符串填入正式 saved normal 的 `stdin`，保持其他 argv/cwd/resources/key 原字。saved key 为 task key 加 `-saved-first`。H210、H1GiB，但进程AS仍256MiB；work120/close60/absolute180、CPU90/120，与原合同一致。

## 4. 最终判断

完整收取 saved 的 H正常请求/start/status/全stdout/全stderr/receipt/whole archive，核 source前后与所有成员。核心 `RESULT.json` 的 `arithmetic_relations_passed=true` 只在独立原 suite 实际返回后出现。须同时报告 `qualification/width_goal_met`；LOCAL_WIDTH_MET 和 BUDGET_HOLD 不能混称。原八个完整坏结果、具体拒绝原因和每例区间原件不得省略。

`SOURCE_ORIGINALS.zip` 的本包SHA是 source pin；两个未来实际 ZIP 的SHA未知且不能预填。receipt 在实际 ZIP 外，因为不能把 ZIP 自身SHA递归嵌入。数学模块返回的 actual:null保持原字；H与宿主的真实身份单列完整metadata。

`ROOT_REVIEW.template.json` 是根待审记录，不会自动通过，也不代替源码或实际验收。当前所有通过字段false、所有actual null。仅使用本冻结载体及完整原件；任何后续修复独立身份保留本版。
