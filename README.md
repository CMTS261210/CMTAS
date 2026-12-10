# CMTAS

Open the [device dashboard](dashboard.md) to see registered modems. To collect a
log, open **Actions → CMTAS → Run workflow** and enter the device ID. Leave the
ID blank to refresh the dashboard immediately. Once the dashboard shows **Download log**,
use your browser to save the file to your computer.

## Provisioning

1. Keep this repository and all device repositories private. Create an initialized
   private repository named `cmtas-device-<id>` for each modem. Add its owner/name
   to `devices.json`. Use the modem's lowercase CM MAC without colons for the ID.
2. Set the hub's Actions secret `CMTAS_DEVICE_REPOS_TOKEN` to an expiring
   fine-grained token scoped to the device repositories with **Contents: Read and
   write**. Grant operators access to the hub and the device repos they handle.
   The hub's default branch must allow its workflow to push dashboard updates.
3. Give each modem a different expiring fine-grained token with **Contents:
   Read and write** for its own device repository only. Provision these four
   newline-terminated files under root-owned mode-0700 `/nvram/cmtas` over the
   device's authorized management path:

   | File | Contents |
   |---|---|
   | `repository` | `OWNER/cmtas-device-<id>` |
   | `firmware` | Firmware version to display |
   | `token` | Device token, mode 0600 |
   | `enabled` | Empty opt-in marker, create last |

   The agent starts at boot. It tries DHCPv6/RA on `wanbridge` first and
   tries DHCPv4 on the same bridge if registration cannot reach GitHub.
   Set `address-family` to `6` or `4` to use only that family. On an
   IPv6-only site, the WAN DNS and route must provide DNS64/NAT64 to
   both `api.github.com` and `uploads.github.com`.
4. End the debug session by disabling the device config, rolling back the debug
   image as appropriate, and revoking the device token. Remove debug files from
   GitHub according to the applicable log retention requirements.

Device repositories hold registration and request metadata in JSON. Logs are
private Release attachments. A pending request remains available through reboot
until the modem returns its log. GitHub Actions refreshes registration and
collection status on the dashboard about every 15 minutes and publishes verified
attachments for download.

## Public visitor site

On the CMTAS repository, an owner enables **Settings → Pages → GitHub Actions**
and creates an Actions repository variable named `CMTAS_PAGES_ENABLED` with the
value `true`. The account needs a GitHub plan that supports public Pages from a
private repository. Run **Actions → CMTAS → Run workflow** without inputs to
deploy the site. Visitors use the Pages URL and can browse and download without
signing in.

The site assigns each modem a public label. It omits WAN addresses, MACs,
and private repository links. Review a completed log in the private dashboard
before publication. Run CMTAS with `publish_device` and the corresponding
`publish_request` value to place that exact log on the public website. Use
`withdraw_device` to remove a log from subsequent site deployments. Anyone
who can open the site can download a published log.
