#!/usr/bin/env python3
"""Refresh CMTAS from the private device registry."""

# foxconn+ jason 2026/12/10
import base64
import json
import os
import re
import subprocess

DEVICE_ID = re.compile(r"[a-f0-9]{32}")
INBOX = re.compile(r"[A-Za-z0-9_.-]+/cmtas-debug-inbox")
# foxconn+ jason 2026/12/10
HOSTNAME = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
# foxconn- jason 2026/12/10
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
                # foxconn+ jason 2026/12/10
                hostname = record.get("download_host")
                if not isinstance(hostname, str) or len(hostname) > 253 or not HOSTNAME.fullmatch(hostname):
                    hostname = ""
                registrations[device] = {"firmware": record["firmware"], "download_host": hostname}
                # foxconn- jason 2026/12/10
        except (ValueError, KeyError, TypeError):
            print(f"Skipped an invalid registration for {device}")
    return registrations


# foxconn+ jason 2026/12/10
def main():
    from public_site import build

    repo = os.environ.get("CMTAS_INBOX_REPO") or "CMTS261210/cmtas-debug-inbox"
    if not INBOX.fullmatch(repo):
        raise ValueError("Invalid CMTAS device registry")
    if os.environ.get("CMTAS_BUILD_PAGES") == "true":
        devices = registry(repo) if os.environ.get("GH_TOKEN") else {}
        build(devices)


if __name__ == "__main__":
    main()
# foxconn- jason 2026/12/10
