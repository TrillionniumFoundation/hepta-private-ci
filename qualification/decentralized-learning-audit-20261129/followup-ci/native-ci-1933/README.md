# Original CI completions observed at 2026-11-29 19:33 UTC

These are six complete decoded original job logs. Each gzip is losslessly reconstructible; MANIFEST.json records both raw and compressed sizes and SHA256 hashes. No job was rerun for this collection. Actual checkouts for the four Hepta runs were already verified through Git object tree identity; the Chain prospective merge was separately read back and has the exact candidate tree.

| Job | Exact candidate | Actual checkout | Original log |
| --- | --- | --- | --- |
| [141437984812](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46292133405/job/141437984812) | `b81713c2c7632d8c4450e79d2937e633d22bef42` | `28df8a2916e38e2d29a930514ba50bdb2293d6cd` | [gzip](job-141437984812.log.gz) |
| [141444133473](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46294096192/job/141444133473) | `bf1b8d135c0617eed33788bd3006edc0fbf2e1b9` | `fb1120ca1c6d5fe4c1e785ccbca0ccf5adaf056b` | [gzip](job-141444133473.log.gz) |
| [141454965974](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46297551741/job/141454965974) | `7f4aa5ed5bad6facd99c3f556d2e7671b0b18742` | `a76431f4357e4d7ddbdc4319ff040b74beedea2e` | [gzip](job-141454965974.log.gz) |
| [141455275430](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46297687552/job/141455275430) | `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd` | `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd` | [gzip](job-141455275430.log.gz) |
| [141455275607](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46297687552/job/141455275607) | `1380c06d25f35f1fe6e6d7ceda4b13ecfe378cfd` | `100615850b5d2cb4fc8ac2f33378b96f3369103f` | [gzip](job-141455275607.log.gz) |
| [141459034615](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46298857059/job/141459034615) | `61f474fea179440fd47beef543c3834f10d43b43` | `bffff0a9b343af9da44ad7f3936fc422f2c312e8` | [gzip](job-141459034615.log.gz) |

Chain's complete-workspace check_repository passed with 8,758 local links and 1,642 Rust files, but the later original observer-erasure test rejected store.rs. The original repository-truth jobs therefore failed. This is distinct from the separately retained successful canonical entry on a sparse projection. Hepta memory, multi-agent Unix socket and infrastructure failures remain original failures; the research experiments and selected Windows passes do not supersede them.

The [additional status snapshot](../ci-status-20261129T1933Z.json.gz) includes complete single-page Hepta results but only Chain's first 100 of 151 checks. Its pagination_complete=false is deliberate; it must not be used as a complete aggregate count.

