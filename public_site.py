"""Build the public Pages artifact from the private CMTAS registry."""

# foxconn+ jason 2026/12/10

from html import escape
from pathlib import Path
from shutil import copyfile, rmtree

from cmtas import DEVICE_ID, HOSTNAME

OUTPUT = Path("_site")


def build(devices):
    # A fresh output directory excludes artifacts from older site versions.
    if OUTPUT.exists():
        rmtree(OUTPUT)
    OUTPUT.mkdir()
    rows = []
    for device, registration in devices.items():
        if not DEVICE_ID.fullmatch(device):
            raise ValueError("Invalid public device ID")
        hostname = registration["download_host"]
        link = '<span class="muted">Download unavailable</span>'
        if hostname and HOSTNAME.fullmatch(hostname):
            link = f'<a href="https://{hostname}:8443/cmconsolenvram.log">Download log</a>'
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
  <p>Download CM console logs directly from registered modems.</p>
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
# foxconn- jason 2026/12/10
