"""Private, finite Kaggle GPU job. No public endpoint or tunnel."""
import os
import subprocess as sp
import sys
import time
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/dileep12072024-sudo/dileep12072024-sudo.github.io/main/student-ai/"
MODEL = "qwen3.5:9b"
CONTEXT = 4096
work = Path("/kaggle/working")
(work / "mcp-report.json").unlink(missing_ok=True)
temp = Path("/tmp/student-ai")
temp.mkdir(exist_ok=True)
def run(*args, **kw):
    return sp.run(args, check=True, **kw)

run("nvidia-smi")
run(sys.executable, "-m", "venv", str(temp / "venv"))
python = str(temp / "venv/bin/python")
run(python, "-m", "pip", "install", "mcp>=1,<2",
    "git+https://github.com/dileep12072024-sudo/LabVIEW-OmniBridge.git")
installer = temp / "install-ollama.sh"
urllib.request.urlretrieve("https://ollama.com/install.sh", installer)
run("sh", str(installer))
os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"
os.environ["OLLAMA_MODELS"] = str(temp / "models")
server = sp.Popen(["ollama", "serve"])
try:
    for _ in range(90):
        if server.poll() is not None:
            raise RuntimeError("Ollama stopped")
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2):
                break
        except Exception:
            time.sleep(2)
    else:
        raise RuntimeError("Ollama did not start")
    run("ollama", "pull", MODEL, timeout=3600)
    helper = temp / "mcp_check.py"
    urllib.request.urlretrieve(BASE + "mcp_check.py", helper)
    run(python, str(helper), "--model", MODEL, "--context", str(CONTEXT), "--report", str(work / "mcp-report.json"), timeout=1800)
    run("ollama", "ps")
finally:
    server.terminate()
    try:
        server.wait(timeout=15)
    except sp.TimeoutExpired:
        server.kill()
        server.wait()
