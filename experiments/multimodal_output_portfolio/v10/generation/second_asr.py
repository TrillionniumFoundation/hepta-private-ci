"""Download and verify the separately scored speech recognizer alongside the tiny model."""
from asr_build import save,Path,hashlib
SECOND="137c40403d78fd54d454da0f9bd998f78703390c"
if __name__=="__main__":
    p=Path("base.en.bin")
    save("https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin",p)
    assert hashlib.sha1(p.read_bytes()).hexdigest()==SECOND
    print("verified",SECOND)
