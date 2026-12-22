# Fixed-snapshot coverage join 3804 → 3833

This package replays eight previously completed whole-source semantic batches. It does not award new source-reading credit, execute Rust/Python/model tests, change a source finding, or modify refs.

The fixed source commit is 22e9f7df460818ba9aaeadd0e08961ca1e81abda, tree 092e11e2f82905aa9703c3b098e97b69be7d5b0f. The exact prior ledger is fcd29735991194a56791746a2d391993b2a47d8b and exact final ledger is 263ae445406f66c8a55bf2b22b9cc4a07a0e2ab7. The denominator remains the original 15,206, with 3,833 reviewed and 11,373 remaining. The 29 appended paths contain 431,792 source bytes and 116 source-declared test methods; zero such methods ran in this join.

## Exact replay

Fetch the following ordinary Git blobs as complete UTF-8 strings from TrillionniumFoundation/hepta-private-ci. No Git tree mutation or native execution is needed.

- Integrity helper: ecfc9c63df9f85c23432d86c4249f37f9a4b88d6.
- Input manifest: 0fdfded2f23e31bc5cadfdb920fd668cb6c91b51.
- Checker: 3ce619bed9430fbd0c438d8f37f642aea55e0277.
- Expected whole result: 8b5fc0ff3688f9caa7c1932d6c33923943e56baa.

```javascript
const integrity = new Function(integrityText)();
const cfg = JSON.parse(manifestText);
// Fetch every cfg.inputs[sha] as a complete string. Preserve raw bytes; do not
// parse and regenerate individual JSON input blobs.
const blobs = Object.fromEntries(await Promise.all(
  Object.keys(cfg.inputs).map(async sha => [sha, await readWholeGitText(sha)])
));
const verify = new Function(checkerText)();
const actual = verify({manifest: manifestText, blobs}, integrity);
const actualText = JSON.stringify(actual, null, 2) + "\n";
if (actualText !== expectedText) throw Error("whole join result mismatch");
```

The exact signature is verifyCoverage3804to3833({manifest, blobs}, integrity). Input object insertion order does not affect the result. The manifest has 91 complete original objects totaling 15,058,474 bytes. Each object is bound by byte length, SHA256 and Git blob identity. Complete shallow and recursive Git API evidence reconstructs 18 distinct real Git tree objects; all 29 new source paths resolve through the fixed root and actual parent trees. Every intermediate ledger retains the complete prior entry prefix and all other historical metadata. Existing source reading reports and saved row files bind each appended path and blob; automated identity checks are not presented as a substitute for semantic reading.

## Preserved scope and one recovered support object

The original first batch records only a scoped ReadDenyMatcher excerpt of protocol/src/permissions.rs. Its exact registered UTF-16 offsets 8587..13123 reconstruct e55ba6ace828cc3e5a6b5445810f6579fbc8f613 from full parent 1537230e0a8f1685530eb03c2c782a587ad6bb6a. That excerpt was previously absent as a standalone normal Git blob; this task saved precisely the already registered content and checked all recorded identities. The parent receives no new whole-file credit. No original ledger or map changed.

The existing HOOK-STDIN-DEADLINE-01 candidate remains source-only and native qualification remains false. Full-repository closure, real model/encoder training and aggregate runtime qualification remain unclaimed. The 15,206 denominator retains its historical fixed-census provenance rather than being newly inferred from this join.
