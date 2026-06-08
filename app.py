import html
import os
import re
from collections import deque
from pathlib import Path

from flask import Flask, jsonify, request, render_template_string
from mcrcon import MCRcon

RCON_HOST = os.environ.get("RCON_HOST", "purpur")
RCON_PORT = int(os.environ.get("RCON_PORT", "25575"))
RCON_PASSWORD = os.environ["RCON_PASSWORD"]
LOG_FILE = Path(os.environ.get("LOG_FILE", "/mc-data/logs/latest.log"))

app = Flask(__name__)

MC_COLORS = {
    "0": "#000000", "1": "#0000aa", "2": "#00aa00", "3": "#00aaaa",
    "4": "#aa0000", "5": "#aa00aa", "6": "#ffaa00", "7": "#aaaaaa",
    "8": "#555555", "9": "#5555ff", "a": "#55ff55", "b": "#55ffff",
    "c": "#ff5555", "d": "#ff55ff", "e": "#ffff55", "f": "#ffffff",
}
STYLE_CODES = {
    "l": "font-weight:700",
    "o": "font-style:italic",
    "n": "text-decoration:underline",
    "m": "text-decoration:line-through",
}


def minecraft_to_html(text: str) -> str:
    out = []
    open_span = False
    color = None
    styles = []
    i = 0

    def close_span():
        nonlocal open_span
        if open_span:
            out.append("</span>")
            open_span = False

    def open_current():
        nonlocal open_span
        css = []
        if color:
            css.append(f"color:{color}")
        css.extend(styles)
        if css:
            out.append(f"<span style='{html.escape(';'.join(css), quote=True)}'>")
            open_span = True

    while i < len(text):
        if text[i] == "§" and i + 1 < len(text):
            code = text[i + 1].lower()
            if code == "x" and i + 13 < len(text):
                parts = text[i + 2:i + 14]
                if re.fullmatch(r"(§[0-9a-fA-F]){6}", parts):
                    close_span()
                    color = "#" + "".join(parts[j + 1] for j in range(0, 12, 2))
                    styles = []
                    open_current()
                    i += 14
                    continue
            if code in MC_COLORS:
                close_span()
                color = MC_COLORS[code]
                styles = []
                open_current()
                i += 2
                continue
            if code in STYLE_CODES:
                close_span()
                styles.append(STYLE_CODES[code])
                open_current()
                i += 2
                continue
            if code == "r":
                close_span()
                color = None
                styles = []
                i += 2
                continue
            i += 2
            continue
        out.append(html.escape(text[i]))
        i += 1
    close_span()
    return "".join(out)


PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Minecraft Console</title>
  <style>
    :root { color-scheme: dark; }
    body { font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 1100px; margin: 1.5rem auto; padding: 0 1rem; background: #0b1020; color: #e5e7eb; }
    h1, h2 { margin: 0 0 .5rem; }
    h2 { margin-top: 1.25rem; }
    .muted { color: #9ca3af; }
    form { display: flex; gap: .5rem; margin: 1rem 0 .75rem; }
    input { flex: 1; padding: .8rem; border-radius: .5rem; border: 1px solid #374151; background: #020617; color: #f9fafb; font-size: 1rem; }
    button { padding: .8rem 1rem; border-radius: .5rem; border: 0; background: #22c55e; color: #052e16; font-weight: 800; cursor: pointer; }
    button.secondary { background: #334155; color: #e5e7eb; }
    .examples { display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: .75rem; }
    .examples button { padding: .35rem .55rem; background: #1f2937; color: #d1d5db; font-weight: 600; }
    .panel { background: #020617; border: 1px solid #334155; border-radius: .6rem; padding: .8rem; }
    pre { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; font-size: 13px; line-height: 1.45; tab-size: 2; }
    #response { min-height: 5rem; }
    #logs { height: 28rem; overflow: auto; white-space: pre; overflow-wrap: normal; }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 1rem; }
    .status { color: #93c5fd; font-size: .9rem; }
    .prompt { color: #93c5fd; font-weight: 700; }
  </style>
</head>
<body>
  <h1>Minecraft Console</h1>
  <div class="muted">Run commands without a leading slash. Minecraft color codes are rendered. Logs auto-refresh every 5 seconds.</div>

  <form id="cmd-form" autocomplete="off">
    <input id="command" name="command" autofocus placeholder="whitelist list">
    <button type="submit">Run</button>
  </form>

  <div class="examples">
    <button type="button" data-cmd="list">list</button>
    <button type="button" data-cmd="version">version</button>
    <button type="button" data-cmd="plugins">plugins</button>
    <button type="button" data-cmd="whitelist list">whitelist list</button>
    <button type="button" data-cmd="say hello">say hello</button>
  </div>

  <h2>Command response</h2>
  <div class="panel"><pre id="response">Ready.</pre></div>

  <div class="row">
    <h2>Server logs</h2>
    <div>
      <span id="log-status" class="status"></span>
      <button id="refresh" type="button" class="secondary">Refresh</button>
    </div>
  </div>
  <div class="panel"><pre id="logs">Loading logs…</pre></div>

<script>
const form = document.getElementById('cmd-form');
const input = document.getElementById('command');
const responseBox = document.getElementById('response');
const logsBox = document.getElementById('logs');
const logStatus = document.getElementById('log-status');
function escapeHtml(s) { return s.replace(/[&<>\"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[c])); }

async function runCommand(command) {
  command = command.trim().replace(/^\/+/, '');
  if (!command) return;
  responseBox.textContent = `> ${command}\nRunning…`;
  input.value = '';
  input.focus();
  const res = await fetch('/api/command', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ command })
  });
  const data = await res.json();
  responseBox.innerHTML = `<span class="prompt">&gt; ${escapeHtml(command)}</span><br>${data.html || '(no output)'}`;
  loadLogs(true);
}

async function loadLogs(stickToBottom = false) {
  const wasAtBottom = logsBox.scrollTop + logsBox.clientHeight >= logsBox.scrollHeight - 20;
  try {
    const res = await fetch('/api/logs?lines=250');
    const data = await res.json();
    logsBox.innerHTML = data.html || '(no logs found)';
    logStatus.textContent = new Date().toLocaleTimeString();
    if (stickToBottom || wasAtBottom) logsBox.scrollTop = logsBox.scrollHeight;
  } catch (err) {
    logsBox.textContent = `Error loading logs: ${err}`;
  }
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  runCommand(input.value);
});

document.querySelectorAll('[data-cmd]').forEach(btn => {
  btn.addEventListener('click', () => runCommand(btn.dataset.cmd));
});

document.getElementById('refresh').addEventListener('click', () => loadLogs(true));
loadLogs(true);
setInterval(() => loadLogs(false), 5000);
</script>
</body>
</html>
"""


RCON_LOG_PATTERNS = (
    "[RCON Listener",
    "[RCON Client",
    "Thread RCON Client",
)


def is_noise_log_line(line: str) -> bool:
    return any(pattern in line for pattern in RCON_LOG_PATTERNS)


def tail_file(path: Path, lines: int = 250) -> str:
    if not path.exists():
        return f"Log file not found: {path}"
    kept = deque(maxlen=max(1, min(lines, 1000)))
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if not is_noise_log_line(line):
                kept.append(line)
    return "".join(kept)


@app.get("/healthz")
def healthz():
    return "ok\n"


@app.get("/")
def index():
    return render_template_string(PAGE)


@app.post("/api/command")
def command():
    data = request.get_json(silent=True) or {}
    cmd = str(data.get("command", "")).strip().lstrip("/")
    if not cmd:
        return jsonify(output="", html="")
    try:
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT, timeout=10) as mcr:
            output = mcr.command(cmd) or "(no output)"
    except Exception as exc:
        output = f"Error: {exc}"
    return jsonify(output=output, html=minecraft_to_html(output))


@app.get("/api/logs")
def logs():
    try:
        lines = int(request.args.get("lines", "250"))
    except ValueError:
        lines = 250
    log_text = tail_file(LOG_FILE, lines)
    return jsonify(logs=log_text, html=minecraft_to_html(log_text))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
