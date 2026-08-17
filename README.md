# Meraki Config Tool

A macOS PySide6 desktop application for managing Cisco Meraki MX networks.

Core features: compare VPN exclusion rules across networks, copy rules and Group
Policies to multiple networks, deploy Local Breakout changes, and create new
networks from a template.

The application does not modify uplink selection, SD-WAN internet policies, load
balancing, or other MX settings unless you explicitly use the New Network wizard.

## Safety model

- The API key is loaded from `.env` at startup; it is never displayed or logged.
- Deployment is disabled until a successful dry run has been reviewed.
- Each network is compared independently.
- Existing rules are preserved in the default `merge` mode.
- Identical rules are skipped.
- The live configuration is read again before every deployment.
- A changed live fingerprint blocks deployment and requires a new dry run.
- The update sends `custom`, `majorApplications`, and (when enabled) `applications`
  via a direct HTTP PUT — the Meraki SDK silently drops `applications` so we bypass
  it for that array only.
- Networks deploy independently; one API failure does not stop later networks.

## Group Policy copy

The **Group Policies** wizard (sidebar → 🗂 Group Policies) lets you:

1. Select a source network and load its group policies.
2. Check the policies you want to copy.
3. Select one or more destination networks.
4. Review the preview — each policy is shown as `[NEW]` (will be created) or
   `[EXISTS]` (already present on the destination, will be skipped).
5. Type `CONFIRM` and click Deploy.
6. Review results: `ADDED` and `ALREADY EXISTED` sections per network.
   Export to CSV or Excel.

Identity is matched by policy name (case-insensitive). Existing policies are
never overwritten. The `groupPolicyId` is stripped before creation — Meraki
assigns its own ID per network.

## Official API operations

Read:

```text
GET /organizations/{organizationId}/appliance/trafficShaping/vpnExclusions/byNetwork
```

SDK:

```python
dashboard.appliance.getOrganizationApplianceTrafficShapingVpnExclusionsByNetwork(...)
```

Update:

```text
PUT /networks/{networkId}/appliance/trafficShaping/vpnExclusions
```

SDK:

```python
dashboard.appliance.updateNetworkApplianceTrafficShapingVpnExclusions(...)
```

The stable update schema documents `custom` and `majorApplications`. NBAR
`applications`, rule protocol, and rule source are currently exposed by Cisco's
early-access schema. Set `MERAKI_ENABLE_EARLY_ACCESS=false` if your organization
does not have that capability. The program refuses to silently omit imported NBAR
rules when early access is disabled.

Official documentation:

- https://developer.cisco.com/meraki/api-v1/get-organization-appliance-traffic-shaping-vpn-exclusions-by-network/
- https://developer.cisco.com/meraki/api-v1/update-network-appliance-traffic-shaping-vpn-exclusions/
- https://github.com/meraki/dashboard-api-python

Required OAuth permissions are `sdwan:config:read` and `sdwan:config:write`.
For API-key authentication, the Dashboard administrator needs access to each
selected organization and write access to the target networks.

## macOS and VS Code installation

Use Python 3.11 or newer (3.12 is recommended).

```bash
cd meraki_vpn_exclusion_manager
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt
cp .env.example .env
```

Open `.env` and set:

```text
MERAKI_DASHBOARD_API_KEY=your_actual_api_key
```

In VS Code:

1. Open the `meraki_vpn_exclusion_manager` folder.
2. Press `Command+Shift+P`.
3. Select **Python: Select Interpreter**.
4. Choose `.venv/bin/python`.
5. Press **F5**, or run `python main_v1.py` in the integrated terminal.

The included `.vscode` settings select the local virtual environment and enable
pytest. They also inject `.env` into newly opened VS Code terminals.

## Running

```bash
source .venv/bin/activate
python main_v1.py
```

Then:

1. Verify the connection page lists available organizations.
2. Open Networks, choose an organization, and click **Load networks**.
3. Select exactly one non-production MX network.
4. Retrieve its current rules.
5. Import `samples/sample_vpn_exclusions.csv` or JSON.
6. Run the dry run.
7. Review both the human-readable changes and raw payload.
8. Do not deploy until the preview matches your intended configuration.

The application intentionally does not retrieve networks at startup or when the
organization field changes. It waits for **Load networks**, preventing accidental
requests against the wrong organization and reducing API usage.

Use `merge` mode for the first test. `replace` removes any existing VPN exclusion
rule not present in the import.

## Supported imports

The file picker accepts:

- `.csv`
- `.json`
- `.txt` containing JSON
- `.xlsx`

### Canonical CSV/XLSX columns

```text
organizationId
organizationName
networkId
networkName
ruleOrder
ruleType
categoryOrder
protocol
destination
port
source
id
name
action
```

Supported `ruleType` values:

```text
customLayer3
dns
majorApplication
application
```

`action` is `upsert` (default) or `remove`. Application and major-application
rows require the exact Meraki application `id`. Do not substitute a name for an
ID. `source` may be `any`/blank for a global rule; the parser also understands
structured JSON source values.

### JSON structure

```json
{
  "exportMetadata": {
    "organizationId": "947101",
    "organizationName": "My Organization",
    "networkId": "L_123456789012345678",
    "networkName": "Site-01"
  },
  "mode": "merge",
  "localInternetBreakout": {
    "custom": [
      {
        "protocol": "dns",
        "destination": "meraki.com",
        "port": "any"
      }
    ],
    "majorApplications": [
      {
        "id": "meraki:vpnExclusion/application/2",
        "name": "Office 365 Sharepoint"
      }
    ],
    "applications": [
      {
        "id": "meraki:layer7/application/1208",
        "name": "Microsoft Teams",
        "protocol": "any"
      }
    ]
  }
}
```

The parser also accepts a top-level `rules` array with `category`, `protocol`,
`destination`, `port`, `applicationId`, `name`, `source`, `order`, and `action`.

## Normalization and duplicates

Comparison normalizes:

- protocol casing;
- IP addresses and CIDR networks;
- DNS hostname casing and trailing dots;
- `0`, `*`, and blank ports to `any`;
- numeric ports and ranges;
- application IDs;
- source CIDR, port, and VLAN values.

An identical normalized fingerprint is unchanged/skipped. A duplicate within the
import blocks deployment. In merge mode, new rules are appended while unrelated
existing rules remain. In replace mode, the imported collection is the full
desired collection.

## Dry run and deployment

Dry run:

1. Reads the latest rules for every selected network.
2. Normalizes and validates all rules.
3. Classifies new, unchanged, duplicate, invalid, and removed rules.
4. Builds the complete ordered payload without sending it.
5. Stores a SHA-256 fingerprint of the live rule collection.

Deployment:

1. Requires the review checkbox and a confirmation dialog.
2. Re-reads the network.
3. Stops that network if the fingerprint changed.
4. Sends the complete final arrays.
5. Continues to the next selected network after a failure.

The Dashboard API replaces submitted arrays; it does not expose individual
create/update/delete operations for these rules.

## Retry behavior

The client retries connection timeouts, connection errors, HTTP 429, and HTTP
5xx responses. It respects `Retry-After`; otherwise it uses exponential backoff
with jitter. HTTP 400, 401, 403, and other permanent errors are not retried.

Configure in `.env`:

```text
MERAKI_MAX_RETRIES=4
MERAKI_RETRY_BASE_SECONDS=1.0
```

Every failed attempt is written to `logs/vpn_exclusion_manager.jsonl`.

## Logging and credentials

Logs are JSON Lines records with timestamp, action, organization/network context,
status, error, and retry count. Values whose field name contains `key` are
filtered from structured context. The `.env` file and logs are excluded by
`.gitignore`.

## Tests

```bash
pytest
pytest --cov
```

Tests cover CSV, JSON, text JSON, invalid imports, normalization, validation,
duplicates, merge/replace comparison, dry run, drift blocking, retry behavior,
summary export, and mocked workflow behavior. Tests never contact Meraki.

## Troubleshooting

**Missing API key**  
Confirm `.env` is beside `main.py`, contains the variable name exactly, and VS
Code is opened at the project root.

**401 or 403**  
Regenerate/verify the API key and confirm the administrator has permission for
the organization and target network.

**No networks shown**  
Only networks with the `appliance` product type, or combined networks containing
an MX appliance, are listed.

**`applications` is rejected**  
NBAR exclusions use an early-access schema. Enable the feature for the
organization, upgrade the `meraki` package, or disable
`MERAKI_ENABLE_EARLY_ACCESS` and deploy only stable-schema rule categories.

**PySide6 does not open**  
Confirm VS Code selected `.venv/bin/python`, reactivate the environment, and run
`python -c "import PySide6; print(PySide6.__version__)"`.

**macOS blocks Python**  
Use a current signed Python from python.org or Homebrew, then recreate `.venv`.

## Project structure

```text
config/          Environment settings (.env loader)
gui/             PySide6 windows, panels, dialogs and background workers
meraki_client/   SDK wrapper, retry policy, direct HTTP PUT for NBAR rules
rules/           Models, normalization, parsing, and comparison engine
services/
  copy_service.py           VPN exclusion copy logic
  group_policy_service.py   Group Policy compare & copy logic
  compare_service.py        Cross-network diff report
  network_service.py        Network creation and config cloning
  workflow.py               Dry-run and deployment workflow
reporting/       Structured JSON logging and summary export
samples/         CSV, JSON, and XLSX import examples
tests/           Mocked unit tests (never contact Meraki)
main_v1.py       Active entry point (sidebar UI, all features)
main.py          Original tab-based entry point (prototype)
```
