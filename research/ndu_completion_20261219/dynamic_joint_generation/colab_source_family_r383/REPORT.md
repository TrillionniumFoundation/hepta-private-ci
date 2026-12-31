# Fixed family fixture actual and dispatcher identity join

## Actual qualification

Exactly one original UNIT_REQUEST ran as durable H job 1a2cd681d68-13a23-554c. The new directory's test source was created with create-only h_text_editor; both runtime sources were create-only h_binary_write. All three complete source files (63,602 bytes) were read back before the unique launch. The H launch returned reused=false, not a duplicate reconciliation.

All 11 stdlib fixtures passed. The process exited 0 with full, durable, synced, untruncated stdout and stderr; both streams reached EOF at their full exact sizes. stdout: 883 bytes, 80ddc26aeadb0fdad6078826209734931be717c93d7e834d4fa99cf881b86e1b. stderr: 1,383 bytes, 49e15a02d8660de7c696c9398e100907c0a8f3e51ec3ee33ec2e0513a4909aec. After exit, all three files were read in full again; complete text, SHA, byte counts and per-file versions were unchanged. The script's own before/after pins matched these independent remote reads.

The registration reader/dispatcher were explicit local doubles. This qualifies selector acceptance/rejection and the registered-source call site. It neither executes normal routing nor installs or closes a provider resource. No SDK/provider/science call or normal ledger access occurred.

The frozen SOURCE_ONLY request/freeze files are retained unmodified as the pre-execution sources. The actual receipts separately record execution. No changed source is being retroactively labelled as the executed candidate.

## 17b14 and daaea are separate, source-bound layers

1. The retained normal account shell entry pins system Python and connection_dispatcher.py (b12132742000592ea6c440621db9e98208dcb1dcbdfaff986e727046c9cce407). It uses a fresh isolated interpreter.
2. connection_dispatcher.dispatch_plan verifies and loads outer release_dispatcher.py (daaea271e589e639b8cd914773429e1733fac7aa3b5d243b93fab7ca21b7606e). For these maintenance commands it calls original.make_plan. Its main then execve's the returned command.
3. Outer make_plan, lines 648–705, selects the unchanged current manage-control closure (c8864d627eccfd3edaf9a7d0dc0080c91ad43300e49d2eb769ac33e7c3cff2c2) from release-map.json. _verify_release verifies its whole manifest and SDK interpreter. The returned command starts that closure's account_launcher.py in a fresh isolated Python process.
4. account_launcher.configure, lines 17–26, puts its own RELEASE directory at sys.path[0]. Its main, lines 182–205, chooses manage_colab.py and calls runpy.run_path. The outer process/module namespace is not inherited across execve.
5. manage_colab.main's existing CPU600 command branch imports cpu600_stage_control_v1.cli; that module imports cpu600_stage_io_v1. IO registered() imports release_dispatcher by module name. In this new interpreter the selected control directory is first on sys.path.
6. The real file at /home/qian-qi/.hepta-colab-releases/current-contract-control-stage-cpu600-9356-v1/release_dispatcher.py was independently read completely: 31,582 bytes / 17b14ce00e6ce19f11580467662c0ab884849273377e3c9ed84a94cd8e66b264. The same read returned that directory's account_launcher.py, 10,561 bytes / 6fea463d8a842193823f7629be35a60954f5e7aa847619301e29399e8370726b. Both match the retained full control manifest.
7. IO registered() lines 436–453 verifies that inner module's file hash against c.DISPATCHER_SHA, then calls its make_plan for the original run status --local. Inner make_plan lines 557–597 verifies the original ledger-selected runner and all retained release sources without exec. Therefore the configured 17b14 hash is the correct inner source; substituting the outer daaea hash into the contract would be wrong.

The original source-family mismatch is a different blocker. The two qualified changes admit only the exact original 491247/2943b pair with the unchanged protocol/phase/diagnostic identity, while retaining the old family and rejecting crossed identities. They do not change any claim, endpoint absence, worker-ended, original event, plan/source/CAS or release-effect guard.

## Versioned deployment remains separate

No new control directory was deployed, no global release-map/control changed, and no normal plan/close command ran. A scoped successor must route only this original account/key/job/request's three CPU600 maintenance commands to a copied, fully pinned control closure; all other routes and pending old plans must continue using the exact retained closure. It must not route generic stage-inspect through an unregistered control. The unchanged normal hepta-compute router remains responsible for request/account locks, normal source/input joins, complete manager response and exact plan CAS.

An installation/rollback proposal follows separately. A fixture PASS is not a live resource-close qualification. The original invocation's preparation/upload failure, sticky normal unknown status and four-GET read-only observations remain distinct evidence.

## Receipt privacy

Full source and stream originals are included. H launch/terminal fields containing launch_nonce are excluded from ordinary publication: those two files are explicitly labelled projections. Exact original launch/terminal bytes are retained separately for private Library evidence. No projection is labelled a raw original.
