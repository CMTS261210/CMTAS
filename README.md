<!-- foxconn+ jason 2026/12/10 -->
# CMTAS

Open the [public CMTAS site](https://cmts261210.github.io/CMTAS/) to see registered
modems. Click **Download log** to save the file directly from the modem to your
computer. The site only lists devices and their download addresses.

## Configure device registration

1. Sign in as `CMTS261210` and create the private registry
   `CMTS261210/cmtas-debug-inbox`. Initialize it with a README. The registry
   receives device metadata only.
2. Create two short-lived fine-grained GitHub tokens scoped to that repository.
   Select `CMTS261210` as the resource owner. Give the website token
   **Contents: Read-only** and save it as the `CMTAS_INBOX_TOKEN` secret in the
   public CMTAS repository. Give the modem token **Contents: Read and write**.
3. On a debug modem, use the following files under the root-owned, mode-0700
   `/nvram/cmtas` directory. Create the empty `enabled` marker last. The agent
   generates and saves a device ID automatically.

   | File | Contents |
   |---|---|
   | `repository` | `CMTS261210/cmtas-debug-inbox` |
   | `firmware` | Firmware version to display |
   | `token` | Short-lived modem token, mode 0600 |
   | `download-host` | Lowercase public DNS name pointing to the modem's `wanbridge` address |
   | `download-cert.pem` | Browser-trusted TLS certificate and chain for that DNS name |
   | `download-key.pem` | Matching private key, mode 0600 |
   | `enabled` | Empty opt-in marker |

The modem starts its HTTPS listener after CM operational and a usable WAN
lease. Visitors' browsers must be able to reach that address on TCP 8443.
Keep DNS current if the WAN address changes. If the WAN is IPv6-only,
registration with GitHub can require DNS64/NAT64. Only enable direct download on
debug devices whose CM console log is intended for anonymous access.

GitHub Pages must use **GitHub Actions** with `CMTAS_PAGES_ENABLED=true`.
The scheduled workflow refreshes the directory, or run **Actions → CMTAS →
Run workflow** to refresh it manually. When troubleshooting ends, remove the
modem's `enabled` marker and revoke the modem token.
<!-- foxconn- jason 2026/12/10 -->
