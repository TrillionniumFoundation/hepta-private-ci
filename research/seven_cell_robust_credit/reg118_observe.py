"""One local Responses stream. Count exact model output without saving prompts or text."""
from contextlib import contextmanager
from hashlib import sha256
import http.client
from http.server import BaseHTTPRequestHandler,HTTPServer
import json
from threading import Thread


def summary(status,events):
    kinds=[e.get("type") for e in events]
    delta="".join(e["delta"] for e in events if e.get("type")=="response.output_text.delta")
    finals=[e["text"] for e in events if e.get("type")=="response.output_text.done"]
    ended=[e["response"] for e in events if e.get("type")=="response.completed"]
    content=[c["text"] for item in ended for out in item.get("output",[]) if out.get("type")=="message"
             for c in out.get("content",[]) if c.get("type")=="output_text"]
    tools=sum(e.get("item",{}).get("type")=="function_call" for e in events
              if e.get("type")=="response.output_item.added")
    return dict(http=status,events=len(kinds),completed=len(ended),done=len(finals),messages=len(content),
                tool_calls=tools,text_bytes=len(delta.encode()),text_sha256=sha256(delta.encode()).hexdigest(),
                exact=delta=="READY",trimmed=delta.strip()=="READY",done_matches=finals==[delta],
                message_matches=content==[delta])


@contextmanager
def observe(port):
    records=[]

    class Local(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def do_POST(self):
            size=int(self.headers.get("Content-Length","0"))
            if self.path!="/v1/responses" or not 0<size<=2**21 or len(records)>=4:
                self.send_error(400)
                return
            self.connection.settimeout(150)
            h={k:self.headers[k] for k in ("Content-Type","Content-Encoding","Accept") if k in self.headers}
            upstream=http.client.HTTPConnection("127.0.0.1",port,timeout=150)
            events=[]
            try:
                upstream.request("POST","/v1/responses",self.rfile.read(size),h)
                response=upstream.getresponse()
                self.send_response(response.status)
                self.send_header("Content-Type",response.getheader("Content-Type","text/event-stream"))
                self.send_header("Connection","close")
                self.end_headers()
                while line:=response.readline(2**20):
                    self.wfile.write(line)
                    self.wfile.flush()
                    if line.startswith(b"data:") and line[5:].strip()!=b"[DONE]":
                        events.append(json.loads(line[5:]))
                records.append(summary(response.status,events))
            finally:
                upstream.close()

    with HTTPServer(("127.0.0.1",0),Local) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            yield server.server_port,records
        finally:
            server.shutdown()
            thread.join(5)
