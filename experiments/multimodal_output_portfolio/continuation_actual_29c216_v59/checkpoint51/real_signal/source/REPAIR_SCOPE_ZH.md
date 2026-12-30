# 4a09 → v1r1 精确修订范围

父 MF：4a09a20255045fe90fd7ce18ff9b9569b3c35cff67d34d9bb8ae9f257f3d1b5c。父完整 source ZIP：58,814 B / 7ddf90c5f4e556f962bdf4b5d422f9ab19c39a47dff7a21233595ebec5638469。

独立同行 REVIEW：12,228 B / 2b219df8325369ef7fd3cb5acd5c387bc420ee3c9ef33e889ea4ed9b4c9865e4；SUCCESSOR_CHECKLIST：7,482 B / 1e257f510c09578fc786b17d6a0c86e6541eed471a03d03ebac5ad24d59e281e。

仅三份 active 改动：

- `stub_io.py` 新增 `exact`，原所有函数和类完整 AST 不变，parser/Writer/读全/源 snapshot 的原流程不改。
- `RUN_STUBS.py` 只改新 task、root review 的严格比较、固定 review/interpreter 身份和 source-after 严格比较。八 child 的启动/捕获/关闭/限时流程原字保持。
- `CHECK_SAVED.py` 新增完整 RS-B01/RS-B02 关系核对，以及新 task；main 的限时/资源/失败关闭流程保留，输入和 receipt 采用严格全 schema。增加对原 writer 确定格式的单盘 STORED ZIP local/central/EOCD 完整检查，无重新计算案例或观察过去 OS 的声称。

`case_child.py`、`subject/ds_lifetime.py`、`CASE_SPEC.json`、`RESOURCE_CONTRACT.json`、两份 root 模板全字保持。SAVED_INPUT 模板只替换 task 路径。README/AUTHOR_STATIC_REVIEW 更新为新源码事实；旧前像完整保留。provenance 只作来源，不由 active 加载或执行。新 installer 与旧可执行代码仅 ROOT、MF、ZIP pin 和固定成员数四项 literal 差分；原 60/15/75、CPU/AS 与 create-only 操作不变。

原 source 和同行完整 ZIP 只放 delivery，不再次嵌到新 source，保持原 source count / expanded cap 和安装 stdin 上限。所有 future root flags=false、actual=null。旧 HOLD 不变，新源码静态闭合不替代独立 peer、真实 capture 或 saved 准入。
