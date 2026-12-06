"""안경에 넣을 묶음(.aix)을 만든다.

    python3 tools/pack_glasses.py [출력 파일, 기본 hud-glasses.aix] [full-duplex | half-duplex]

우분투 서버의 공개 주소와 토큰을 agent/server/.env.local 의 MCP_ENDPOINT, MCP_TOKEN 에서 읽어
안경 앱 설정(상태 주소, 시작 도우미 주소, 두 토큰)에 넣는다. 값은 임시 사본에만 넣으므로
저장소의 hud/config.js 는 localhost 그대로 남는다. 만들어진 묶음에는 토큰이 들어 있으니 공유하지 않는다.

마이크는 기본이 전이중(full-duplex)이다. 주최 측 공식 예제가 안경에서 쓰는 값이고, 에이전트가 말하는 중에도
"멈춰"가 들어간다. 안경에서 에이전트가 제 목소리를 듣고 끊기면 half-duplex 로 다시 묶는다.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "hud-glasses.aix").resolve()
MIC = sys.argv[2] if len(sys.argv) > 2 else "full-duplex"
if MIC not in ("full-duplex", "half-duplex"):
    sys.exit("마이크 방식은 full-duplex 또는 half-duplex")

env = {}
for line in (ROOT / "agent/server/.env.local").read_text().splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip().strip("\"'")
base = env["MCP_ENDPOINT"].removesuffix("/mcp").rstrip("/")
token = env["MCP_TOKEN"]
if not base.startswith("https://") or not token:
    sys.exit("MCP_ENDPOINT 는 https 주소여야 하고 MCP_TOKEN 이 있어야 한다 (agent/server/.env.local)")

# 묶음에 넣는 것만 옮긴다(주최 측 공식 예제의 pack-agent.js 와 같은 방식).
# .aix/agent-id 가 같이 가야 Studio 에서 같은 앱으로 갱신된다. 음성 SDK 는 lib/agora-aiui 에 있다.
PARTS = ["app.js", "app.json", "package.json", "config.js", "pages", "lib", ".aix"]

with tempfile.TemporaryDirectory() as tmp:
    app = Path(tmp) / "hud"
    app.mkdir()
    for name in PARTS:
        source = ROOT / "hud" / name
        if source.is_dir():
            shutil.copytree(source, app / name)
        elif source.exists():
            shutil.copy2(source, app / name)
    config = app / "config.js"
    text = config.read_text()
    for name, value in (("statusURL", f"{base}/status"), ("statusToken", token), ("helperURL", base), ("helperToken", token), ("microphoneMode", MIC)):
        text, count = re.subn(rf"({name}:\s*)'[^']*'", lambda m: f"{m.group(1)}'{value}'", text)
        if count != 1:
            sys.exit(f"hud/config.js 에서 {name} 을 찾지 못했다")
    config.write_text(text)
    subprocess.run(["npx", "-y", "@yodaos-pkg/aix-cli@0.13.0", "pack", str(app), "-o", str(OUT), "-O"], check=True)

with zipfile.ZipFile(OUT) as bundle:
    packed = bundle.read("config.js").decode()
    names = bundle.namelist()
assert base in packed and "localhost" not in packed, "묶음의 설정에 공개 주소가 들어가지 않았다"
assert MIC in packed, "묶음의 설정에 마이크 방식이 들어가지 않았다"
assert "lib/agora-aiui/session.js" in names, "묶음에 음성 SDK 가 없다"
assert not any(n.endswith(".d.ts") or n.startswith("node_modules/") for n in names), "Studio 가 거절하는 파일이 묶음에 들어갔다"
print(f"{OUT.name}: 파일 {len(names)}개, 접속 주소 {base}, 마이크 {MIC} (토큰이 들어 있다. 공유하지 않는다)")
