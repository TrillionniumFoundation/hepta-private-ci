# 027 installed-product controller sources

This addendum supplies the final `controller027-r4` source directory and the
`controller027-factory-r1` entry used for the actual signed and installed 027
product. All eight source entries preserve their production bytes. The final
Java manifest is r8 and the packager is r5. The earlier r2/r3 source history and
reports retain their original meanings.

The five r4 files must stay together because their source identities are checked
as one source directory. The factory's three files must also stay together.
`signature_jar027.py` is intentionally present in both directories and is the same
Git blob. The unchanged HTP fragment reuses its existing parent blob. The numeric
`APP_UID` admission constant is already present in the fixed public parent; it is
retained exactly, while device serials, boot IDs and private session bindings are
excluded from this addendum.

## Create a controller from actual installation evidence

The factory requires schema `hepta.027-controller-host-factory-input.v1` and the
actual signed APK, successful normal-install result, complete build evidence,
original controller dependencies, typed HTP consumers, protocol modules, and
verified Java/ApkSignerTool inputs. Those deployment-specific files remain in the
operator's private workspace. No placeholder installation is accepted.

```sh
python3 -I -B factory027.py --input /absolute/FACTORY-INPUT.private.json --input-sha256 REVIEWED_SHA256 --check-only
python3 -I -B factory027.py --input /absolute/FACTORY-INPUT.private.json --input-sha256 REVIEWED_SHA256 --create
```

The factory verifies actual historical installation evidence and writes a bound
controller. It does not execute ADB, sign or install an APK, create a display or
run the controller. Each later phone session still must pass the original live
identity, lock, epoch, idle-domain and virtual-display guards.

## Public signing-preparation template

`../host_identity/deployment/sign027-r2/prepare_signing027_r2.template.py` is a
configurable public template, **not the exact source used by the actual signer**.
The production preparer contains private deployment paths and recovery identities
and is represented by its fixed byte count and SHA256 in the template review.

Fill a private environment JSON using the five fields in `environment.example.json`.
The example is deliberately non-operational. Retain the original byte-pinned
evidence files and use their actual recovery identifiers. Then invoke:

```sh
python3 -I -B prepare_signing027_r2.template.py --environment /absolute/ENVIRONMENT.private.json
```

The template retains the original artifact digests, helper functions, evidence
checks and one-time new-release-directory requirement. Its configurable path and
task fields cannot turn unmatched evidence into a successful preparation because
the original evidence byte identities remain checked. The template was syntax
and transformation checked; it was not run against a phone or used to sign a
second APK. The actual production source and all actual result files remain
unchanged.

## Actual status and remaining acceptance

`ACTUAL-027-DELIVERY.public.json` and `ACTUAL-027-DELIVERY.zh.md` cover the real
Java r7 / r8 manifest, APK r5 audit, signing, normal installation, and HOST
controller-factory chain through 2027-01-01 05:57:03 America/New_York. They do not
incorporate subsequent owned-display sessions or claim NPU/business acceptance.
The installed state at that snapshot still used the prior GPU configuration;
later UI selection and real App UID inference are separate observations.

This addendum does not publish device dumps, SDKs, binaries, credentials or the
88-file experimental model history. The 316-state Notally route remains distinct
from a generally qualified foundation model. It does not declare every blocker
closed or every application tested.
