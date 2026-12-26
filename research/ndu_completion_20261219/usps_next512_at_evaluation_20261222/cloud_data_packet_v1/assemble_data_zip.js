function fixedDataZipTool() {
  "use strict";
  const EXPECTED_NAMES = [
    "COHORT.npz", "COHORT_RECEIPT.json", "INPUT_PLAN.json",
    "PREP_MANIFEST.json", "PREP_RESULT.json", "cohort.npz",
    "full_root600_actor.npz", "full_root600_generator.npz",
    "initial_actor.npz", "initial_generator.npz",
    "mean600_actor.npz", "mean600_generator.npz", "train.npz"
  ];
  const RAW_BYTES = 1879328, ZIP_BYTES = 1880780;
  const EXTERNAL_ATTR = (0o100600 * 65536) >>> 0;
  function need(ok, message) { if (!ok) throw new Error(message); }
  function u16(n) {
    need(Number.isInteger(n) && n >= 0 && n <= 65535, "u16");
    return String.fromCharCode(n & 255, (n >>> 8) & 255);
  }
  function u32(n) {
    need(Number.isInteger(n) && n >= 0 && n <= 4294967295, "u32");
    return String.fromCharCode(n & 255, (n >>> 8) & 255,
      (n >>> 16) & 255, (n >>> 24) & 255);
  }
  function crcTable() {
    const table = new Uint32Array(256);
    for (let i = 0; i < 256; ++i) {
      let c = i;
      for (let b = 0; b < 8; ++b) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : c >>> 1;
      table[i] = c >>> 0;
    }
    return table;
  }
  const TABLE = crcTable();
  function crcFast(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; ++i) {
      const b = bytes.charCodeAt(i);
      need(b <= 255, "non-byte string");
      c = TABLE[(c ^ b) & 255] ^ (c >>> 8);
    }
    return (c ^ 0xffffffff) >>> 0;
  }
  // Independent bit-at-a-time CRC for the verifier; no lookup table is used.
  function crcSlow(bytes) {
    let c = 0xffffffff;
    for (let i = 0; i < bytes.length; ++i) {
      const b = bytes.charCodeAt(i);
      need(b <= 255, "verification non-byte string");
      c ^= b;
      for (let k = 0; k < 8; ++k) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
    }
    return (c ^ 0xffffffff) >>> 0;
  }
  function sameNames(object) {
    need(JSON.stringify(Object.keys(object).sort()) === JSON.stringify(EXPECTED_NAMES),
      "exact thirteen member names");
  }
  function pinMatches(bytes, expected, hashBinary) {
    const actual = hashBinary(bytes);
    need(actual.bytes === expected.bytes && actual.sha256 === expected.sha256, "original member pin");
    return actual;
  }
  function packData(members, expected, hashBinary) {
    sameNames(members); sameNames(expected);
    const local = [], central = [];
    let offset = 0, total = 0;
    for (const name of EXPECTED_NAMES) {
      const data = members[name], pin = pinMatches(data, expected[name], hashBinary);
      const crc = crcFast(data), size = pin.bytes;
      // ZIP_STORED, seekable BytesIO, version 2.0, no descriptors/extras/comments.
      const header = u32(0x04034b50) + u16(20) + u16(0) + u16(0) +
        u16(0) + u16(33) + u32(crc) + u32(size) + u32(size) +
        u16(name.length) + u16(0) + name;
      local.push(header, data);
      central.push(u32(0x02014b50) + u16(3 * 256 + 20) + u16(20) +
        u16(0) + u16(0) + u16(0) + u16(33) + u32(crc) +
        u32(size) + u32(size) + u16(name.length) + u16(0) + u16(0) +
        u16(0) + u16(0) + u32(EXTERNAL_ATTR) + u32(offset) + name);
      offset += header.length + size; total += size;
    }
    need(total === RAW_BYTES, "fixed original raw byte total");
    const directory = central.join("");
    const end = u32(0x06054b50) + u16(0) + u16(0) + u16(13) +
      u16(13) + u32(directory.length) + u32(offset) + u16(0);
    const bytes = local.join("") + directory + end;
    need(bytes.length === ZIP_BYTES, "fixed exact ZIP byte total");
    return bytes;
  }
  function inspectData(bytes, originals, expected, hashBinary) {
    sameNames(originals); sameNames(expected);
    need(bytes.length === ZIP_BYTES, "inspection exact ZIP length");
    function get16(offset) {
      need(offset >= 0 && offset + 2 <= bytes.length, "u16 bounds");
      return bytes.charCodeAt(offset) + 256 * bytes.charCodeAt(offset + 1);
    }
    function get32(offset) {
      need(offset >= 0 && offset + 4 <= bytes.length, "u32 bounds");
      return get16(offset) + 65536 * get16(offset + 2);
    }
    const end = bytes.length - 22;
    need(get32(end) === 0x06054b50 && get16(end + 4) === 0 &&
      get16(end + 6) === 0 && get16(end + 8) === 13 &&
      get16(end + 10) === 13 && get16(end + 20) === 0, "EOCD");
    const cdSize = get32(end + 12), cdStart = get32(end + 16);
    need(cdStart + cdSize === end, "central directory exact end");
    let cursor = cdStart, localEnd = 0, rawTotal = 0;
    const records = [];
    for (const name of EXPECTED_NAMES) {
      const at = cursor;
      need(get32(at) === 0x02014b50, "central signature");
      need(get16(at + 4) === 788 && get16(at + 6) === 20 &&
        get16(at + 8) === 0 && get16(at + 10) === 0 &&
        get16(at + 12) === 0 && get16(at + 14) === 33, "central format");
      const crc = get32(at + 16), size = get32(at + 24), length = get16(at + 28);
      need(get32(at + 20) === size && length === name.length &&
        get16(at + 30) === 0 && get16(at + 32) === 0 &&
        get16(at + 34) === 0 && get16(at + 36) === 0 &&
        get32(at + 38) === EXTERNAL_ATTR, "central lengths/attributes");
      need(bytes.slice(at + 46, at + 46 + length) === name, "central fixed order/name");
      const start = get32(at + 42);
      need(start === localEnd && start < cdStart && get32(start) === 0x04034b50,
        "contiguous unique local entry");
      need(get16(start + 4) === 20 && get16(start + 6) === 0 &&
        get16(start + 8) === 0 && get16(start + 10) === 0 &&
        get16(start + 12) === 33 && get32(start + 14) === crc &&
        get32(start + 18) === size && get32(start + 22) === size &&
        get16(start + 26) === length && get16(start + 28) === 0, "local format matches");
      const dataStart = start + 30 + length, dataEnd = dataStart + size;
      need(bytes.slice(start + 30, dataStart) === name &&
        dataEnd <= cdStart, "local name/data bounds");
      const data = bytes.slice(dataStart, dataEnd);
      need(data === originals[name], "member raw bytes exactly original");
      const pin = pinMatches(data, expected[name], hashBinary);
      need(crcSlow(data) === crc, "independent CRC32");
      records.push({name, local_offset:start, data_offset:dataStart,
        central_offset:at, bytes:pin.bytes, sha256:pin.sha256,
        crc32:crc.toString(16).padStart(8,"0")});
      cursor = at + 46 + length;
      localEnd = dataEnd; rawTotal += size;
    }
    need(cursor === end && localEnd === cdStart && rawTotal === RAW_BYTES,
      "all entries complete, no gaps or trailing bytes");
    return {schema:"fixed-data-zip-inspection.v1", members:records,
      members_count:13, raw_bytes:rawTotal, zip:hashBinary(bytes),
      local_records_bytes:cdStart, central_directory_bytes:cdSize,
      end_record_bytes:22, overhead_bytes:bytes.length-rawTotal,
      independent_bitwise_crc32:true, every_member_byte_equal:true,
      all_header_fields_checked:true, zip64:false, flags:0, method:0,
      dos_time:0, dos_date:33, version_needed:20, made_by:788,
      external_attr:EXTERNAL_ATTR, extra_bytes:0, comment_bytes:0,
      data_descriptors:false};
  }
  function toBase64(bytes) {
    const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    const out = [];
    for (let i = 0; i < bytes.length; i += 3) {
      const a = bytes.charCodeAt(i), hasB = i + 1 < bytes.length, hasC = i + 2 < bytes.length;
      const b = hasB ? bytes.charCodeAt(i + 1) : 0, c = hasC ? bytes.charCodeAt(i + 2) : 0;
      need(a <= 255 && b <= 255 && c <= 255, "base64 bytes");
      const n = (a << 16) | (b << 8) | c;
      out.push(alphabet[(n >>> 18) & 63], alphabet[(n >>> 12) & 63],
        hasB ? alphabet[(n >>> 6) & 63] : "=", hasC ? alphabet[n & 63] : "=");
    }
    return out.join("");
  }
  return {packData, inspectData, toBase64};
}
