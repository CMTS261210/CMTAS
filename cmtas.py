#!/usr/bin/env python3
"""Use private per-device repositories to exchange CMTAS registrations and logs."""

import base64
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import uuid

ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/cmtas-device-[a-z0-9-]+")
VERSION = re.compile(r"[A-Za-z0-9_.-]{1,80}")
REQUEST_FILE = "request.json"


def api(repo, path, payload=None, *, method="GET", missing=False):
    command = ["gh", "api", f"repos/{repo}/{path}", "--method", method, "-H", "Accept: application/vnd.github+json"]
    if payload is not None:
        command += ["--input", "-"]
    if missing:
        command += ["--include"]
    result = subprocess.run(
        command, input=json.dumps(payload) if payload is not None else None,
        capture_output=True, text=True,
    )
    response = result.stdout
    if missing:
        headers, _, response = response.partition("\n\n")
        status = headers.splitlines()[0].split()[1] if headers else ""
        if status == "404":
            return None
    if result.returncode:
        raise RuntimeError(f"{repo}/{path}: {result.stderr.strip()}")
    return json.loads(response)


def read_file(repo, name):
    response = api(repo, f"contents/{name}", missing=True)
    if response is None:
        return None, None
    if response.get("encoding") != "base64" or response.get("size", 0) > 4096:
        raise ValueError(f"Invalid device metadata in {repo}/{name}")
    return json.loads(base64.b64decode(response["content"])), response["sha"]


def release_for(repo, request):
    release_id = request["release_id"]
    request_id = request["request_id"]
    if not isinstance(release_id, int) or not re.fullmatch(r"[0-9a-f]{32}", request_id):
        raise ValueError("Invalid request")
    release = api(repo, f"releases/{release_id}")
    if release["tag_name"] != f"cmtas-{request_id}":
        raise ValueError("Release does not match request")
    return release


def completed_asset(release, device_id, request):
    name = f"{device_id}-{request['request_id']}-cmconsolenvram.log"
    for asset in release.get("assets", []):
        if asset["name"] == name and asset["state"] == "uploaded":
            if 0 < asset["size"] <= 5242880 and re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
                return asset
    return None


def request_log(repo, device_id):
    request, sha = read_file(repo, REQUEST_FILE)
    if request and not completed_asset(release_for(repo, request), device_id, request):
        print(f"{device_id} already has a pending request")
        return
    request_id = uuid.uuid4().hex
    release = api(repo, "releases", {
        "tag_name": f"cmtas-{request_id}",
        "name": f"CMTAS collection for {device_id}",
        "draft": True,
    }, method="POST")
    request = {"device_id": device_id, "request_id": request_id, "release_id": release["id"]}
    payload = {
        "message": f"Request CM console log for {device_id}",
        "content": base64.b64encode(json.dumps(request).encode()).decode(),
    }
    if sha:
        payload["sha"] = sha
    api(repo, f"contents/{REQUEST_FILE}", payload, method="PUT")


def registration_for(repo, device_id):
    record, _ = read_file(repo, "registration.json")
    if record is None:
        return None
    if record.get("device_id") != device_id or not VERSION.fullmatch(record.get("firmware", "")):
        raise ValueError("Invalid device identity or firmware version")
    address = ipaddress.ip_address(record["ip"])
    if not address.is_global:
        raise ValueError("Registration does not contain a public IP")
    timestamp = record["registered_at"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp):
        raise ValueError("Invalid registration timestamp")
    return record


def dashboard(devices):
    lines = [
        "# CMTAS devices",
        "",
        "To collect a new log, open **Actions → CMTAS → Run workflow** and enter the device ID.",
        "Use the download link below to save a completed log to your computer.",
        "The dashboard refreshes about every 15 minutes. Run the workflow without an ID to refresh it manually.",
        "",
        "| Device ID | Model | Firmware | Public IP | Last registration (UTC) | Latest request |",
        "|---|---|---|---|---|---|",
    ]
    for device_id, repo in sorted(devices.items()):
        try:
            record = registration_for(repo, device_id)
            if record is None:
                continue
            request, _ = read_file(repo, REQUEST_FILE)
            status = "No request"
            if request:
                release = release_for(repo, request)
                asset = completed_asset(release, device_id, request)
                status = "Waiting for modem"
                if asset:
                    if release["draft"]:
                        api(repo, f"releases/{release['id']}", {"draft": False, "prerelease": True}, method="PATCH")
                    status = (
                        f"[Download log](https://github.com/{repo}/releases/download/"
                        f"{release['tag_name']}/{asset['name']}) · Request `{request['request_id']}`"
                    )
            lines.append(
                f"| `{device_id}` | EU4251 | `{record['firmware']}` | `{record['ip']}` | "
                f"{record['registered_at']} | {status} |"
            )
        except (ValueError, RuntimeError, KeyError, TypeError) as error:
            lines.append(f"| `{device_id}` | EU4251 | | | | Refresh failed |")
            print(f"Cannot refresh {device_id}: {error}")
    Path("dashboard.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    devices = json.loads(Path("devices.json").read_text(encoding="utf-8"))
    for device_id, repo in devices.items():
        if not ID.fullmatch(device_id) or not REPO.fullmatch(repo) or not repo.endswith(f"/cmtas-device-{device_id}"):
            raise ValueError("Device ID and repository name must match")
    requested = os.environ.get("CMTAS_DEVICE_ID", "").strip()
    if devices and not os.environ.get("GH_TOKEN"):
        if requested:
            raise RuntimeError("Configure the CMTAS_DEVICE_REPOS_TOKEN Actions secret")
        Path("dashboard.md").write_text(
            "# CMTAS devices\n\nWaiting for the device repository credential.\n",
            encoding="utf-8",
        )
    else:
        if requested:
            if requested not in devices or not registration_for(devices[requested], requested):
                raise ValueError("Select a registered device from the dashboard")
            request_log(devices[requested], requested)
        dashboard(devices)

    if os.environ.get("CMTAS_BUILD_PAGES") == "true":
        # Import only here so both builders can use the same GitHub API helpers.
        from public_site import build

        build(
            devices,
            publish=os.environ.get("CMTAS_PUBLISH_DEVICE", "").strip(),
            request=os.environ.get("CMTAS_PUBLISH_REQUEST", "").strip(),
            remove=os.environ.get("CMTAS_WITHDRAW_DEVICE", "").strip(),
            has_token=bool(os.environ.get("GH_TOKEN")),
        )
    elif any(os.environ.get(key) for key in (
        "CMTAS_PUBLISH_DEVICE", "CMTAS_PUBLISH_REQUEST", "CMTAS_WITHDRAW_DEVICE"
    )):
        raise RuntimeError("Enable CMTAS_PAGES_ENABLED before managing public downloads")


if __name__ == "__main__":
    main()
