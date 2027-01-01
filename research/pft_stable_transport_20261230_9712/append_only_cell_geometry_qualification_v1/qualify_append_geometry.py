"""Source-only preparation: 24 fixed synthetic append-geometry API calls.

TEST_ONLY references never denote a model or stored patch. No qualification
has been executed while preparing this file. Root must separately admit it.
"""
import base64
import hashlib
import json
import math
import sys
import time

CORE_BYTES = 14896
CORE_SHA256 = "72265114a911bccc5b219481747ea9888d2acc27a61bb5476ac76b1cfb19f2ee"
CORE_FILENAME = "<APPEND_GEOMETRY_PINNED_V1>"
API_CALL_CAP = 32
EXPECTED_API_CALLS = 24
PER_CALL_OPERATION_CAP = 2048
TOTAL_OPERATION_CAP = 65536
PER_CALL_BINARY_CAP = 57
OUTPUT_CAP = 131072

CORE_BASE64 = "IiIiQXBwZW5kLW9ubHkgUTE2IGNsb3NlZC1iYWxsIGdlb21ldHJ5LiBQcmVwYXJlZCBvYmplY3RzIGhhdmUgbm8gYXV0aG9yaXR5LgoKTm8gbW9kZWwsIEYzMiBkZWNvZGluZywgZ2F0ZSBxdWVyeSwgc3RvcmFnZSwgbmV0d29yaywgcnVudGltZSBvd25lciwgb3IgZXhlY3V0aW9uCm9jY3VycyBhdCBpbXBvcnQuIFRoaXMgcmVmZXJlbmNlIGRvZXMgbm90IGltcGxlbWVudCBhIGRlcGxveWVkIENlbGwgQUJJLgoiIiIKaW1wb3J0IGhhc2hsaWIKaW1wb3J0IGpzb24KaW1wb3J0IHJlCgpESU0gPSAxMjgKQ09PUkQgPSAxIDw8IDI0Ck1BWF9SQURJVVMgPSAxIDw8IDU3CkhJQV9SQURJVVNfQ0FQID0gMSA8PCA1NQpNQVhfQ0VMTFMgPSA2NApNQVhfQURESVRJT05TID0gMgpNQVhfQllURVMgPSAyNjIxNDQKTUFYX0dFTkVSQVRJT04gPSAoMSA8PCA2NCkgLSAxCk1BWF9PUEVSQVRJT05TID0gMTIwMDAwMApNQVhfSU5URVJNRURJQVRFX0JJVFMgPSAxMjgKU1RBVEVfU0NIRU1BID0gInBmdC5hcHBlbmQtb25seS1xMTYtc3RhdGUudjEiClJFUVVFU1RfU0NIRU1BID0gInBmdC5hcHBlbmQtb25seS1xMTYtcmVxdWVzdC52MSIKUFJPUE9TQUxfU0NIRU1BID0gInBmdC5hcHBlbmQtb25seS1xMTYtcHJvcG9zYWwudjEiCgoKY2xhc3MgR2VvbWV0cnlFcnJvcihWYWx1ZUVycm9yKToKICAgIHBhc3MKCgpkZWYgbmVlZChjb25kaXRpb24sIGNvZGUpOgogICAgaWYgbm90IGNvbmRpdGlvbjoKICAgICAgICByYWlzZSBHZW9tZXRyeUVycm9yKGNvZGUpCgoKZGVmIGZpZWxkcyh2YWx1ZSwgbmFtZXMpOgogICAgbmVlZCh0eXBlKHZhbHVlKSBpcyBkaWN0IGFuZCBzZXQodmFsdWUpID09IHNldChuYW1lcyksICJGSUVMRFMiKQoKCmRlZiBkaWdlc3QodmFsdWUpOgogICAgbmVlZCh0eXBlKHZhbHVlKSBpcyBzdHIgYW5kIHJlLmZ1bGxtYXRjaCgiWzAtOWEtZl17NjR9IiwgdmFsdWUpCiAgICAgICAgIGFuZCB2YWx1ZSAhPSAiMCIgKiA2NCwgIkRJR0VTVCIpCgoKZGVmIGlkZW50aWZpZXIodmFsdWUpOgogICAgbmVlZCh0eXBlKHZhbHVlKSBpcyBzdHIKICAgICAgICAgYW5kIHJlLmZ1bGxtYXRjaCgiW0EtWmEtejAtOV1bQS1aYS16MC05Xy46LV17MCw2M30iLCB2YWx1ZSksICJJRCIpCgoKZGVmIGludGVnZXIodmFsdWUsIGxvdywgaGlnaCk6CiAgICBuZWVkKHR5cGUodmFsdWUpIGlzIGludCBhbmQgbG93IDw9IHZhbHVlIDw9IGhpZ2gsICJJTlRFR0VSX1JBTkdFIikKICAgIHJldHVybiB2YWx1ZQoKCmRlZiBkZWNpbWFsKHZhbHVlLCBoaWdoKToKICAgIG5lZWQodHlwZSh2YWx1ZSkgaXMgc3RyIGFuZCBsZW4odmFsdWUpIDw9IDIwCiAgICAgICAgIGFuZCByZS5mdWxsbWF0Y2goIjB8WzEtOV1bMC05XSoiLCB2YWx1ZSksICJERUNJTUFMIikKICAgIHJldHVybiBpbnRlZ2VyKGludCh2YWx1ZSksIDAsIGhpZ2gpCgoKZGVmIG9iamVjdF9wYWlycyhpdGVtcyk6CiAgICBuZWVkKGxlbihpdGVtcykgPD0gMTYsICJPQkpFQ1RfQ0FQIikKICAgIG91dCA9IHt9CiAgICBmb3Iga2V5LCB2YWx1ZSBpbiBpdGVtczoKICAgICAgICBuZWVkKGtleSBub3QgaW4gb3V0LCAiRFVQTElDQVRFX0tFWSIpCiAgICAgICAgb3V0W2tleV0gPSB2YWx1ZQogICAgcmV0dXJuIG91dAoKCmRlZiBqc29uX2ludGVnZXIodmFsdWUpOgogICAgbmVlZChsZW4odmFsdWUpIDw9IDIxLCAiSlNPTl9JTlRFR0VSX0NBUCIpCiAgICByZXR1cm4gaW50KHZhbHVlKQoKCmRlZiByZWplY3Rfbm9uaW50ZWdlcihfKToKICAgIHJhaXNlIEdlb21ldHJ5RXJyb3IoIkpTT05fTk9OSU5URUdFUiIpCgoKZGVmIGxvYWQocmF3KToKICAgIG5lZWQodHlwZShyYXcpIGlzIGJ5dGVzIGFuZCBsZW4ocmF3KSA8PSBNQVhfQllURVMsICJJTlBVVF9CWVRFUyIpCiAgICB0cnk6CiAgICAgICAgdmFsdWUgPSBqc29uLmxvYWRzKHJhdy5kZWNvZGUoImFzY2lpIiksIG9iamVjdF9wYWlyc19ob29rPW9iamVjdF9wYWlycywKICAgICAgICAgICAgICAgICAgICAgICAgICAgcGFyc2VfaW50PWpzb25faW50ZWdlciwgcGFyc2VfZmxvYXQ9cmVqZWN0X25vbmludGVnZXIsCiAgICAgICAgICAgICAgICAgICAgICAgICAgIHBhcnNlX2NvbnN0YW50PXJlamVjdF9ub25pbnRlZ2VyKQogICAgZXhjZXB0IChVbmljb2RlRXJyb3IsIGpzb24uSlNPTkRlY29kZUVycm9yLCBSZWN1cnNpb25FcnJvcikgYXMgZXJyb3I6CiAgICAgICAgcmFpc2UgR2VvbWV0cnlFcnJvcigiSlNPTl9QQVJTRSIpIGZyb20gZXJyb3IKICAgIHN0YWNrID0gWyh2YWx1ZSwgMCldCiAgICBub2RlcyA9IDAKICAgIHdoaWxlIHN0YWNrOgogICAgICAgIGl0ZW0sIGRlcHRoID0gc3RhY2sucG9wKCkKICAgICAgICBub2RlcyArPSAxCiAgICAgICAgbmVlZChub2RlcyA8PSAxMDAwMCBhbmQgZGVwdGggPD0gOCwgIkpTT05fU1RSVUNUVVJFX0NBUCIpCiAgICAgICAgaWYgdHlwZShpdGVtKSBpcyBkaWN0OgogICAgICAgICAgICBmb3Iga2V5LCBlbnRyeSBpbiBpdGVtLml0ZW1zKCk6CiAgICAgICAgICAgICAgICBuZWVkKHR5cGUoa2V5KSBpcyBzdHIgYW5kIGxlbihrZXkpIDw9IDY0IGFuZCBrZXkuaXNhc2NpaSgpLCAiS0VZIikKICAgICAgICAgICAgICAgIHN0YWNrLmFwcGVuZCgoZW50cnksIGRlcHRoICsgMSkpCiAgICAgICAgZWxpZiB0eXBlKGl0ZW0pIGlzIGxpc3Q6CiAgICAgICAgICAgIG5lZWQobGVuKGl0ZW0pIDw9IDEyOCwgIkFSUkFZX0NBUCIpCiAgICAgICAgICAgIHN0YWNrLmV4dGVuZCgoZW50cnksIGRlcHRoICsgMSkgZm9yIGVudHJ5IGluIGl0ZW0pCiAgICAgICAgZWxpZiB0eXBlKGl0ZW0pIGlzIHN0cjoKICAgICAgICAgICAgbmVlZChsZW4oaXRlbSkgPD0gMjU2IGFuZCBpdGVtLmlzYXNjaWkoKSwgIlNUUklOR19DQVAiKQogICAgICAgIGVsc2U6CiAgICAgICAgICAgIG5lZWQoaXRlbSBpcyBOb25lIG9yIHR5cGUoaXRlbSkgaW4gKGludCwgYm9vbCksICJKU09OX1RZUEUiKQogICAgcmV0dXJuIHZhbHVlCgoKZGVmIGVuY29kZWQodmFsdWUpOgogICAgcmF3ID0gKGpzb24uZHVtcHModmFsdWUsIHNvcnRfa2V5cz1UcnVlLCBzZXBhcmF0b3JzPSgiLCIsICI6IiksCiAgICAgICAgICAgICAgICAgICAgICBlbnN1cmVfYXNjaWk9VHJ1ZSwgYWxsb3dfbmFuPUZhbHNlKSArICJcbiIpLmVuY29kZSgiYXNjaWkiKQogICAgbmVlZChsZW4ocmF3KSA8PSBNQVhfQllURVMsICJPVVRQVVRfQllURVMiKQogICAgcmV0dXJuIHJhdwoKCmRlZiBzdGF0ZV9pZCh2YWx1ZSk6CiAgICByZXR1cm4gaGFzaGxpYi5zaGEyNTYoYiJwZnQuYXBwZW5kLW9ubHktcTE2LXN0YXRlLnYxXDAiICsgZW5jb2RlZCh2YWx1ZSkpLmhleGRpZ2VzdCgpCgoKZGVmIGJlZ2luKHRyYWNlKToKICAgIG5lZWQodHlwZSh0cmFjZSkgaXMgZGljdCBhbmQgbm90IHRyYWNlLCAiRU1QVFlfVFJBQ0VfUkVRVUlSRUQiKQogICAgdHJhY2UudXBkYXRlKHN0YXR1cz0iZW50ZXJlZCIsIG9wZXJhdGlvbnNfYXR0ZW1wdGVkPTAsIG9wZXJhdGlvbnNfYWRtaXR0ZWQ9MCwKICAgICAgICAgICAgICAgICBvcGVyYXRpb25zX3JldHVybmVkPTAsIG9wZXJhdGlvbnNfdmFsaWRhdGVkPTAsIGJ5X29wZXJhdGlvbj17fSwKICAgICAgICAgICAgICAgICBtYXhpbXVtX3Jlc3VsdF9iaXRzPTAsIGRpc3RhbmNlX2NhbGxzPTAsIHNlcGFyYXRpb25fY2FsbHM9MCwKICAgICAgICAgICAgICAgICBiaW5hcnlfaXRlcmF0aW9ucz0wLCBwdWJsaWNfcmV0dXJuZWQ9MCwgbW9kZWxfY2FsbHM9MCwKICAgICAgICAgICAgICAgICBnYXRlX3F1ZXJpZXM9MCwgb3duZXJfQ0FTX2NhbGxzPTApCgoKZGVmIG9wKHRyYWNlLCBuYW1lLCBhLCBiKToKICAgIHRyYWNlWyJvcGVyYXRpb25zX2F0dGVtcHRlZCJdICs9IDEKICAgIG5lZWQodHJhY2VbIm9wZXJhdGlvbnNfYWRtaXR0ZWQiXSA8IE1BWF9PUEVSQVRJT05TLCAiT1BFUkFUSU9OX0NBUCIpCiAgICB0cmFjZVsib3BlcmF0aW9uc19hZG1pdHRlZCJdICs9IDEKICAgIGlmIG5hbWUgPT0gImFkZCI6CiAgICAgICAgdmFsdWUgPSBhICsgYgogICAgZWxpZiBuYW1lID09ICJzdWIiOgogICAgICAgIHZhbHVlID0gYSAtIGIKICAgIGVsaWYgbmFtZSA9PSAibXVsIjoKICAgICAgICB2YWx1ZSA9IGEgKiBiCiAgICBlbGlmIG5hbWUgPT0gImRpdiI6CiAgICAgICAgbmVlZChiID4gMCwgIlBPU0lUSVZFX0RJVklTT1IiKQogICAgICAgIHZhbHVlID0gYSAvLyBiCiAgICBlbGlmIG5hbWUgPT0gImd0IjoKICAgICAgICB2YWx1ZSA9IGEgPiBiCiAgICBlbGlmIG5hbWUgPT0gImx0IjoKICAgICAgICB2YWx1ZSA9IGEgPCBiCiAgICBlbHNlOgogICAgICAgIHJhaXNlIEdlb21ldHJ5RXJyb3IoIk9QRVJBVElPTl9OQU1FIikKICAgIHRyYWNlWyJvcGVyYXRpb25zX3JldHVybmVkIl0gKz0gMQogICAgYml0cyA9IGFicyh2YWx1ZSkuYml0X2xlbmd0aCgpCiAgICB0cmFjZVsibWF4aW11bV9yZXN1bHRfYml0cyJdID0gbWF4KHRyYWNlWyJtYXhpbXVtX3Jlc3VsdF9iaXRzIl0sIGJpdHMpCiAgICBuZWVkKGJpdHMgPD0gTUFYX0lOVEVSTUVESUFURV9CSVRTLCAiSU5URUdFUl9CSVRfQ0FQIikKICAgIHRyYWNlWyJvcGVyYXRpb25zX3ZhbGlkYXRlZCJdICs9IDEKICAgIHRyYWNlWyJieV9vcGVyYXRpb24iXVtuYW1lXSA9IHRyYWNlWyJieV9vcGVyYXRpb24iXS5nZXQobmFtZSwgMCkgKyAxCiAgICByZXR1cm4gdmFsdWUKCgpkZWYgZGlzdGFuY2UobGVmdCwgcmlnaHQsIHRyYWNlKToKICAgIHRyYWNlWyJkaXN0YW5jZV9jYWxscyJdICs9IDEKICAgIHRvdGFsID0gMAogICAgZm9yIGEsIGIgaW4gemlwKGxlZnQsIHJpZ2h0KToKICAgICAgICBkZWx0YSA9IG9wKHRyYWNlLCAic3ViIiwgYSwgYikKICAgICAgICB0b3RhbCA9IG9wKHRyYWNlLCAiYWRkIiwgdG90YWwsIG9wKHRyYWNlLCAibXVsIiwgZGVsdGEsIGRlbHRhKSkKICAgIHJldHVybiB0b3RhbAoKCmRlZiBzZXBhcmF0ZWQoZCwgciwgcywgdHJhY2UpOgogICAgdHJhY2VbInNlcGFyYXRpb25fY2FsbHMiXSArPSAxCiAgICB0b3RhbCA9IG9wKHRyYWNlLCAiYWRkIiwgciwgcykKICAgIGlmIG5vdCBvcCh0cmFjZSwgImd0IiwgZCwgdG90YWwpOgogICAgICAgIHJldHVybiBGYWxzZQogICAgZ2FwID0gb3AodHJhY2UsICJzdWIiLCBkLCB0b3RhbCkKICAgIGxlZnQgPSBvcCh0cmFjZSwgIm11bCIsIGdhcCwgZ2FwKQogICAgcmlnaHQgPSBvcCh0cmFjZSwgIm11bCIsIDQsIG9wKHRyYWNlLCAibXVsIiwgciwgcykpCiAgICByZXR1cm4gb3AodHJhY2UsICJndCIsIGxlZnQsIHJpZ2h0KQoKCmRlZiB2YWxpZGF0ZV9jZWxsKHZhbHVlKToKICAgIGZpZWxkcyh2YWx1ZSwgKCJpZCIsICJjZW50ZXIiLCAicmFkaXVzX3NxIiwgInBhdGNoIikpCiAgICBpZGVudGlmaWVyKHZhbHVlWyJpZCJdKQogICAgbmVlZCh0eXBlKHZhbHVlWyJjZW50ZXIiXSkgaXMgbGlzdCBhbmQgbGVuKHZhbHVlWyJjZW50ZXIiXSkgPT0gRElNLCAiQ0VOVEVSX0RJTSIpCiAgICBmb3IgY29vcmRpbmF0ZSBpbiB2YWx1ZVsiY2VudGVyIl06CiAgICAgICAgaW50ZWdlcihjb29yZGluYXRlLCAtQ09PUkQsIENPT1JEKQogICAgcmFkaXVzID0gZGVjaW1hbCh2YWx1ZVsicmFkaXVzX3NxIl0sIE1BWF9SQURJVVMpCiAgICBmaWVsZHModmFsdWVbInBhdGNoIl0sICgiYnl0ZXMiLCAic2hhMjU2IikpCiAgICBuZWVkKHR5cGUodmFsdWVbInBhdGNoIl1bImJ5dGVzIl0pIGlzIGludCBhbmQgdmFsdWVbInBhdGNoIl1bImJ5dGVzIl0gPT0gMTUzNiwKICAgICAgICAgIlBBVENIX1NJWkUiKQogICAgZGlnZXN0KHZhbHVlWyJwYXRjaCJdWyJzaGEyNTYiXSkKICAgIHJldHVybiByYWRpdXMKCgpkZWYgcmVhZF9zdGF0ZShyYXcsIHRyYWNlKToKICAgIHZhbHVlID0gbG9hZChyYXcpCiAgICBmaWVsZHModmFsdWUsICgic2NoZW1hIiwgImNvbnRleHRfaWQiLCAiZ2VuZXJhdGlvbiIsICJjZWxscyIpKQogICAgbmVlZCh2YWx1ZVsic2NoZW1hIl0gPT0gU1RBVEVfU0NIRU1BLCAiU1RBVEVfU0NIRU1BIikKICAgIGRpZ2VzdCh2YWx1ZVsiY29udGV4dF9pZCJdKQogICAgZ2VuZXJhdGlvbiA9IGRlY2ltYWwodmFsdWVbImdlbmVyYXRpb24iXSwgTUFYX0dFTkVSQVRJT04pCiAgICBuZWVkKHR5cGUodmFsdWVbImNlbGxzIl0pIGlzIGxpc3QgYW5kIDEgPD0gbGVuKHZhbHVlWyJjZWxscyJdKSA8PSBNQVhfQ0VMTFMsCiAgICAgICAgICJOT05FTVBUWV9TVEFURV9DQVAiKQogICAgcmFkaWksIGlkcyA9IFtdLCBzZXQoKQogICAgZm9yIGVudHJ5IGluIHZhbHVlWyJjZWxscyJdOgogICAgICAgIHJhZGlpLmFwcGVuZCh2YWxpZGF0ZV9jZWxsKGVudHJ5KSkKICAgICAgICBuZWVkKGVudHJ5WyJpZCJdIG5vdCBpbiBpZHMsICJEVVBMSUNBVEVfQ0VMTF9JRCIpCiAgICAgICAgaWRzLmFkZChlbnRyeVsiaWQiXSkKICAgIGZvciBpIGluIHJhbmdlKGxlbihyYWRpaSkpOgogICAgICAgIGZvciBqIGluIHJhbmdlKGkgKyAxLCBsZW4ocmFkaWkpKToKICAgICAgICAgICAgZCA9IGRpc3RhbmNlKHZhbHVlWyJjZWxscyJdW2ldWyJjZW50ZXIiXSwgdmFsdWVbImNlbGxzIl1bal1bImNlbnRlciJdLCB0cmFjZSkKICAgICAgICAgICAgbmVlZChzZXBhcmF0ZWQoZCwgcmFkaWlbaV0sIHJhZGlpW2pdLCB0cmFjZSksICJPTERfUkVBTF9TVVBQT1JUU19PVkVSTEFQIikKICAgIHJldHVybiB2YWx1ZSwgcmFkaWksIGdlbmVyYXRpb24sIHN0YXRlX2lkKHZhbHVlKQoKCmRlZiBhbGxfc2VwYXJhdGVkKGRpc3RhbmNlcywgcmFkaWksIHJhZGl1cywgdHJhY2UpOgogICAgZm9yIGQsIG9sZF9yYWRpdXMgaW4gemlwKGRpc3RhbmNlcywgcmFkaWkpOgogICAgICAgIGlmIG5vdCBzZXBhcmF0ZWQoZCwgb2xkX3JhZGl1cywgcmFkaXVzLCB0cmFjZSk6CiAgICAgICAgICAgIHJldHVybiBGYWxzZQogICAgcmV0dXJuIFRydWUKCgpkZWYgZmluaXNoKHBheWxvYWQsIHRyYWNlKToKICAgIHBheWxvYWRbInRyYWNlIl0gPSB0cmFjZQogICAgdHJhY2VbInN0YXR1cyJdID0gInByZXBhcmVkIgogICAgZW5jb2RlZChwYXlsb2FkKQogICAgdHJhY2VbInB1YmxpY19yZXR1cm5lZCJdID0gMQogICAgcmV0dXJuIHBheWxvYWQKCgpkZWYgcHVibGljX2ZhaWx1cmUodHJhY2UsIGVycm9yKToKICAgIHRyYWNlWyJzdGF0dXMiXSA9ICJmYWlsZWQiCiAgICB0cmFjZVsicHVibGljX3JldHVybmVkIl0gPSAwCiAgICB0cmFjZVsiZXJyb3JfdHlwZSJdID0gdHlwZShlcnJvcikuX19uYW1lX18KICAgIHRyYWNlWyJlcnJvciJdID0gc3RyKGVycm9yKVs6MTI4XQoKCmRlZiBwcm9wb3NlKHN0YXRlX3JhdywgcmVxdWVzdF9yYXcsIHRyYWNlKToKICAgICIiIlByZXBhcmUgb25lIHJhZGl1cy4gRG9lcyBub3QgbXV0YXRlIGEgcnVudGltZSBvciBjb21taXQgYSBzdWNjZXNzb3IuIiIiCiAgICBiZWdpbih0cmFjZSkKICAgIHRyeToKICAgICAgICBzdGF0ZSwgcmFkaWksIGdlbmVyYXRpb24sIHByZWRlY2Vzc29yID0gcmVhZF9zdGF0ZShzdGF0ZV9yYXcsIHRyYWNlKQogICAgICAgIG5lZWQobGVuKHJhZGlpKSA8IE1BWF9DRUxMUywgIlNUQVRFX0ZVTEwiKQogICAgICAgIHJlcXVlc3QgPSBsb2FkKHJlcXVlc3RfcmF3KQogICAgICAgIGZpZWxkcyhyZXF1ZXN0LCAoInNjaGVtYSIsICJjb250ZXh0X2lkIiwgImlkIiwgImNlbnRlciIsICJwYXRjaCIsICJtb2RlIikpCiAgICAgICAgbmVlZChyZXF1ZXN0WyJzY2hlbWEiXSA9PSBSRVFVRVNUX1NDSEVNQSwgIlJFUVVFU1RfU0NIRU1BIikKICAgICAgICBuZWVkKHJlcXVlc3RbImNvbnRleHRfaWQiXSA9PSBzdGF0ZVsiY29udGV4dF9pZCJdLCAiQ09OVEVYVF9NSVNNQVRDSCIpCiAgICAgICAgbmVlZChyZXF1ZXN0WyJtb2RlIl0gaW4gKCJ6ZXJvIiwgIm1heF9yZWFsIiksICJSQURJVVNfTU9ERSIpCiAgICAgICAgY2FuZGlkYXRlID0gZGljdChpZD1yZXF1ZXN0WyJpZCJdLCBjZW50ZXI9cmVxdWVzdFsiY2VudGVyIl0sIHJhZGl1c19zcT0iMCIsCiAgICAgICAgICAgICAgICAgICAgICAgICBwYXRjaD1yZXF1ZXN0WyJwYXRjaCJdKQogICAgICAgIHZhbGlkYXRlX2NlbGwoY2FuZGlkYXRlKQogICAgICAgIG5lZWQoY2FuZGlkYXRlWyJpZCJdIG5vdCBpbiB7ZW50cnlbImlkIl0gZm9yIGVudHJ5IGluIHN0YXRlWyJjZWxscyJdfSwKICAgICAgICAgICAgICJFWElTVElOR19DRUxMX0lEIikKICAgICAgICBkaXN0YW5jZXMsIHVwcGVyID0gW10sIE5vbmUKICAgICAgICBmb3IgZW50cnksIHJhZGl1cyBpbiB6aXAoc3RhdGVbImNlbGxzIl0sIHJhZGlpKToKICAgICAgICAgICAgZCA9IGRpc3RhbmNlKGNhbmRpZGF0ZVsiY2VudGVyIl0sIGVudHJ5WyJjZW50ZXIiXSwgdHJhY2UpCiAgICAgICAgICAgIGRpc3RhbmNlcy5hcHBlbmQoZCkKICAgICAgICAgICAgbmVlZChvcCh0cmFjZSwgImd0IiwgZCwgcmFkaXVzKSwgIkNFTlRFUl9JTl9PTERfQ0xPU0VEX1NVUFBPUlQiKQogICAgICAgICAgICBnYXAgPSBvcCh0cmFjZSwgInN1YiIsIGQsIHJhZGl1cykKICAgICAgICAgICAgaWYgdXBwZXIgaXMgTm9uZSBvciBvcCh0cmFjZSwgImx0IiwgZ2FwLCB1cHBlcik6CiAgICAgICAgICAgICAgICB1cHBlciA9IGdhcAogICAgICAgIHJhZGl1cywgYmxvY2tlciA9IDAsIE5vbmUKICAgICAgICBpZiByZXF1ZXN0WyJtb2RlIl0gPT0gIm1heF9yZWFsIjoKICAgICAgICAgICAgbG93LCBoaWdoID0gMCwgdXBwZXIKICAgICAgICAgICAgZm9yIF8gaW4gcmFuZ2UoNTcpOgogICAgICAgICAgICAgICAgaWYgbm90IG9wKHRyYWNlLCAiZ3QiLCBvcCh0cmFjZSwgInN1YiIsIGhpZ2gsIGxvdyksIDEpOgogICAgICAgICAgICAgICAgICAgIGJyZWFrCiAgICAgICAgICAgICAgICB0cmFjZVsiYmluYXJ5X2l0ZXJhdGlvbnMiXSArPSAxCiAgICAgICAgICAgICAgICBtaWRkbGUgPSBvcCh0cmFjZSwgImRpdiIsIG9wKHRyYWNlLCAiYWRkIiwgbG93LCBoaWdoKSwgMikKICAgICAgICAgICAgICAgIGlmIGFsbF9zZXBhcmF0ZWQoZGlzdGFuY2VzLCByYWRpaSwgbWlkZGxlLCB0cmFjZSk6CiAgICAgICAgICAgICAgICAgICAgbG93ID0gbWlkZGxlCiAgICAgICAgICAgICAgICBlbHNlOgogICAgICAgICAgICAgICAgICAgIGhpZ2ggPSBtaWRkbGUKICAgICAgICAgICAgbmVlZChvcCh0cmFjZSwgInN1YiIsIGhpZ2gsIGxvdykgPT0gMSwgIlNFQVJDSF9CT1VORCIpCiAgICAgICAgICAgIHJhZGl1cyA9IGxvdwogICAgICAgICAgICBzdWNjZXNzb3IgPSBvcCh0cmFjZSwgImFkZCIsIHJhZGl1cywgMSkKICAgICAgICAgICAgZm9yIGVudHJ5LCBkLCBvbGRfcmFkaXVzIGluIHppcChzdGF0ZVsiY2VsbHMiXSwgZGlzdGFuY2VzLCByYWRpaSk6CiAgICAgICAgICAgICAgICBpZiBub3Qgc2VwYXJhdGVkKGQsIG9sZF9yYWRpdXMsIHN1Y2Nlc3NvciwgdHJhY2UpOgogICAgICAgICAgICAgICAgICAgIGJsb2NrZXIgPSBlbnRyeVsiaWQiXQogICAgICAgICAgICAgICAgICAgIGJyZWFrCiAgICAgICAgICAgIG5lZWQoYmxvY2tlciBpcyBub3QgTm9uZSwgIk1BWElNQUxJVFlfV0lUTkVTUyIpCiAgICAgICAgbmVlZChhbGxfc2VwYXJhdGVkKGRpc3RhbmNlcywgcmFkaWksIHJhZGl1cywgdHJhY2UpLCAiUkFESVVTX1BPU1RDSEVDSyIpCiAgICAgICAgY2FuZGlkYXRlWyJyYWRpdXNfc3EiXSA9IHN0cihyYWRpdXMpCiAgICAgICAgcHJvcG9zYWwgPSBkaWN0KHNjaGVtYT1QUk9QT1NBTF9TQ0hFTUEsIGJhc2Vfc3RhdGVfaWQ9cHJlZGVjZXNzb3IsCiAgICAgICAgICAgICAgICAgICAgICAgIGJhc2VfZ2VuZXJhdGlvbj1zdHIoZ2VuZXJhdGlvbiksIGNvbnRleHRfaWQ9c3RhdGVbImNvbnRleHRfaWQiXSwKICAgICAgICAgICAgICAgICAgICAgICAgbW9kZT1yZXF1ZXN0WyJtb2RlIl0sIGNlbGw9Y2FuZGlkYXRlLCBtYXhpbWFsaXR5X2Jsb2NrZXI9YmxvY2tlcikKICAgICAgICByZXR1cm4gZmluaXNoKGRpY3Qoc2NoZW1hPSJwZnQuYXBwZW5kLW9ubHktcTE2LXByZXBhcmF0aW9uLnYxIiwKICAgICAgICAgICAgICAgICAgICAgICAgICAgcHJvcG9zYWw9cHJvcG9zYWwsIG9sZF9jZWxsc191bmNoYW5nZWQ9VHJ1ZSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgbWF4aW11bV9zY29wZT0oImludGVnZXJfcmFkaXVzX3JlYWxfdW5jbGlwcGVkX2JhbGxzIgogICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICBpZiByZXF1ZXN0WyJtb2RlIl0gPT0gIm1heF9yZWFsIiBlbHNlICJ6ZXJvIiksCiAgICAgICAgICAgICAgICAgICAgICAgICAgIG5ld19yYWRpdXNfZml0c19jdXJyZW50X2hpYV9jYXA9cmFkaXVzIDw9IEhJQV9SQURJVVNfQ0FQLAogICAgICAgICAgICAgICAgICAgICAgICAgICB6ZXJvX3JhZGl1c19yZXF1aXJlc19uZXdfY29kZWM9cmFkaXVzID09IDAsCiAgICAgICAgICAgICAgICAgICAgICAgICAgIG93bmVyX0NBU19wZXJmb3JtZWQ9RmFsc2UsIG5hdGl2ZV92ZXJpZmllZD1GYWxzZSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgcmVxdWlyZXNfbmV3X2NvZGVjX3ZlcnNpb249VHJ1ZSksIHRyYWNlKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlcnJvcjoKICAgICAgICBwdWJsaWNfZmFpbHVyZSh0cmFjZSwgZXJyb3IpCiAgICAgICAgcmFpc2UKCgpkZWYgcHJlcGFyZV9hcHBlbmQoc3RhdGVfcmF3LCBwcm9wb3NhbF9yYXdzLCB0cmFjZSk6CiAgICAiIiJDaGVjayBvbmUgYmF0Y2ggYWdhaW5zdCBvbmUgcHJlZGVjZXNzb3I7IHJldHVybiBhIENBUyBjYW5kaWRhdGUgb25seS4KCiAgICBQcm9wb3NhbHMgYXJlIGNvbXBsZXRlIEpTT04gYnl0ZXMuIFRoZXkgY29udGFpbiBubyBmb3JnZWQgbGVhc2UsIE91dGNvbWUsCiAgICBuYXRpdmUgcmVjZWlwdCwgb3IgcHVibGljYXRpb24gYXV0aG9yaXR5LiBUaGUgY2FsbGVyIHN1cHBsaWVzIHRoZSBsaXN0IG9yZGVyLgogICAgIiIiCiAgICBiZWdpbih0cmFjZSkKICAgIHRyeToKICAgICAgICBuZWVkKHR5cGUocHJvcG9zYWxfcmF3cykgaXMgbGlzdCBhbmQgMSA8PSBsZW4ocHJvcG9zYWxfcmF3cykgPD0gTUFYX0FERElUSU9OUywKICAgICAgICAgICAgICJCQVRDSF9TSVpFIikKICAgICAgICBzdGF0ZSwgcmFkaWksIGdlbmVyYXRpb24sIHByZWRlY2Vzc29yID0gcmVhZF9zdGF0ZShzdGF0ZV9yYXcsIHRyYWNlKQogICAgICAgIG5lZWQobGVuKHJhZGlpKSArIGxlbihwcm9wb3NhbF9yYXdzKSA8PSBNQVhfQ0VMTFMsICJTVEFURV9GVUxMIikKICAgICAgICBuZWVkKGdlbmVyYXRpb24gPCBNQVhfR0VORVJBVElPTiwgIkdFTkVSQVRJT05fRVhIQVVTVEVEIikKICAgICAgICBvbGRfaWRzID0ge2VudHJ5WyJpZCJdIGZvciBlbnRyeSBpbiBzdGF0ZVsiY2VsbHMiXX0KICAgICAgICBhZGRpdGlvbnMsIG5ld19yYWRpaSwgbmV3X2lkcyA9IFtdLCBbXSwgc2V0KCkKICAgICAgICBmb3IgcmF3IGluIHByb3Bvc2FsX3Jhd3M6CiAgICAgICAgICAgIHByb3Bvc2FsID0gbG9hZChyYXcpCiAgICAgICAgICAgIGZpZWxkcyhwcm9wb3NhbCwgKCJzY2hlbWEiLCAiYmFzZV9zdGF0ZV9pZCIsICJiYXNlX2dlbmVyYXRpb24iLCAiY29udGV4dF9pZCIsCiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICJtb2RlIiwgImNlbGwiLCAibWF4aW1hbGl0eV9ibG9ja2VyIikpCiAgICAgICAgICAgIG5lZWQocHJvcG9zYWxbInNjaGVtYSJdID09IFBST1BPU0FMX1NDSEVNQSwgIlBST1BPU0FMX1NDSEVNQSIpCiAgICAgICAgICAgIGRpZ2VzdChwcm9wb3NhbFsiYmFzZV9zdGF0ZV9pZCJdKQogICAgICAgICAgICBuZWVkKHByb3Bvc2FsWyJiYXNlX3N0YXRlX2lkIl0gPT0gcHJlZGVjZXNzb3IsICJTVEFMRV9CQVNFX1NUQVRFIikKICAgICAgICAgICAgbmVlZChkZWNpbWFsKHByb3Bvc2FsWyJiYXNlX2dlbmVyYXRpb24iXSwgTUFYX0dFTkVSQVRJT04pID09IGdlbmVyYXRpb24sCiAgICAgICAgICAgICAgICAgIlNUQUxFX0JBU0VfR0VORVJBVElPTiIpCiAgICAgICAgICAgIG5lZWQocHJvcG9zYWxbImNvbnRleHRfaWQiXSA9PSBzdGF0ZVsiY29udGV4dF9pZCJdLCAiQ09OVEVYVF9NSVNNQVRDSCIpCiAgICAgICAgICAgIG5lZWQocHJvcG9zYWxbIm1vZGUiXSBpbiAoInplcm8iLCAibWF4X3JlYWwiKSwgIlJBRElVU19NT0RFIikKICAgICAgICAgICAgY2FuZGlkYXRlID0gcHJvcG9zYWxbImNlbGwiXQogICAgICAgICAgICByYWRpdXMgPSB2YWxpZGF0ZV9jZWxsKGNhbmRpZGF0ZSkKICAgICAgICAgICAgbmVlZChjYW5kaWRhdGVbImlkIl0gbm90IGluIG9sZF9pZHMgYW5kIGNhbmRpZGF0ZVsiaWQiXSBub3QgaW4gbmV3X2lkcywKICAgICAgICAgICAgICAgICAiRFVQTElDQVRFX0NFTExfSUQiKQogICAgICAgICAgICBkaXN0YW5jZXMgPSBbXQogICAgICAgICAgICBmb3IgZW50cnksIG9sZF9yYWRpdXMgaW4gemlwKHN0YXRlWyJjZWxscyJdLCByYWRpaSk6CiAgICAgICAgICAgICAgICBkID0gZGlzdGFuY2UoY2FuZGlkYXRlWyJjZW50ZXIiXSwgZW50cnlbImNlbnRlciJdLCB0cmFjZSkKICAgICAgICAgICAgICAgIGRpc3RhbmNlcy5hcHBlbmQoZCkKICAgICAgICAgICAgICAgIG5lZWQoc2VwYXJhdGVkKGQsIG9sZF9yYWRpdXMsIHJhZGl1cywgdHJhY2UpLCAiTkVXX09MRF9TVVBQT1JUX0NPTkZMSUNUIikKICAgICAgICAgICAgaWYgcHJvcG9zYWxbIm1vZGUiXSA9PSAiemVybyI6CiAgICAgICAgICAgICAgICBuZWVkKHJhZGl1cyA9PSAwIGFuZCBwcm9wb3NhbFsibWF4aW1hbGl0eV9ibG9ja2VyIl0gaXMgTm9uZSwKICAgICAgICAgICAgICAgICAgICAgIlpFUk9fTU9ERSIpCiAgICAgICAgICAgIGVsc2U6CiAgICAgICAgICAgICAgICBpZGVudGlmaWVyKHByb3Bvc2FsWyJtYXhpbWFsaXR5X2Jsb2NrZXIiXSkKICAgICAgICAgICAgICAgIG5lZWQocHJvcG9zYWxbIm1heGltYWxpdHlfYmxvY2tlciJdIGluIG9sZF9pZHMsICJNQVhJTUFMSVRZX0JMT0NLRVJfSUQiKQogICAgICAgICAgICAgICAgaW5kZXggPSBuZXh0KGkgZm9yIGksIGVudHJ5IGluIGVudW1lcmF0ZShzdGF0ZVsiY2VsbHMiXSkKICAgICAgICAgICAgICAgICAgICAgICAgICAgICBpZiBlbnRyeVsiaWQiXSA9PSBwcm9wb3NhbFsibWF4aW1hbGl0eV9ibG9ja2VyIl0pCiAgICAgICAgICAgICAgICBzdWNjZXNzb3IgPSBvcCh0cmFjZSwgImFkZCIsIHJhZGl1cywgMSkKICAgICAgICAgICAgICAgIG5lZWQobm90IHNlcGFyYXRlZChkaXN0YW5jZXNbaW5kZXhdLCByYWRpaVtpbmRleF0sIHN1Y2Nlc3NvciwgdHJhY2UpLAogICAgICAgICAgICAgICAgICAgICAiTUFYSU1BTElUWV9QT1NUQ0hFQ0siKQogICAgICAgICAgICBhZGRpdGlvbnMuYXBwZW5kKGNhbmRpZGF0ZSkKICAgICAgICAgICAgbmV3X3JhZGlpLmFwcGVuZChyYWRpdXMpCiAgICAgICAgICAgIG5ld19pZHMuYWRkKGNhbmRpZGF0ZVsiaWQiXSkKICAgICAgICBmb3IgaSBpbiByYW5nZShsZW4oYWRkaXRpb25zKSk6CiAgICAgICAgICAgIGZvciBqIGluIHJhbmdlKGkgKyAxLCBsZW4oYWRkaXRpb25zKSk6CiAgICAgICAgICAgICAgICBkID0gZGlzdGFuY2UoYWRkaXRpb25zW2ldWyJjZW50ZXIiXSwgYWRkaXRpb25zW2pdWyJjZW50ZXIiXSwgdHJhY2UpCiAgICAgICAgICAgICAgICBuZWVkKHNlcGFyYXRlZChkLCBuZXdfcmFkaWlbaV0sIG5ld19yYWRpaVtqXSwgdHJhY2UpLAogICAgICAgICAgICAgICAgICAgICAiTkVXX05FV19TVVBQT1JUX0NPTkZMSUNUIikKICAgICAgICBzdWNjZXNzb3IgPSBkaWN0KHNjaGVtYT1TVEFURV9TQ0hFTUEsIGNvbnRleHRfaWQ9c3RhdGVbImNvbnRleHRfaWQiXSwKICAgICAgICAgICAgICAgICAgICAgICAgIGdlbmVyYXRpb249c3RyKGdlbmVyYXRpb24gKyAxKSwKICAgICAgICAgICAgICAgICAgICAgICAgIGNlbGxzPXN0YXRlWyJjZWxscyJdICsgYWRkaXRpb25zKQogICAgICAgIHN1Y2Nlc3Nvcl9pZCA9IHN0YXRlX2lkKHN1Y2Nlc3NvcikKICAgICAgICBuZWVkKHN1Y2Nlc3NvclsiY2VsbHMiXVs6bGVuKHN0YXRlWyJjZWxscyJdKV0gPT0gc3RhdGVbImNlbGxzIl0sCiAgICAgICAgICAgICAiT0xEX1NUQVRFX1BPU1RDSEVDSyIpCiAgICAgICAgcmV0dXJuIGZpbmlzaChkaWN0KHNjaGVtYT0icGZ0LmFwcGVuZC1vbmx5LXExNi1wcmVwYXJlZC1zdWNjZXNzb3IudjEiLAogICAgICAgICAgICAgICAgICAgICAgICAgICBleHBlY3RlZF9wcmVkZWNlc3Nvcj1wcmVkZWNlc3NvciwKICAgICAgICAgICAgICAgICAgICAgICAgICAgZXhwZWN0ZWRfZ2VuZXJhdGlvbj1zdHIoZ2VuZXJhdGlvbiksCiAgICAgICAgICAgICAgICAgICAgICAgICAgIHN1Y2Nlc3Nvcj1zdWNjZXNzb3IsIHN1Y2Nlc3Nvcl9pZD1zdWNjZXNzb3JfaWQsCiAgICAgICAgICAgICAgICAgICAgICAgICAgIGFwcGVuZGVkX2lkcz1bZW50cnlbImlkIl0gZm9yIGVudHJ5IGluIGFkZGl0aW9uc10sCiAgICAgICAgICAgICAgICAgICAgICAgICAgIHplcm9fcmFkaXVzX2lkcz1bZW50cnlbImlkIl0gZm9yIGVudHJ5LCByYWRpdXMKICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICBpbiB6aXAoYWRkaXRpb25zLCBuZXdfcmFkaWkpIGlmIHJhZGl1cyA9PSAwXSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgb2xkX2NlbGxzX3VuY2hhbmdlZD1UcnVlLCBkZWNsYXJlZF9vbGRfZmllbGRfcG9pbnR3aXNlX3ByZXNlcnZlZD1UcnVlLAogICAgICAgICAgICAgICAgICAgICAgICAgICBmaXRzX2N1cnJlbnRfaGlhX3JhZGl1c19jYXA9YWxsKAogICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgcmFkaXVzIDw9IEhJQV9SQURJVVNfQ0FQIGZvciByYWRpdXMgaW4gcmFkaWkgKyBuZXdfcmFkaWkpLAogICAgICAgICAgICAgICAgICAgICAgICAgICBvd25lcl9DQVNfcGVyZm9ybWVkPUZhbHNlLCBuYXRpdmVfdmVyaWZpZWQ9RmFsc2UsCiAgICAgICAgICAgICAgICAgICAgICAgICAgIHJlcXVpcmVzX25ld19jb2RlY192ZXJzaW9uPVRydWUpLCB0cmFjZSkKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZXJyb3I6CiAgICAgICAgcHVibGljX2ZhaWx1cmUodHJhY2UsIGVycm9yKQogICAgICAgIHJhaXNlCg=="


class HarnessFailure(RuntimeError):
    pass


class HarnessBudget(HarnessFailure):
    pass


def must(value, label):
    if not value:
        raise HarnessFailure(label)


def canon(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def copy_json(value):
    return json.loads(canon(value))


def test_digest(label):
    return hashlib.sha256(("TEST_ONLY_NOT_A_PRODUCTION_REFERENCE::" + label).encode("ascii")).hexdigest()


def center(first=0, second=0, fill=None):
    if fill is not None:
        return [fill] * 128
    return [first, second] + [0] * 126


def patch(label):
    return {"bytes": 1536, "sha256": test_digest("PATCH::" + label)}


CONTEXT = test_digest("CONTEXT")
OLD_ID = "TEST_ONLY_OLD"


def state_value(old_center=None, radius="1"):
    return {"schema": "pft.append-only-q16-state.v1", "context_id": CONTEXT,
            "generation": "7", "cells": [
                {"id": OLD_ID, "center": center() if old_center is None else old_center,
                 "radius_sq": radius, "patch": patch("OLD")}]}


def request_value(name, point, mode):
    return {"schema": "pft.append-only-q16-request.v1", "context_id": CONTEXT,
            "id": "TEST_ONLY_" + name, "center": point, "patch": patch(name), "mode": mode}


def read_clock(clock, report, label):
    try:
        value = clock()
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("CLOCK_VALUE")
        return value
    except Exception as error:
        report["timing_errors"].append({"point": label, "type": type(error).__name__})
        return None


def elapsed(clock, report, start, label):
    end = read_clock(clock, report, label + "_end")
    if start is None or end is None:
        return None
    value = end - start
    if not math.isfinite(value) or value < 0:
        report["timing_errors"].append({"point": label, "type": "InvalidInterval"})
        return None
    return value

class Runner:
    def __init__(self, core, report):
        self.core = core
        self.report = report
        self.op_code = core["op"].__code__
        self.active_trace = None
        self.total_operations = 0
        self.case_names = set()

    def assertion(self, condition, label):
        self.report["assertions_attempted"] += 1
        must(condition, label)
        self.report["assertions_passed"] += 1

    def guard(self, frame, event, _argument):
        if event != "call" or frame.f_code is not self.op_code:
            return
        self.report["external_operation_guard_checks"] += 1
        trace = frame.f_locals.get("trace")
        if trace is not self.active_trace:
            self.report["external_operation_guard_refusals"] += 1
            raise HarnessBudget("GUARD_TRACE_IDENTITY")
        admitted = trace.get("operations_admitted")
        if (type(admitted) is not int or admitted < 0
                or admitted >= PER_CALL_OPERATION_CAP
                or self.total_operations + admitted >= TOTAL_OPERATION_CAP):
            self.report["external_operation_guard_refusals"] += 1
            raise HarnessBudget("HARNESS_OPERATION_CAP")

    def call(self, name, entry, state_raw, extra, expected_error=None):
        must(name not in self.case_names, "DUPLICATE_CASE")
        must(self.report["api_calls_attempted"] < API_CALL_CAP, "API_CALL_CAP")
        must(entry in ("propose", "prepare_append"), "ENTRY")
        self.case_names.add(name)
        inputs = [state_raw] + ([extra] if entry == "propose" else list(extra))
        must(all(type(raw) is bytes for raw in inputs), "HARNESS_INPUT_BYTES")
        before = [identity(raw) for raw in inputs]
        trace = {}
        record = {"name": name, "entry": entry, "expected_error": expected_error,
                  "input_identities_before": before, "validated": False,
                  "result": None, "exception": None}
        result, caught = None, None
        self.report["api_calls_attempted"] += 1
        guard_before = self.report["external_operation_guard_checks"]
        wall0 = read_clock(time.perf_counter, self.report, name + "_wall_start")
        cpu0 = read_clock(time.process_time, self.report, name + "_cpu_start")
        previous_profile = None
        profile_read = False
        self.active_trace = trace
        try:
            previous_profile = sys.getprofile()
            profile_read = True
            must(previous_profile is None, "EXISTING_PROFILE_NOT_REPLACED")
            sys.setprofile(self.guard)
            self.report["api_calls_invoked"] += 1
            result = self.core[entry](state_raw, extra, trace)
            self.report["api_calls_returned"] += 1
        except Exception as error:
            caught = error
            record["exception"] = {"type": type(error).__name__, "message": str(error)[:256],
                                   "is_exact_GeometryError": type(error) is self.core["GeometryError"]}
        finally:
            record["profile_restore_error"] = None
            try:
                if profile_read:
                    sys.setprofile(previous_profile)
            except Exception as cleanup_error:
                record["profile_restore_error"] = {
                    "type": type(cleanup_error).__name__, "message": str(cleanup_error)[:256]}
                if caught is None:
                    caught = cleanup_error
            self.active_trace = None
            self.total_operations += trace.get("operations_admitted", 0)
            self.report["core_operations_admitted_total"] = self.total_operations
            record["input_identities_after"] = [identity(raw) for raw in inputs]
            record["external_operation_guard_checks"] = (
                self.report["external_operation_guard_checks"] - guard_before)
            record["wall_seconds_to_call_snapshot"] = elapsed(
                time.perf_counter, self.report, wall0, name + "_wall")
            record["cpu_seconds_to_call_snapshot"] = elapsed(
                time.process_time, self.report, cpu0, name + "_cpu")
            if result is None:
                record["trace"] = trace
            else:
                record["result"] = result
            self.report["records"].append(record)

        self.assertion(record["profile_restore_error"] is None, name + ":PROFILE_RESTORED")
        self.assertion(record["input_identities_before"] == record["input_identities_after"],
                       name + ":INPUTS_UNCHANGED")
        counters = [trace.get(key) for key in (
            "operations_attempted", "operations_admitted",
            "operations_returned", "operations_validated")]
        self.assertion(all(type(value) is int and value >= 0 for value in counters),
                       name + ":TRACE_COUNTERS")
        self.assertion(counters[0] == counters[1] == counters[2] == counters[3],
                       name + ":ORDINARY_TRACE_COUNTS")
        self.assertion(counters[1] <= PER_CALL_OPERATION_CAP
                       and self.total_operations <= TOTAL_OPERATION_CAP,
                       name + ":OPERATION_LIMITS")
        self.assertion(type(trace.get("binary_iterations")) is int
                       and 0 <= trace["binary_iterations"] <= PER_CALL_BINARY_CAP,
                       name + ":BINARY_LIMIT")
        self.assertion(record["external_operation_guard_checks"] == counters[0],
                       name + ":GUARD_COUNT")
        self.assertion(sum(trace["by_operation"].values()) == counters[3],
                       name + ":OPERATION_KINDS")
        self.assertion(trace["model_calls"] == trace["gate_queries"]
                       == trace["owner_CAS_calls"] == 0, name + ":NO_AUTHORITY")
        if expected_error is None:
            self.assertion(caught is None and type(result) is dict, name + ":RETURN")
            self.assertion(result["trace"] is trace and trace["status"] == "prepared"
                           and trace["public_returned"] == 1, name + ":RETURN_TRACE")
            self.assertion(result["owner_CAS_performed"] is False
                           and result["native_verified"] is False
                           and result["requires_new_codec_version"] is True,
                           name + ":PREPARED_ONLY")
        else:
            self.assertion(type(caught) is self.core["GeometryError"]
                           and str(caught) == expected_error, name + ":EXPECTED_REJECTION")
            self.assertion(result is None and trace["status"] == "failed"
                           and trace["public_returned"] == 0, name + ":REJECTION_TRACE")
            self.report["expected_rejections"] += 1
        record["validated"] = True
        self.report["api_calls_validated"] += 1
        return result

    def proposal(self, name, base, request, expected_radius):
        result = self.call(name, "propose", base, canon(request))
        proposal = result["proposal"]
        self.assertion(proposal["cell"]["radius_sq"] == expected_radius, name + ":RADIUS")
        self.assertion(proposal["cell"]["id"] == request["id"]
                       and proposal["cell"]["center"] == request["center"]
                       and proposal["cell"]["patch"] == request["patch"], name + ":CELL")
        self.assertion(proposal["base_generation"] == "7"
                       and proposal["context_id"] == CONTEXT, name + ":BINDING")
        self.assertion(proposal["maximality_blocker"] == (
            OLD_ID if request["mode"] == "max_real" else None), name + ":WITNESS")
        return result


def fixed_cases(runner):
    a = runner.assertion
    base_value = state_value()
    base = canon(base_value)
    c2m = runner.proposal("01_c2_max_zero", base,
                         request_value("C2M", center(2), "max_real"), "0")
    a(c2m["zero_radius_requires_new_codec"] is True, "01:CODEC_GAP")
    runner.proposal("02_c2_zero", base, request_value("C2Z", center(2), "zero"), "0")
    c3m = runner.proposal("03_c3_max_three", base,
                         request_value("C3M", center(3), "max_real"), "3")
    bad = copy_json(c3m["proposal"])
    bad["cell"]["radius_sq"] = "4"
    runner.call("04_tangent_radius_four", "prepare_append", base, [canon(bad)],
                "NEW_OLD_SUPPORT_CONFLICT")
    runner.call("05_center_inside", "propose", base,
                canon(request_value("INSIDE", center(0), "zero")),
                "CENTER_IN_OLD_CLOSED_SUPPORT")
    runner.call("06_center_boundary", "propose", base,
                canon(request_value("BOUNDARY", center(1), "zero")),
                "CENTER_IN_OLD_CLOSED_SUPPORT")
    empty = copy_json(base_value)
    empty["cells"] = []
    runner.call("07_empty_state", "propose", canon(empty),
                canon(request_value("EMPTY", center(3), "max_real")), "NONEMPTY_STATE_CAP")
    c5m = runner.proposal("08_c5_max_fifteen", base,
                         request_value("C5M", center(5), "max_real"), "15")
    runner.call("09_concurrent_max_conflict", "prepare_append", base,
                [canon(c3m["proposal"]), canon(c5m["proposal"])], "NEW_NEW_SUPPORT_CONFLICT")
    c3z = runner.proposal("10_c3_zero", base,
                         request_value("C3Z", center(3), "zero"), "0")
    c5z = runner.proposal("11_c5_zero", base,
                         request_value("C5Z", center(5), "zero"), "0")
    appended = runner.call("12_two_zero_success", "prepare_append", base,
                           [canon(c3z["proposal"]), canon(c5z["proposal"])])
    a(appended["successor"]["generation"] == "8", "12:GENERATION")
    a(appended["successor"]["cells"][:1] == base_value["cells"], "12:OLD_TUPLE")
    a(appended["successor"]["cells"][1:] == [
        c3z["proposal"]["cell"], c5z["proposal"]["cell"]], "12:APPEND_ORDER")
    a(appended["old_cells_unchanged"] is True
      and appended["declared_old_field_pointwise_preserved"] is True, "12:DECLARED_FIELD")
    a(appended["appended_ids"] == ["TEST_ONLY_C3Z", "TEST_ONLY_C5Z"]
      and appended["zero_radius_ids"] == ["TEST_ONLY_C3Z", "TEST_ONLY_C5Z"],
      "12:ZERO_IDS")
    repeated = copy_json(c3z["proposal"])
    repeated["cell"]["id"] = "TEST_ONLY_SAME_CENTER_OTHER_PATCH"
    repeated["cell"]["patch"] = patch("SAME_CENTER_OTHER")
    runner.call("13_same_center_different_patch", "prepare_append", base,
                [canon(c3z["proposal"]), canon(repeated)], "NEW_NEW_SUPPORT_CONFLICT")
    bad = copy_json(c3m["proposal"])
    bad["base_state_id"] = test_digest("STALE_BASE")
    runner.call("14_stale_digest", "prepare_append", base, [canon(bad)], "STALE_BASE_STATE")
    bad = copy_json(c3m["proposal"])
    bad["base_generation"] = "8"
    runner.call("15_stale_generation", "prepare_append", base, [canon(bad)],
                "STALE_BASE_GENERATION")
    bad = copy_json(c3m["proposal"])
    bad["context_id"] = test_digest("OTHER_CONTEXT")
    runner.call("16_context_mismatch", "prepare_append", base, [canon(bad)],
                "CONTEXT_MISMATCH")
    bad = copy_json(c3m["proposal"])
    bad["cell"]["id"] = OLD_ID
    runner.call("17_old_id", "prepare_append", base, [canon(bad)], "DUPLICATE_CELL_ID")
    bad = copy_json(c3m["proposal"])
    bad["cell"]["radius_sq"] = "2"
    runner.call("18_forged_max_radius_two", "prepare_append", base, [canon(bad)],
                "MAXIMALITY_POSTCHECK")
    bad = copy_json(c3m["proposal"])
    bad["maximality_blocker"] = "TEST_ONLY_UNKNOWN"
    runner.call("19_unknown_max_witness", "prepare_append", base, [canon(bad)],
                "MAXIMALITY_BLOCKER_ID")
    bad = copy_json(c3z["proposal"])
    bad["cell"]["radius_sq"] = "1"
    runner.call("20_zero_mode_positive_radius", "prepare_append", base, [canon(bad)],
                "ZERO_MODE")
    lattice_base = canon(state_value(radius="3"))
    lattice = runner.proposal("21_real_class_max_two", lattice_base,
                              request_value("LATTICE", center(3, 1), "max_real"), "2")
    bad = copy_json(lattice["proposal"])
    bad["cell"]["radius_sq"] = "3"
    runner.call("22_lattice_safe_but_real_overlap", "prepare_append", lattice_base,
                [canon(bad)], "NEW_OLD_SUPPORT_CONFLICT")
    extremes_value = state_value(old_center=center(fill=-16777216), radius="0")
    extremes = canon(extremes_value)
    wide = runner.proposal("23_coordinate_extrema", extremes,
                           request_value("EXTREME", center(fill=16777216), "max_real"),
                           "144115188075855871")
    a(wide["trace"]["binary_iterations"] == 57, "23:BINARY_57")
    a(wide["new_radius_fits_current_hia_cap"] is False, "23:HIA_CAP_FALSE")
    final = runner.call("24_extreme_append", "prepare_append", extremes,
                        [canon(wide["proposal"])])
    a(final["fits_current_hia_radius_cap"] is False, "24:HIA_CAP_FALSE")
    a(final["successor"]["generation"] == "8"
      and final["successor"]["cells"][:1] == extremes_value["cells"], "24:OLD_TUPLE")


def main():
    report = {
        "schema": "pft.append-only-q16-qualification.v1",
        "status": "entered",
        "fixed_case_plan": "24 calls: 10 returns and 14 GeometryError rejections",
        "scope": "TEST_ONLY pure geometry; no real model, query, patch or owner",
        "api_call_cap": API_CALL_CAP,
        "per_call_operation_cap": PER_CALL_OPERATION_CAP,
        "total_operation_cap": TOTAL_OPERATION_CAP,
        "per_call_binary_cap": PER_CALL_BINARY_CAP,
        "output_cap_bytes": OUTPUT_CAP,
        "api_calls_attempted": 0, "api_calls_invoked": 0,
        "api_calls_returned": 0, "api_calls_validated": 0,
        "expected_rejections": 0,
        "assertions_attempted": 0, "assertions_passed": 0,
        "external_operation_guard_checks": 0, "external_operation_guard_refusals": 0,
        "core_operations_admitted_total": 0,
        "core_compile_attempted": 0, "core_compile_returned": 0,
        "core_exec_attempted": 0, "core_exec_returned": 0,
        "timing_errors": [], "records": [],
        "input_files_read": 0, "model_calls": 0, "gate_queries": 0,
        "native_calls": 0, "HIA_calls": 0, "production_CAS_calls": 0,
        "actual_patch_payloads_materialized": 0, "publication_authority": False,
        "production_adoption": False, "whole_process_terminal_observed": False,
        "whole_process_cost": None, "rss_bytes": None,
        "runtime": {"python_version": sys.version, "implementation": sys.implementation.name,
                    "executable": sys.executable},
        "test_reference_contract": {
            "digest_prefix": "TEST_ONLY_NOT_A_PRODUCTION_REFERENCE::",
            "context_tag": "CONTEXT",
            "patch_tag_prefix": "PATCH::",
            "declared_patch_bytes_for_schema": 1536,
            "digests_are_hashes_of_test_labels_not_patch_payloads": True,
            "no_test_reference_may_be_adopted": True
        }
    }
    wall0 = read_clock(time.perf_counter, report, "body_wall_start")
    cpu0 = read_clock(time.process_time, report, "body_cpu_start")
    try:
        raw = base64.b64decode(CORE_BASE64, validate=True)
        report["core_source_identity"] = identity(raw)
        must(report["core_source_identity"] == {"bytes": CORE_BYTES, "sha256": CORE_SHA256},
             "EMBEDDED_CORE_PIN")
        must(base64.b64encode(raw).decode("ascii") == CORE_BASE64, "CORE_BASE64_CANONICAL")
        core = {"__name__": "pft_append_geometry_pinned_v1"}
        report["core_compile_attempted"] = 1
        code = compile(raw.decode("utf-8"), CORE_FILENAME, "exec", dont_inherit=True)
        report["core_compile_returned"] = 1
        report["core_exec_attempted"] = 1
        exec(code, core, core)
        report["core_exec_returned"] = 1
        must(core["DIM"] == 128 and core["MAX_CELLS"] == 64
             and core["MAX_ADDITIONS"] == 2 and core["MAX_OPERATIONS"] == 1200000
             and core["MAX_INTERMEDIATE_BITS"] == 128, "CORE_CONSTANTS")
        runner = Runner(core, report)
        fixed_cases(runner)
        runner.assertion(report["api_calls_attempted"] == EXPECTED_API_CALLS
                         and report["api_calls_invoked"] == EXPECTED_API_CALLS
                         and report["api_calls_validated"] == EXPECTED_API_CALLS,
                         "FINAL_24_CALLS")
        runner.assertion(report["api_calls_returned"] == 10
                         and report["expected_rejections"] == 14, "FINAL_10_14")
        runner.assertion(len(report["records"]) == 24
                         and all(record["validated"] for record in report["records"]),
                         "FINAL_COMPLETE_RECORDS")
        runner.assertion(report["external_operation_guard_refusals"] == 0,
                         "FINAL_NO_BUDGET_REFUSAL")
        runner.assertion(report["external_operation_guard_checks"]
                         == report["core_operations_admitted_total"], "FINAL_GUARD_LEDGER")
        report["status"] = "passed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error)[:512]}
    finally:
        report["body_wall_seconds_to_report_snapshot"] = elapsed(
            time.perf_counter, report, wall0, "body_wall")
        report["body_cpu_seconds_to_report_snapshot"] = elapsed(
            time.process_time, report, cpu0, "body_cpu")
        report["cost_boundary"] = (
            "body snapshot precedes final JSON encoding/stdout write/flush; "
            "the external ROG supervisor must report whole-process terminal and cost")
    try:
        raw = canon(report)
        if len(raw) > OUTPUT_CAP:
            report = {
                "schema": "pft.append-only-q16-qualification-output-failure.v1",
                "status": "failed", "error": "OUTPUT_CAP",
                "unemitted_full_report_identity": identity(raw),
                "complete_records_preserved_in_stdout": False,
                "api_calls_attempted": report["api_calls_attempted"],
                "api_calls_returned": report["api_calls_returned"],
                "expected_rejections": report["expected_rejections"],
                "core_operations_admitted_total": report["core_operations_admitted_total"],
                "whole_process_cost": None
            }
            raw = canon(report)
        must(len(raw) <= OUTPUT_CAP, "FINAL_OUTPUT_CAP")
        count = sys.stdout.buffer.write(raw)
        must(count == len(raw), "SHORT_STDOUT_WRITE")
        sys.stdout.buffer.flush()
    except Exception as error:
        # Never retry stdout: a flush failure may follow a complete first write.
        note = {"status": "failed", "stage": "stdout_recording",
                "type": type(error).__name__, "message": str(error)[:256],
                "stdout_retry_attempted": False}
        try:
            sys.stderr.write(json.dumps(note, sort_keys=True, separators=(",", ":")) + "\n")
            sys.stderr.flush()
        except Exception:
            pass
        return 1
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
