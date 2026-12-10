#!/usr/bin/env python3
"""Refresh CMTAS from the shared private debug inbox."""

# foxconn+ jason 2026/12/10
import base64
import json
import os
import re
import subprocess
import uuid

DEVICE_ID = re.compile(r"[a-f0-9]{32}")
INBOX = re.compile(r"[A-Za-z0-9_.-]+/cmtas-debug-inbox")
VERSION = re.compile(r"[A-Za-z0-9_.-]{1,80}")


def api(repo, path="", payload=None, *, method="GET", missing=False):
    route = f"repos/{repo}" + (f"/{path}" if path else "")
    command = ["gh", "api", route, "--method", method, "-H", "Accept: application/vnd.github+json"]
    if payload is not None:
        command += ["--input", "-"]
    if missing:
        command += ["--include"]
    result = subprocess.run(
        command, input=json.dumps(payload) if payload is not None else None, capture_output=True, text=True,
    )
    response = result.stdout
    if missing:
        headers, _, response = response.partition("\n\n")
        status = headers.splitlines()[0].split()[1] if headers else ""
        if status == "404":
            return None
    if result.returncode:
        # The workflow runs in the public CMTAS repo. Report no private payloads.
        raise RuntimeError(f"GitHub inbox API call failed: {method} {path or 'repository'}")
    return json.loads(response)


def read_file(repo, device, name):
    response = api(repo, f"contents/devices/{device}/{name}", missing=True)
    if response is None:
        return None, None
    if response.get("encoding") != "base64" or response.get("size", 0) > 4096:
        raise ValueError("Invalid device metadata")
    return json.loads(base64.b64decode(response["content"])), response["sha"]


def registry(repo):
    metadata = api(repo)
    if metadata.get("private") is not True:
        raise RuntimeError("CMTAS requires a private debug inbox")
    root = api(repo, f"git/trees/{metadata['default_branch']}")
    directory = next((item for item in root["tree"] if item["type"] == "tree" and item["path"] == "devices"), None)
    if directory is None:
        return {}
    tree = api(repo, f"git/trees/{directory['sha']}")
    if tree.get("truncated"):
        raise RuntimeError("GitHub returned an incomplete CMTAS device list")

    registrations = {}
    for item in tree["tree"]:
        device = item["path"]
        if item["type"] != "tree" or not DEVICE_ID.fullmatch(device):
            continue
        try:
            record, _ = read_file(repo, device, "registration.json")
            if record and record.get("device_id") == device and VERSION.fullmatch(record.get("firmware", "")):
                registrations[device] = {"firmware": record["firmware"]}
        except (ValueError, KeyError, TypeError):
            print(f"Skipped an invalid registration for {device}")
    return registrations


def release_for(repo, device, request):
    if request.get("device_id") != device or not DEVICE_ID.fullmatch(request.get("request_id", "")):
        raise ValueError("Request does not match the device")
    release_id = request["release_id"]
    if type(release_id) is not int or release_id <= 0:
        raise ValueError("Invalid release ID")
    release = api(repo, f"releases/{release_id}")
    if release["tag_name"] != f"cmtas-{request['request_id']}":
        raise ValueError("Release does not match request")
    return release


def completed_asset(release, device, request):
    name = f"{device}-{request['request_id']}-cmconsolenvram.log"
    for asset in release.get("assets", []):
        if asset["name"] == name and asset["state"] == "uploaded":
            if 0 < asset["size"] <= 5242880 and re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or ""):
                return asset
    return None


def request_log(repo, device):
    request, sha = read_file(repo, device, "request.json")
    if request and not completed_asset(release_for(repo, device, request), device, request):
        print(f"Request {request['request_id']} is already pending for {device}")
        return
    request_id = uuid.uuid4().hex
    release = api(repo, "releases", {
        "tag_name": f"cmtas-{request_id}",
        "name": f"CMTAS collection {request_id}",
        "draft": True,
    }, method="POST")
    request = {"device_id": device, "request_id": request_id, "release_id": release["id"]}
    payload = {
        "message": "Request a CM console log",
        "content": base64.b64encode(json.dumps(request).encode()).decode(),
    }
    if sha:
        payload["sha"] = sha
    api(repo, f"contents/devices/{device}/request.json", payload, method="PUT")
    print(f"Created request {request_id} for {device}")


def main():
    from public_site import build

    # foxconn+ jason 2026/12/10
    repo = os.environ.get("CMTAS_INBOX_REPO") or "CMTS261210/cmtas-debug-inbox"
    # foxconn- jason 2026/12/10
    if not INBOX.fullmatch(repo):
        raise ValueError("Invalid CMTAS inbox repository")
    collect = os.environ.get("CMTAS_DEVICE_ID", "").strip()
    publish = os.environ.get("CMTAS_PUBLISH_DEVICE", "").strip()
    request = os.environ.get("CMTAS_PUBLISH_REQUEST", "").strip()
    withdraw = os.environ.get("CMTAS_WITHDRAW_DEVICE", "").strip()
    for value in (collect, publish, request, withdraw):
        if value and not DEVICE_ID.fullmatch(value):
            raise ValueError("Use the 32-character device or request ID")
    if sum(bool(value) for value in (collect, publish, withdraw)) > 1 or bool(publish) != bool(request):
        raise ValueError("Select one action. Publishing requires both the device ID and request ID.")

    has_token = bool(os.environ.get("GH_TOKEN"))
    if not has_token and (collect or publish or withdraw):
        raise RuntimeError("Configure the CMTAS_INBOX_TOKEN Actions secret")
    devices = registry(repo) if has_token else {}
    if collect:
        if collect not in devices:
            raise ValueError("Select a registered modem from the CMTAS website")
        request_log(repo, collect)

    if os.environ.get("CMTAS_BUILD_PAGES") == "true":
        build(repo, devices, publish=publish, request=request, remove=withdraw, has_token=has_token)
    elif publish or withdraw:
        raise RuntimeError("Enable CMTAS_PAGES_ENABLED before managing public downloads")


if __name__ == "__main__":
    main()
# foxconn- jason 2026/12/10
