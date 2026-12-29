# Follow a pinned snapshot through rollback with real payloads

Run from receiver_snapshot on Python 3.12. Supply an authorized sports
directory (the matching manifest.json and model.bin), the first frame
independently recovered by the receiver, and a fresh empty private directory.
Keep content local. The last directory will retain model copies, a SQLite
catalog, and four exports.

```sh
python3 -ISBO payload.py "$SPORTS" "$RECEIVED" "$EMPTY" > "$EMPTY/changes.json"
cmp "$RECEIVED" "$EMPTY/4.bin"
```

Use the native comparison in ../signal_baseline/prototypes/NATIVE.md
with the final export to check the receiver predictions.

Frame one from the reference archive begins as the current plan. Frame
zero comes from the reassembled receiver output, compared to the pinned
reference for this test. Insert content before registering its reference.
Never mutate or remove a content row. Only publish after completing the
six inserts. A single SQLite database holds payloads, references and
history. A reader holds its transaction through all three ordered pairs.
Another reader observes the change only after commit. Repeat the initial
request after each transition. The original receipt survives rollback.

The recorded sequence of frame indices was 1, 0, 1, 0. Each file was
926984 bytes. All three pinned readers reconstructed their earlier bytes
while each fresh reader saw the next full frame. Four independent readers
reopened the database for export. After staging the same incoming frame
twice there were 12 distinct rows and 1853968 payload bytes. The final
export reproduced the original C++ decisions on 2280 windows.

The two folds from the same public study are test fixtures. No temporal
training relationship is implied. The three upstream stores do not
participate in this new local transaction. This demonstration retains all
rows. It does not establish reclamation, recovery after power loss,
distributed atomicity, sustained availability, or production permission.
