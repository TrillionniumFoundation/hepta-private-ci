# Postqualification clarification

The frozen `THEORY.md` says "six higher state bytes" in its range paragraph.
That is a wording error: the two 16-bit payloads occupy the first four bytes;
the **four** higher bytes are bits 32 through 63. Only bits 32 and 33 may be
nonzero. The stated inequality `state < 2^34`, generated checks, input contract,
independent byte specification and tested artifact all use the correct limit.
This note corrects the byte count without altering any frozen program or record.
