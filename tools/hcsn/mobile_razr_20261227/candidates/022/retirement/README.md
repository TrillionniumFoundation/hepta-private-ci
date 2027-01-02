# Cold-start dependency regression found after 023 upgrade

The 143-file cleanup removed a historical `mobi048-app-owned/.../app-receipt.json` still referenced by the surviving terminal session. The running 022 process had not re-read it. On 023 cold start, the unchanged diagnostic recovery code detected the missing receipt and correctly blocked Start. The prior live FD/maps and idle checks were insufficient to qualify cold-start dependencies.

The original deletion and uninstall counts remain accurate. They must not be read as evidence of a successful cold-start retirement. See [COLD-START-REGRESSION.json](COLD-START-REGRESSION.json) for the exact missing file, original hashes and observed state.

Root is repairing access to the existing native recovery confirmation. The original busy guards, archive transaction and repeated process-inventory checks remain in force. No replacement receipt or success flag has been fabricated. Further cleanup of diagnostic-owned files requires both reference closure and an observed cold start. The 023 Notes attempt did not Start or execute NPU inference; its unused owned display was released.

# Exact legacy experiment retirement

The installed 022 HCSN package, active runtime configuration, OCR and QNN DSP libraries were retained. 143 previously inventoried regular files (2,360,115 logical bytes) were removed and their absence checked. Three separately installed old probes/runtimes were uninstalled once; Package Manager returned Success and absence was verified for users 0 and 10. No Activity launch, task deletion or phone input was used by the retirement scripts.

The first preflight exposed an Android shell here-document temporary-file permission problem. The final exact-file script passes quoted arguments to a shell function and needs no shell temporary file. All other original checks remain unchanged.

The exact-file execution completed its deletions and absence verification, then exhausted the HOST /tmp user quota before the first probe uninstall. Its final RESULT.json is incomplete and must not be presented as a completed receipt. The saved PROGRESS.json and command records were reconciled, the 143-file absence was checked again, and a new operation retired only the three still-installed, unattempted probes. It wrote evidence under the existing /home/qq release directory. The original deletion operation was not repeated and no outcome was inferred from a missing receipt.

Both scripts require the private immutable inventories and pinned original installer/guard modules. They refuse mismatched APKs, UIDs, process states, active tasks or runtime transitions. The published scripts are exact implementation records, not a generic recursive cleaner. Private inventory paths and raw device dumps are not included in this publication.

The unaligned intermediate APK (58,793,558 bytes) was also removed from the HOST release build after its 45 uncompressed ZIP entries were compared with the retained aligned unsigned APK. The final signed and aligned APKs remain available. Older compiled dependencies needed by the current build remain until full source reconstruction is complete; this result does not claim all historical source paths were removed.
