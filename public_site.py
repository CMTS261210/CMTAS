"""Build the public Pages artifact from the private CMTAS registry."""

# foxconn+ jason 2026/12/10

from hashlib import sha256
from html import escape
import json
from pathlib import Path
from shutil import copyfile
import subprocess

from cmtas import DEVICE_ID, completed_asset, read_file, release_for

STATE = Path("public-site-state.json")
OUTPUT = Path("_site")


def selected_log(repo, device, request_id):
    request, _ = read_file(repo, device, "request.json")
    if not request or request.get("device_id") != device or request.get("request_id") != request_id:
        raise ValueError("The reviewed request is no longer the device’s current collection request")
    asset = completed_asset(release_for(repo, device, request), device, request)
    if not asset:
        raise ValueError("The device has no completed log to publish")
    return {key: asset[key] for key in ("id", "digest", "size")}


def download_log(repo, approved, output):
    asset_id = approved["id"]
    if type(asset_id) is not int or asset_id <= 0 or not 0 < approved["size"] <= 5242880:
        raise ValueError("Invalid approved asset")
    # Payloads go directly to the artifact. Never write them to git or the action log.
    with output.open("wb") as handle:
        subprocess.run(
            ["gh", "api", f"repos/{repo}/releases/assets/{asset_id}", "-H", "Accept: application/octet-stream"],
            stdout=handle, check=True,
        )
    contents = output.read_bytes()
    if len(contents) != approved["size"] or f"sha256:{sha256(contents).hexdigest()}" != approved["digest"]:
        raise ValueError("Downloaded log does not match the approved asset")


def build(repo, devices, *, publish="", request="", remove="", has_token=False):
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if not has_token and state:
        raise RuntimeError("Configure the CMTAS_INBOX_TOKEN Actions secret")
    if publish:
        if publish not in devices:
            raise ValueError("Select a registered device")
        state[publish] = selected_log(repo, publish, request)
    if remove:
        state.pop(remove, None)

    downloads = OUTPUT / "logs"
    downloads.mkdir(parents=True, exist_ok=True)
    for old in downloads.glob("*.log"):
        old.unlink()
    rows = []
    for device, registration in devices.items():
        if not DEVICE_ID.fullmatch(device):
            raise ValueError("Invalid public device ID")
        link = '<span class="muted">No log published</span>'
        if device in state:
            filename = f"{device}-cmconsolenvram.log"
            download_log(repo, state[device], downloads / filename)
            link = f'<a href="./logs/{filename}" download>Download log</a>'
        rows.append(
            f"<tr><td><code>{device}</code></td><td>EU4251</td><td>{escape(registration['firmware'])}</td>"
            f"<td>{link}</td></tr>"
        )

    if not rows:
        rows.append('<tr><td colspan="4" class="muted">No devices have registered yet.</td></tr>')
    body = "\n".join(rows)
    (OUTPUT / "index.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>CMTAS</title>
  <link rel="stylesheet" href="./style.css">
</head>
<body>
<main>
  <h1>CMTAS</h1>
  <p>Download available CM console logs.</p>
  <section aria-label="Registered devices">
    <table>
      <caption>Registered devices</caption>
      <thead><tr><th scope="col">Device</th><th scope="col">Model</th><th scope="col">Firmware</th><th scope="col">Log</th></tr></thead>
      <tbody>{body}</tbody>
    </table>
  </section>
</main>
</body>
</html>
""", encoding="utf-8")
    copyfile("site/style.css", OUTPUT / "style.css")
    STATE.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
# foxconn- jason 2026/12/10
