# High-hazard 全射线保存数据证明

原唯一运行已完成，完整两族各 1536 行、6144 个端点组合 margin 全部严格为正。HCSN 的 358781 个合法 F32 halfwords 与 EWMA 的 58302 个合法 halfwords 都由仿射端点证明覆盖，无需逐词遍历。保存行独审另核 3072 行与汇总，结果 PASS。

结论限定原 1536 个已暴露历史、原十二假设 q 模型与已声明的 F64 读出界：两条射线的二元决策全段不变。读出值并非恒定；这不排除 Brier 或校准差异，不证明真实环境 posterior 正确，不覆盖新样本或动态 First-Passage/Reset。原质量仍 10/12，production=0；原 360 秒与严格 v5 资源合同失败不改写。

`archive/WHOLE_RAY_COMPLETE.public.zip` 保存完整证书与输入闭包。每成员原字/公开投影身份见 public projection manifest；源码和逐行证书保持原字。六份 JSON 元数据为显式投影，去除真实能力值和未逐对象审查的可取回 Git 定位符，不可代替原始可执行准入文件。原私有 35 成员 ZIP 保留在原 ROG 路径，未上传公开 Git。

归档 v1 成功复制原件，但首次公开扫描未递归解析工具 content.text 内的 JSON，因此 v1 公开包保留且不发布。v2 新身份只重做归档/脱敏，发现并删除一个真实能力值；原私有 ZIP 在 v1/v2 逐字一致。所有归档新增 numerical/model/head/score/reference/native 调用均为零。

本目录无分支更新，由 root 独占统一发布。
