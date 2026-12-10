"""Build the public Pages artifact from the private CMTAS registry."""

from hashlib import sha256
from html import escape
import json
from pathlib import Path
from shutil import copyfile
import subprocess
from uuid import uuid4

from cmtas import completed_asset, read_file, registration_for, release_for

STATE = Path("public-site-state.json")
OUTPUT = Path("_site")


def selected_log(repo, device, request_id):
    request, _ = read_file(repo, "request.json")
    if not request or request.get("device_id") != device or request.get("request_id") != request_id:
        raise ValueError("The reviewed request is no longer the device’s current collection request")
    asset = completed_asset(release_for(repo, request), device, request)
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


def build(devices, *, publish="", request="", remove="", has_token=False):
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    if publish and remove:
        raise ValueError("Specify either Publish or Withdraw")
    if bool(publish) != bool(request):
        raise ValueError("Publishing requires both the device ID and the reviewed request ID")
    if devices and not has_token and (publish or remove or state):
        raise RuntimeError("Configure the CMTAS device repository credential")

    registered = {}
    if has_token:
        for device, repo in sorted(devices.items()):
            try:
                registration = registration_for(repo, device)
            except (ValueError, KeyError, TypeError):
                print(f"Invalid registration for {device}")
                continue
            if registration:
                registered[device] = registration
                state.setdefault(device, {"public_id": uuid4().hex})

    if publish:
        if publish not in registered:
            raise ValueError("Select a registered device")
        state[publish]["asset"] = selected_log(devices[publish], publish, request)
    if remove:
        if remove not in state:
            raise ValueError("The device is not on the public site")
        state[remove].pop("asset", None)

    downloads = OUTPUT / "logs"
    downloads.mkdir(parents=True, exist_ok=True)
    for old in downloads.glob("*.log"):
        old.unlink()
    rows = []
    for device, registration in registered.items():
        entry = state[device]
        public_id = str(entry["public_id"])
        if len(public_id) != 32 or any(value not in "0123456789abcdef" for value in public_id):
            raise ValueError("Invalid public device ID")
        label = f"Modem {public_id[:12]}"
        link = '<span class="muted">No log published</span>'
        if "asset" in entry:
            filename = f"{public_id}-cmconsolenvram.log"
            download_log(devices[device], entry["asset"], downloads / filename)
            link = f'<a href="./logs/{filename}" download="{label.replace(" ", "-")}-cm-console.log">Download log</a>'
        rows.append(
            f"<tr><td>{label}</td><td>EU4251</td><td>{escape(registration['firmware'])}</td>"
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
