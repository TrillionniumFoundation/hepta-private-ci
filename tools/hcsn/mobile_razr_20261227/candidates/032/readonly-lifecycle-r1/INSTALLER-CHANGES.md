# Required 030 → 032 installer mapping

The actually used qualified installer is:
`/home/qq/hepta-razr-daf91a-20261231/release022/product030-monitor-completion-r1/installer-source-r1/install_hcsn_candidate030_functional_r1.py`.

The source and helper hashes are recorded in INSTALLATION-MAPPING.json. Its original successful 030 install receipt is frozen at 206750 bytes / 64657450b554ce69fee8a67bcd48552b4ea8f0b279d90e182c6534b009e3037e. Do not rerun that entry: it is bound to old029 → 030 and a consumed execution intent.

Necessary changes for a separately named new entry, preserving all existing guards:

1. In `Install.execute`, `identity-before` and `identity-preinstall` currently require 568766029 and OLD_APK_SHA; replace with the exact currently installed030 identity. `identity-after` currently requires 568766030; bind it to the actual signed032 identity.
2. Replace the release root, UPGRADE_SCHEMA, parent INSTALL-BINDING/RESULT refs, OLD_APK_SHA, SIGNED030_SHA, functional scope/gate, final build/sign schema and exact signing input/RESULT refs. The new destination needs its own absent execution intent and output directory. Do not relabel historical 030 evidence.
3. `require_parent_install` must consume the actual passed030 install, preserve serial/boot/cert/settings/runtime/current preferences checks and mark it historical, not fresh idle.
4. `require_upgrade_metadata` must bind the actual032 functional scope, final build and independent method delta, actual signed APK size/hash, single signer invocation and original certificate. It must preserve unsigned/signed payload equality and original tool pinning. The old030 functional gate cannot be passed off as a032 gate.
5. `require_current_release` is hardcoded to an earlier readonly029 release, state, task and quiescence. It must require the real original Calculator030 release/recovery and independent absence observation once root has it. A display -1, stale empty stdout, disconnected transport or historical General release is insufficient. No new identity may declare the old owner released.
6. Preserve the shared operation lock, all native-unknown-cleanup latch checks (any object or lstat error refuses), original current idle census, users/targets, full runtime/preferences and physical-main/cover observations. Keep fresh preinstall rechecks immediately before the one package-manager invocation.
7. Preserve the existing accessibility module and concrete live ServiceRecord / non-null Binder / system-client acceptance before and after the upgrade, alongside the settings preservation check. Merely matching enabled-service text is insufficient.
8. The phone is now reachable through a root-reviewed wireless endpoint. A new transport binding must still prove the original hardware serial and boot. Do not replace hardware identity with the endpoint string. Root's freshly qualified observation domain supplies that binding.
9. `require_current_selection` and GPU runtime checks must consume fresh actual settings. There is no runtime migration in this candidate.

This file only maps required changes. No phone command, new installer qualification or installation is claimed.
