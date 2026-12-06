"""Open the glasses app on this Mac the way the glasses open a full-screen page.

    python3 tools/hud_fullscreen.py [app folder, default hud] [port, default 8765]
    then open http://127.0.0.1:8765/ in Chrome

Why this exists: `aix preview` (0.13.0) always hosts a page as the `_current` card, and the
Ink runtime refuses audio playback there ("AudioContext.resume is unavailable while InkView
target is _current"), so the talk feature cannot start in that simulator. This host opens the
same files with `initialTarget: '_blank'` and grants the microphone request, following the
runtime check in yodaos-project/agora-aiui-sdk (scripts/test-ink.js).

The Ink runtime is served from tools/ink-web, because its audio module is fetched next to the
runtime file and the CDN that `aix preview` uses does not carry it (404). Install it once:

    npm install --prefix tools/ink-web --ignore-scripts @yodaos-pkg/ink@0.20.1
"""
import base64
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "hud").resolve()
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
INK = Path(__file__).resolve().parent / "ink-web" / "node_modules" / "@yodaos-pkg" / "ink"  # same version as `aix preview` 0.13.0
MIME = {".js": "text/javascript", ".wasm": "application/wasm", ".json": "application/json"}
SKIP = {".aix", ".git", ".DS_Store", "package-lock.json"}

PAGE = """<!doctype html>
<html lang="ko"><meta charset="utf-8"><title>안경 앱 전체 화면 시험</title>
<style>
  body { margin: 24px; background: #101613; color: #e6efe8; font: 15px/1.5 -apple-system, "Apple SD Gothic Neo", sans-serif; }
  canvas { display: block; width: 480px; height: 352px; background: #000; border-radius: 14px; outline: none; }
  canvas:focus-visible { box-shadow: 0 0 0 2px #40d873; }
  button { margin: 14px 8px 0 0; padding: 8px 18px; border: 1px solid #40d873; border-radius: 10px; background: transparent; color: #40d873; font: inherit; cursor: pointer; }
  p { max-width: 480px; opacity: .75; }
  #status { opacity: 1; }
</style>
<canvas id="screen" tabindex="0" aria-label="안경 화면"></canvas>
<button id="enter" type="button">안경 다리 누르기 (Enter)</button>
<button id="next" type="button">쓸어 넘기기: 다음 언어 (↓)</button>
<button id="prev" type="button">이전 언어 (↑)</button>
<button id="back" type="button">뒤로 (Backspace)</button>
<p id="status">불러오는 중</p>
<p>전체 화면(_blank) 모드로 연 안경 앱입니다. 버튼이나 키보드의 Enter 로 말하기를 켜고 끄고, 화살표 위아래 키로 언어를 바꿉니다. 마이크 허용을 물으면 허용하세요. 주소 끝에 ?scale=2 를 붙이면 두 배로 크게 보입니다.</p>
<script type="importmap">{"imports":{"@yodaos-pkg/ink":"/ink/index.js"}}</script>
<script type="module">
  const status = document.getElementById('status');
  const canvas = document.getElementById('screen');
  try {
    const { createInkView } = await import('@yodaos-pkg/ink');
    const files = Object.fromEntries((await (await fetch('/bundle')).json()).map((f) => [f.path, Uint8Array.from(atob(f.base64), (c) => c.charCodeAt(0))]));
    // ?scale=2 로 열면 화면을 두 배로 키운다(발표 때 옆 사람도 보이게). 앱이 그리는 크기는 480x352 그대로다.
    const scale = Number(new URLSearchParams(location.search).get('scale')) || 1;
    canvas.style.width = `${480 * scale}px`;
    canvas.style.height = `${352 * scale}px`;
    const view = await createInkView({
      canvas, width: 480, height: 352, layoutMode: 'bounded', scaleFactor: (window.devicePixelRatio || 1) * scale, appFps: 30,
      permissionChecks: true, permissionRequests: true,
      hostCapabilities: { permissions: { request: ({ permissions }) => permissions.map((name) => ({ name, granted: true })) } },
    });
    if (typeof view.bindDomEvents === 'function') view.bindDomEvents({ canvas });
    if (typeof view.startRendering === 'function') view.startRendering();
    view.openBundle({ appId: 'factory-hud', files, hostOptions: { initialTarget: '_blank', initialFocus: 'focus' } });
    canvas.focus();
    const press = (key, keyCode) => {
      canvas.focus();
      for (const type of ['keydown', 'keyup']) {
        const event = new KeyboardEvent(type, { key, code: key, bubbles: true, cancelable: true });
        Object.defineProperty(event, 'keyCode', { value: keyCode });
        Object.defineProperty(event, 'which', { value: keyCode });
        canvas.dispatchEvent(event);
      }
    };
    document.getElementById('enter').addEventListener('click', () => press('Enter', 13));
    document.getElementById('back').addEventListener('click', () => press('Backspace', 8));
    document.getElementById('next').addEventListener('click', () => press('ArrowDown', 40));
    document.getElementById('prev').addEventListener('click', () => press('ArrowUp', 38));
    status.textContent = `준비됨 · 파일 ${Object.keys(files).length}개`;
    window.inkReady = true;
  } catch (error) {
    status.textContent = `실패: ${error}`;
    window.inkError = String(error);
  }
</script>
</html>
"""


def bundle():
    files = []
    for path in sorted(APP.rglob("*")):
        if path.is_file() and not SKIP.intersection(path.relative_to(APP).parts):
            files.append({"path": path.relative_to(APP).as_posix(), "base64": base64.b64encode(path.read_bytes()).decode()})
    return files


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        runtime_file = (INK / path[len("/ink/"):]).resolve() if path.startswith("/ink/") else None
        if path == "/":
            body, kind = PAGE.encode(), "text/html; charset=utf-8"
        elif path == "/bundle":
            body, kind = json.dumps(bundle()).encode(), "application/json"  # read on every load, so edits show on refresh
        elif runtime_file and runtime_file.is_file() and INK in runtime_file.parents:
            body, kind = runtime_file.read_bytes(), MIME.get(runtime_file.suffix, "application/octet-stream")
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    if not (INK / "index.js").is_file():
        sys.exit("Ink 런타임이 없습니다. 먼저: npm install --prefix tools/ink-web --ignore-scripts @yodaos-pkg/ink@0.20.1")
    print(f"안경 앱 전체 화면 시험: http://127.0.0.1:{PORT}/  (앱: {APP})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
