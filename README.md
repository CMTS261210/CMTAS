<!-- foxconn+ jason 2026/12/10 -->
# CMTAS

Open [CMTAS](https://cmts261210.github.io/CMTAS/) to see registered modems and
download published CM console logs without signing into GitHub.

## Set up a debug session

1. Initialize a private GitHub repository named `cmtas-debug-inbox`. The
   current inbox is `jjlai63-png/cmtas-debug-inbox`. If it changes, set the
   `CMTAS_INBOX_REPO` Actions variable to the new owner/name.
2. Create two short-lived fine-grained GitHub tokens restricted to that private
   inbox with **Contents: Read and write**. Store one as the CMTAS Actions secret
   `CMTAS_INBOX_TOKEN`. Use the other as the common registration credential
   for the modems in this debug session. Keep device credentials off the public
   CMTAS repository.
3. On each modem, provision the following newline-terminated files in the
   root-owned, mode-0700 `/nvram/cmtas` directory. The same repository and
   token can be used on all of the modems. Create the empty `enabled` marker
   last. The agent generates and persists `device-id` itself.

   | File | Contents |
   |---|---|
   | `repository` | `jjlai63-png/cmtas-debug-inbox` |
   | `firmware` | Firmware version to display |
   | `token` | The shared debug credential, mode 0600 |
   | `enabled` | Empty opt-in marker |

   After boot and CM operational, the agent tries IPv6 on `wanbridge`, then
   IPv4 on the same bridge if it cannot register. Set `address-family` to
   `6` or `4` to use only that family. An IPv6-only network needs DNS64/NAT64
   connectivity to both `api.github.com` and `uploads.github.com`.

## Collect and publish a log

1. Copy the modem's device ID from the public website. In **Actions → CMTAS →
   Run workflow**, enter that ID in `device_id` to request a log. A modem with
   an outstanding request will pick it up when it reconnects.
2. In the private inbox, open the draft Release with the request ID printed by
   the workflow. Review the uploaded log. To make that exact log downloadable,
   run CMTAS with `publish_device` and `publish_request`. To remove the link
   and file from the next site deployment, use `withdraw_device`.
3. Visit the public website and click **Download log**. The site discovers new
   devices on its scheduled run. A workflow run without inputs refreshes it
   manually.

The public site uses only the generated device ID, model, firmware and approved
downloads. Registrations, collection requests and unreleased logs stay in
the private inbox. GitHub Pages must use **GitHub Actions** as its source with
`CMTAS_PAGES_ENABLED=true` on the public CMTAS repository. Revoke the shared
credential and disable the agent at the end of the debug session.
<!-- foxconn- jason 2026/12/10 -->
