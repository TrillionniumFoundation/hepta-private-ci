# QRS1 float64 summary transport

Use Python with NumPy. The caller supplies the module that defines Summary.

```python
packet = qwire.encode(summary)
restored = qwire.decode(packet, qr)
short = qwire.encode(summary, centered=True)
approximate = qwire.decode(short, qr)
tail_error = abs(summary.rhs[:, -1] - approximate.rhs[:, -1]).max()
```

Default mode preserves every float64 word of a finite upper-trapezoidal summary including the signs of the structural zeros. Sorted unique nonnegative signed 64-bit row identities and the exact UTF-8 coordinate string are retained. The decoder produces read-only, native float64 arrays. The caller still needs the original coordinate agreement and disjoint row assignments.

**Centered mode is approximate.** Use it only for a response known to sum to zero across output columns in exact arithmetic. Orthogonal compression preserves this relationship mathematically, but finite arithmetic introduces error. The encoder checks the absolute row sum against 1e-10 times the number of columns. It does not establish centering of the original targets. The final column is reconstructed as the negative of math.fsum of the transmitted prefix. The residual scalar is copied and the original last-column error is not carried on the wire. Compare that column, the objective and the fitted readout before adopting the optional mode. Error in a nearly singular problem can be amplified.

## Byte order and fields

All fixed-width fields are little endian, with no alignment padding. The 27-byte header uses struct layout `<4sBHHIIHd`.

|Field|Meaning|
|---|---|
|4s|QRS1|
|B|Bit 0 omits the last response column. Bit 1 uses individual structural-zero sign bits.|
|HH|Feature dimension d and response dimension k|
|II|Number of original rows n and number of identity runs|
|H|UTF-8 coordinate byte count|
|d|Orthogonal residual squared|

After the coordinate come consecutive pairs of unsigned base-128 integers, least significant group first, with the high bit denoting continuation. Each pair gives the gap from the previous exclusive end and a positive length. The initial exclusive end is zero. For m = min(n, d), the lower triangle sign bitmap has m−1 bits, one per row after row zero. If bit 1 is set it has m(m−1)/2 bits in lower-triangle row order. Bits are packed from least to most significant, padding the last byte with zeros. The remaining content comprises the upper trapezoid of R in row order and then the response in row order. Both use binary64.

At m = d = 145 and k = 19, there are 10,585 upper-triangle and 2,755 response values. Omitting the last column saves exactly 1,160 bytes per leaf. Total size also depends on the coordinate, ID ranges and sign representation.

## Functional tests

```sh
python3 -IBO test_qwire.py
OPENBLAS_NUM_THREADS=1 python3 -IBO test_qwire.py --qr /path/to/mergeable_readout.py
```

The optional run uses three synthetic leaves, 19 runs of 60 row IDs each, then merges and recovers through the supplied module. It reports numerical differences for both modes. No dataset or trained model is required.

## Two separately invoked roles

Use the pinned QR source from Hepta commit 4da9b93f48fae5ded3c5ff7b4f44aa4b63fca3a5 and a fresh directory for PACKETS. The transform HEADER is the 144-byte file from the pinned public DSADS exchange. The check script gives the pinned projection identifiers.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -IB transfer.py encode "$QR" qwire.py ../sufficient_statistics/merge306.py ../observable_compatibility/compatibility.py "$WINDOWS" "$HEADER" "$PACKETS"
```

On the receiver, prepare a new directory with the three files named for one selected mode and participants 2 through 4. Compare received bytes and digests with the sender manifest before invoking the reducer. Each mode writes its first fitted packet once. The source weights are unnecessary on the reducer.

```sh
python3 -IB transfer.py reduce "$QR" qwire.py "$HEADER" "$RECEIVED" compact
python3 -IB transfer.py reduce "$QR" qwire.py "$HEADER" "$RECEIVED" full
```

The described transfer is an application test. A separate service handles copying and agreement on the header. Participant identifiers refer to a public dataset. Never assume that the summaries or identifiers protect private examples.
