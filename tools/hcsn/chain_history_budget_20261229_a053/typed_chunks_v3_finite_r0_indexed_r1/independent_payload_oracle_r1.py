"""Independent deterministic payload oracle; no candidate/NumPy/model imports."""
import ast
import hashlib
import io
import json
import struct
import zipfile

COUNTS={"expected_calls":0,"selected_id_calls":0,"bundle_verifications":0}

def need(ok,message):
    if not ok:
        raise AssertionError(message)

def digest(body):
    return hashlib.sha256(body).hexdigest()

def metadata(m):
    return b'{"fixture":"indexed-reader-r1","chunks":'+str(m).encode("ascii")+b"}"

def layout(name,m):
    if name=="metadata":
        return "|u1",len(metadata(m)),1
    if name=="weights64":
        return "<f8",m,8
    if name=="weights32":
        return "<f4",2*m,4
    raise ValueError("unknown independent array")

def payload(name,m,start,count):
    if name=="metadata":
        return metadata(m)[start:start+count]
    if name=="weights64":
        return b"".join((0x3ff0000000000000+i).to_bytes(8,"little") for i in range(start,start+count))
    if name=="weights32":
        return b"".join((0x3f800000+i).to_bytes(4,"little") for i in range(start,start+count))
    raise ValueError("unknown independent array")

def expected(name,m,start,count):
    COUNTS["expected_calls"]+=1
    dtype,n,width=layout(name,m)
    need(type(start) is int and type(count) is int and start>=0 and count>=0 and
         start+count<=n,"independent requested range")
    return payload(name,m,start,count)

def selected_ids(name,m,start,count,cap):
    COUNTS["selected_id_calls"]+=1
    dtype,n,width=layout(name,m)
    if count==0:
        return ()
    capacity=cap//width
    first=(start//capacity)*capacity
    return tuple(digest(payload(name,m,offset,min(capacity,n-offset)))
                 for offset in range(first,start+count,capacity))

def verify_bundle(raw,m,manifest_bytes,blocks):
    COUNTS["bundle_verifications"]+=1
    manifest=json.loads(manifest_bytes)
    need(manifest["schema"]=="hepta.hcsn.typed-chunks.v3" and
         manifest["format"]=="stored-npz-exact-envelope-v1" and manifest["max_chunk_bytes"]==8,
         "independent format/cap")
    need(manifest["source"]=={"bytes":len(raw),"sha256":digest(raw)},"original archive pin")
    names=("metadata","weights64","weights32")
    need([r["name"] for r in manifest["arrays"]]==list(names),"three fixed arrays")
    reconstructed,addresses=[],set()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        need(tuple(i.filename for i in archive.infolist())==tuple(n+".npy" for n in names),
             "independent original member order")
        for record,name in zip(manifest["arrays"],names):
            member=archive.read(name+".npy")
            need(member[:8]==b"\x93NUMPY\x01\x00","independent NPY version")
            end=10+struct.unpack_from("<H",member,8)[0]
            header=ast.literal_eval(member[10:end].decode("ascii").strip())
            dtype,n,width=layout(name,m)
            original=expected(name,m,0,n)
            need(header=={"descr":dtype,"fortran_order":False,"shape":(n,)} and
                 member[end:]==original,"independent header/payload bits")
            need(record["dtype"]==dtype and record["shape"]==[n] and
                 record["payload_bytes"]==len(original) and record["payload_sha256"]==digest(original)
                 and record["npy_sha256"]==digest(member),"independent array identities")
            capacity=8//width
            offsets=list(range(0,n,capacity))
            need(len(record["chunks"])==len(offsets),"independent partition count")
            for item,offset in zip(record["chunks"],offsets):
                amount=min(capacity,n-offset)
                body=original[offset*width:(offset+amount)*width]
                expected_record={"offset":offset,"count":amount,"bytes":len(body),"sha256":digest(body)}
                need(item==expected_record and blocks[item["sha256"]]==body,"independent chunk descriptor/body")
                addresses.add(item["sha256"])
            prefix=bytes.fromhex(record["prefix_hex"])
            need(prefix.endswith(member[:end]),"retained original NPY header")
            reconstructed.extend((prefix,original))
    reconstructed.append(bytes.fromhex(manifest["tail_hex"]))
    need(b"".join(reconstructed)==raw and set(blocks)==addresses,"exact original archive and address closure")
    return {"arrays":3,"m":m,"source_sha256":digest(raw),"unique_addresses":len(addresses)}
