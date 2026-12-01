#!/usr/bin/env python3
"""Generate Autofill Guard policy templates.

Usage:  python3 tools/gen_policy_templates.py               # every channel below
        python3 tools/gen_policy_templates.py <id> [dir]    # one custom ID (e.g. an Edge Add-ons copy)

Each distribution channel has its own extension ID, so it gets its own set of templates:
  - GitHub releases (self-signed CRX): ID from the "key" in extension/manifest.json  -> policy/
  - Chrome Web Store: ID assigned by the store (AFG_CWS_ID)                         -> policy/chrome-web-store/

Writes ADMX/ADML (Chrome + Edge), example .reg files, Linux JSON and macOS .mobileconfig
profiles. Output is deterministic so CI can check that committed templates are current.
"""
import base64
import hashlib
import json
import plistlib
import os
import re
import sys
import uuid
from xml.sax.saxutils import escape

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def id_from_manifest():
    manifest = json.load(open(os.path.join(ROOT, "extension", "manifest.json")))
    if "key" not in manifest:
        sys.exit("manifest.json has no \"key\"; pass the extension ID explicitly.")
    digest = hashlib.sha256(base64.b64decode(manifest["key"])).hexdigest()[:32]
    return "".join(chr(ord("a") + int(c, 16)) for c in digest)


POLICY_ROOT = os.path.join(ROOT, "policy")
GITHUB_REPO = os.environ.get("AFG_GITHUB_REPO", "badamsz/autofill-guard")
# "latest" always resolves to the newest release's updates.xml, so new releases roll out automatically.
GITHUB_UPDATE_URL = f"https://github.com/{GITHUB_REPO}/releases/latest/download/updates.xml"
CWS_ID = os.environ.get("AFG_CWS_ID", "jbkofjdkbgcjgcbehbdpjpnifgcmifpa")
CWS_UPDATE_URL = "https://clients2.google.com/service/update2/crx"

CHANNELS = [
    {
        "key": "github",
        "id": None,  # filled from the manifest key below
        "out": POLICY_ROOT,
        "update_url": GITHUB_UPDATE_URL,
        "title": "GitHub releases",
        "admx": "AutofillGuard",
        "prefix": "autofillguard",
        "label": "",
        "off_store": True,
        # Force-install tested per browser/platform (the extension appeared as EXTERNAL_POLICY_DOWNLOAD).
        "install_tested": {"chrome": {"linux"}, "vivaldi": {"windows", "macos", "linux"}},
    },
    {
        "key": "chrome-web-store",
        "id": CWS_ID,
        "out": os.path.join(POLICY_ROOT, "chrome-web-store"),
        "update_url": CWS_UPDATE_URL,
        "title": "the Chrome Web Store",
        "admx": "AutofillGuardCWS",
        "prefix": "autofillguardcws",
        "label": " (Chrome Web Store)",
        "off_store": False,
        "install_tested": {"chrome": {"linux"}},
    },
]

if len(sys.argv) > 1 and sys.argv[1] != "-":
    # Custom single ID (legacy usage): GitHub-style templates for that ID.
    CHANNELS = [dict(CHANNELS[0], key="custom", id=sys.argv[1],
                     out=sys.argv[2] if len(sys.argv) > 2 else POLICY_ROOT)]

# Set per channel by the generation loop at the end; the template functions read these.
CHANNEL = CHANNELS[0]
EXT_ID = OUT = UPDATE_URL = None

BROWSERS = {
    "chrome": {
        "name": "Google Chrome",
        "reg": r"Software\Policies\Google\Chrome",
        "mac_domain": "com.google.Chrome",
        "linux_dir": "/etc/opt/chrome/policies/managed",
        "toolbar": {"toolbar_pin": "force_pinned"},
    },
    "edge": {
        "name": "Microsoft Edge",
        "reg": r"Software\Policies\Microsoft\Edge",
        "mac_domain": "com.microsoft.Edge",
        "linux_dir": "/etc/opt/edge/policies/managed",
        "toolbar": {"toolbar_state": "force_shown"},
    },
    "vivaldi": {
        "name": "Vivaldi",
        "reg": r"Software\Policies\Vivaldi",
        "mac_domain": "com.vivaldi.Vivaldi",
        "linux_dir": "/etc/vivaldi/policies/managed",
        # Vivaldi doesn't document these locations; confirmed on Windows, macOS and Linux
        # (vivaldi://policy shows the values as Mandatory/OK), including the force-install policies.
        "tested": {"windows", "macos", "linux"},
        "toolbar": {},
    },
}


UNTESTED_NOTE = """- **untested**: follows the browser's naming but hasn't been confirmed. Before deploying, set a test value
  and check that it appears on the browser's policy page (for example `vivaldi://policy`).
"""


def any_untested():
    return any(info.get("untested") or info.get("install_untested") for info in BROWSERS.values())


def untested(browser, platform):
    return platform in BROWSERS[browser].get("untested", set())

SCHEMA = json.load(open(os.path.join(ROOT, "extension", "schema.json")))["properties"]
LISTS = [k for k, v in SCHEMA.items() if v["type"] == "array"]
BOOLS = [k for k, v in SCHEMA.items() if v["type"] == "boolean"]

EXAMPLE = {
    "MandatorySites": ["examplebank.com", "=hr.example.com"],
    "RecommendedSites": ["example-vendor.com"],
    "AllowUserSites": True,
    "AllowDisablingRecommended": True,
    "BlockAutocomplete": True,
    "BlockAutofill": True,
    "BlockPasswords": False,
}


def ensure(path):
    os.makedirs(path, exist_ok=True)
    return path


def write(path, text, encoding="utf-8"):
    with open(path, "w", encoding=encoding, newline="\r\n" if path.endswith((".reg", ".admx", ".adml")) else "\n") as f:
        f.write(text)


def policy_key(browser):
    return BROWSERS[browser]["reg"] + rf"\3rdparty\extensions\{EXT_ID}\policy"


# ---------------------------------------------------------------- ADMX / ADML

def admx():
    cats, pols = [], []
    for b, info in BROWSERS.items():
        cat = f"AutofillGuard_{b}"
        cats.append(f'    <category name="{cat}" displayName="$(string.{cat})"/>')
        key = policy_key(b)
        for name in LISTS:
            pid = f"{b}_{name}"
            pols.append(f'''    <policy name="{pid}" class="Machine" displayName="$(string.{name})" explainText="$(string.{name}_Explain)" presentation="$(presentation.{pid})" key="{key}">
      <parentCategory ref="{cat}"/>
      <supportedOn ref="SUPPORTED_AFG"/>
      <elements>
        <list id="{name}_List" key="{key}\\{name}" valuePrefix=""/>
      </elements>
    </policy>''')
        for name in BOOLS:
            pid = f"{b}_{name}"
            pols.append(f'''    <policy name="{pid}" class="Machine" displayName="$(string.{name})" explainText="$(string.{name}_Explain)" key="{key}" valueName="{name}">
      <parentCategory ref="{cat}"/>
      <supportedOn ref="SUPPORTED_AFG"/>
      <enabledValue><decimal value="1"/></enabledValue>
      <disabledValue><decimal value="0"/></disabledValue>
    </policy>''')
    return f'''<?xml version="1.0" encoding="utf-8"?>
<policyDefinitions xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" revision="1.0" schemaVersion="1.0" xmlns="http://schemas.microsoft.com/GroupPolicy/2006/07/PolicyDefinitions">
  <policyNamespaces>
    <target prefix="{CHANNEL['prefix']}" namespace="AutofillGuard.Policies.{EXT_ID}"/>
  </policyNamespaces>
  <resources minRequiredRevision="1.0"/>
  <supportedOn>
    <definitions>
      <definition name="SUPPORTED_AFG" displayName="$(string.SUPPORTED_AFG)"/>
    </definitions>
  </supportedOn>
  <categories>
    <category name="AutofillGuard" displayName="$(string.AutofillGuard)"/>
{chr(10).join(c.replace("/>", '><parentCategory ref="AutofillGuard"/></category>') for c in cats)}
  </categories>
  <policies>
{chr(10).join(pols)}
  </policies>
</policyDefinitions>
'''


def adml():
    strings = {
        "AutofillGuard": "Autofill Guard extension" + CHANNEL["label"],
        "SUPPORTED_AFG": f"Autofill Guard extension ({EXT_ID}) on Chromium-based browsers",
    }
    for b, info in BROWSERS.items():
        strings[f"AutofillGuard_{b}"] = info["name"] + (" (untested on Windows)" if untested(b, "windows") else "")
    fmt = (
        "\n\nEntry formats:\n"
        "  example.com            example.com and all subdomains\n"
        "  =login.example.com     that exact host only\n"
        "  https://example.com    https only (http:// likewise)\n"
        "  10.0.0.5 / intranet    IPs and single-label names match exactly\n"
        "Ports and paths are ignored."
    )
    for name, spec in SCHEMA.items():
        strings[name] = spec["title"]
        strings[f"{name}_Explain"] = spec["description"] + (fmt if spec["type"] == "array" else "") + \
            f"\n\nExtension ID: {EXT_ID}"
    pres = []
    for b in BROWSERS:
        for name in LISTS:
            pres.append(f'''      <presentation id="{b}_{name}">
        <listBox refId="{name}_List">Sites:</listBox>
      </presentation>''')
    s = "\n".join(f'      <string id="{k}">{escape(v)}</string>' for k, v in strings.items())
    return f'''<?xml version="1.0" encoding="utf-8"?>
<policyDefinitionResources xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" revision="1.0" schemaVersion="1.0" xmlns="http://schemas.microsoft.com/GroupPolicy/2006/07/PolicyDefinitions">
  <displayName>Autofill Guard</displayName>
  <description>Policies for the Autofill Guard browser extension</description>
  <resources>
    <stringTable>
{s}
    </stringTable>
    <presentationTable>
{chr(10).join(pres)}
    </presentationTable>
  </resources>
</policyDefinitionResources>
'''


# ---------------------------------------------------------------- .reg

def reg(browser):
    key = "HKEY_LOCAL_MACHINE\\" + policy_key(browser)
    lines = ["Windows Registry Editor Version 5.00", "",
             f"; Autofill Guard policy for {BROWSERS[browser]['name']} (example values - edit before use)"]
    if untested(browser, "windows"):
        lines.append(f"; UNTESTED: this registry location has not been verified for {BROWSERS[browser]['name']}; "
                     "confirm the values appear on its policy page before deploying")
    lines += [f"[-{key}]", "", f"[{key}]"]
    for name in BOOLS:
        if name in EXAMPLE:
            lines.append(f'"{name}"=dword:{int(EXAMPLE[name]):08x}')
    for name in LISTS:
        lines += ["", f"[{key}\\{name}]"]
        for i, v in enumerate(EXAMPLE[name], 1):
            lines.append(f'"{i}"="{v}"')
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- Linux

def linux(browser):
    return json.dumps({"3rdparty": {"extensions": {EXT_ID: EXAMPLE}}}, indent=2) + "\n"


# ---------------------------------------------------------------- macOS

def plist_value(v, indent):
    pad = "\t" * indent
    if isinstance(v, bool):
        return f"{pad}<{'true' if v else 'false'}/>"
    if isinstance(v, str):
        return f"{pad}<string>{escape(v)}</string>"
    if isinstance(v, list):
        return f"{pad}<array>\n" + "\n".join(plist_value(x, indent + 1) for x in v) + f"\n{pad}</array>"
    if isinstance(v, dict):
        body = "\n".join(f"{pad}\t<key>{escape(k)}</key>\n{plist_value(x, indent + 1)}" for k, x in v.items())
        return f"{pad}<dict>\n{body}\n{pad}</dict>"
    raise TypeError(v)


def mobileconfig(browser):
    info = BROWSERS[browser]
    domain = f"{info['mac_domain']}.extensions.{EXT_ID}"
    inner = {
        "PayloadType": domain,
        "PayloadVersion": 1,
        "PayloadIdentifier": f"autofillguard.{browser}.{EXT_ID}",
        "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_URL, f"afg-inner-{browser}-{EXT_ID}")).upper(),
        "PayloadDisplayName": f"Autofill Guard ({info['name']})",
        **EXAMPLE,
    }
    outer = {
        "PayloadContent": [inner],
        "PayloadDisplayName": f"Autofill Guard policy ({info['name']})",
        "PayloadIdentifier": f"autofillguard.profile.{browser}",
        "PayloadType": "Configuration",
        "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_URL, f"afg-outer-{browser}-{EXT_ID}")).upper(),
        "PayloadVersion": 1,
        "PayloadScope": "System",
    }

    def fix_ints(s):  # PayloadVersion must be <integer>
        return re.sub(r"<key>PayloadVersion</key>\n(\t*)<string>1</string>", r"<key>PayloadVersion</key>\n\1<integer>1</integer>", s)

    outer_s = plist_value({k: (str(v) if isinstance(v, int) and not isinstance(v, bool) else v) for k, v in outer.items()
                           if k != "PayloadContent"}, 0)
    inner_s = plist_value({k: (str(v) if isinstance(v, int) and not isinstance(v, bool) else v) for k, v in inner.items()}, 2)
    body = outer_s.replace("<dict>\n", "<dict>\n\t<key>PayloadContent</key>\n\t<array>\n" + inner_s + "\n\t</array>\n", 1)
    return fix_ints('<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    f'<plist version="1.0">\n{body}\n</plist>\n')


# ---------------------------------------------------------------- force-install

def install_settings(browser):
    """ExtensionSettings value that force-installs this channel's copy of the extension."""
    entry = {"installation_mode": "force_installed", "update_url": UPDATE_URL}
    entry.update(BROWSERS[browser]["toolbar"])
    return {EXT_ID: entry}


def install_reg(browser):
    info = BROWSERS[browser]
    value = json.dumps(install_settings(browser), separators=(",", ":"))
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    lines = [
        "Windows Registry Editor Version 5.00", "",
        f"; Force-install Autofill Guard in {info['name']} from {CHANNEL['title']} ({UPDATE_URL})",
        "; WARNING: ExtensionSettings is a single value for ALL extensions. If you already set it,",
        "; merge this extension's entry into your existing JSON instead of importing this file.",
    ]
    if CHANNEL["off_store"]:
        lines.append("; Off-store force-installs only apply on domain-joined or management-enrolled devices.")
    if install_untested(browser, "windows"):
        lines.append(f"; UNTESTED for {info['name']}: confirm on its policy page before deploying.")
    lines += ["", f"[HKEY_LOCAL_MACHINE\\{info['reg']}]", f'"ExtensionSettings"="{escaped}"']
    return "\n".join(lines) + "\n"


def install_linux(browser):
    return json.dumps({"ExtensionSettings": install_settings(browser)}, indent=2) + "\n"


def install_mobileconfig(browser):
    info = BROWSERS[browser]
    payload = {
        "PayloadType": info["mac_domain"],
        "PayloadVersion": 1,
        "PayloadIdentifier": f"autofillguard.install.{browser}",
        "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_URL, f"afg-install-inner-{browser}-{EXT_ID}")).upper(),
        "PayloadDisplayName": f"Force-install Autofill Guard ({info['name']})",
        "ExtensionSettings": install_settings(browser),
    }
    profile = {
        "PayloadContent": [payload],
        "PayloadDisplayName": f"Autofill Guard install ({info['name']})",
        "PayloadDescription": f"Force-installs Autofill Guard from {UPDATE_URL}. Replaces any ExtensionSettings set by other profiles for {info['name']}; merge if you already use it.",
        "PayloadIdentifier": f"autofillguard.install.profile.{browser}",
        "PayloadType": "Configuration",
        "PayloadUUID": str(uuid.uuid5(uuid.NAMESPACE_URL, f"afg-install-outer-{browser}-{EXT_ID}")).upper(),
        "PayloadVersion": 1,
        "PayloadScope": "System",
    }
    return plistlib.dumps(profile, sort_keys=True).decode()


def install_untested(browser, platform):
    return platform in BROWSERS[browser].get("install_untested", set())


def install_tested(browser, platform):
    return platform in CHANNEL["install_tested"].get(browser, set())


# ---------------------------------------------------------------- write

def write_channel():
    win = ensure(os.path.join(OUT, "windows"))
    write(os.path.join(win, f"{CHANNEL['admx']}.admx"), admx())
    write(os.path.join(ensure(os.path.join(win, "en-US")), f"{CHANNEL['admx']}.adml"), adml())
    for b in BROWSERS:
        write_browser(b)
    write(os.path.join(OUT, "README.md"), overview())


def write_browser(b):
    win = os.path.join(OUT, "windows")
    write(os.path.join(win, f"example-{b}.reg"), reg(b))
    write(os.path.join(ensure(os.path.join(OUT, "linux")), f"autofill-guard-{b}.json"), linux(b))
    write(os.path.join(ensure(os.path.join(OUT, "macos")), f"AutofillGuard-{b}.mobileconfig"), mobileconfig(b))
    inst = os.path.join(OUT, "install")
    write(os.path.join(ensure(os.path.join(inst, "windows")), f"force-install-{b}.reg"), install_reg(b))
    write(os.path.join(ensure(os.path.join(inst, "linux")), f"force-install-{b}.json"), install_linux(b))
    write(os.path.join(ensure(os.path.join(inst, "macos")), f"ForceInstall-{b}.mobileconfig"), install_mobileconfig(b))


def install_rows():
    def st(b, platform):
        if install_untested(b, platform):
            return "untested"
        return "tested" if install_tested(b, platform) else "documented"
    return [f"| {info['name']} | `install/windows/force-install-{b}.reg` ({st(b, 'windows')}) | "
            f"`install/macos/ForceInstall-{b}.mobileconfig` ({st(b, 'macos')}) | "
            f"`install/linux/force-install-{b}.json` ({st(b, 'linux')}) |" for b, info in BROWSERS.items()]


CWS_LISTING = f"https://chromewebstore.google.com/detail/autofill-guard/{CWS_ID}"


def channel_intro():
    if CHANNEL["key"] == "github":
        return (f"These templates are for the copy installed from GitHub releases. Templates for the Chrome Web\n"
                f"Store copy (`{CWS_ID}`) are in [`chrome-web-store/`](chrome-web-store/). Deploy one copy per\n"
                f"browser, not both: each has its own ID, so both would run.")
    if CHANNEL["key"] == "chrome-web-store":
        return (f"These templates are for the copy installed from the [Chrome Web Store]({CWS_LISTING}). Templates\n"
                f"for the GitHub releases copy are in the [parent folder](../). Deploy one copy per browser, not\n"
                f"both: each has its own ID, so both would run.")
    return "These templates are for a custom extension ID."


def install_intro():
    if CHANNEL["off_store"]:
        return f"""## Force-install from GitHub releases

`install/` holds policies that make the browser install Autofill Guard from this repository's GitHub
releases and keep it updated. They point at:

```text
{UPDATE_URL}
```

`latest` always resolves to the newest release, so every release rolls out automatically (browsers check
for updates every few hours). Users can't disable or remove a force-installed extension."""
    return f"""## Force-install from the Chrome Web Store

`install/` holds policies that make the browser install Autofill Guard from the Chrome Web Store and keep
it updated. They point at the store's update URL:

```text
{UPDATE_URL}
```

New versions reach browsers after they pass store review (browsers check for updates every few hours).
Users can't disable or remove a force-installed extension."""


def install_notes():
    common = """- **Configure separately.** These files only install the extension; set its sites and options with the
  templates above.
"""
    if CHANNEL["off_store"]:
        return """- **Managed devices only.** On Windows and macOS, Chrome and Edge only force-install extensions from
  outside their stores on devices that are domain-joined, enrolled in cloud management, or (macOS)
  managed through MDM. A profile a user installs by hand isn't enough on macOS.
""" + common
    return """- **Works on unmanaged devices in Chrome and Vivaldi.** The extension comes from the store, so the
  domain-join / MDM requirement for off-store extensions doesn't apply (Vivaldi's policy page names this
  update URL as its webstore). Whether Edge allows it on unmanaged devices is untested.
- **One listing for all three browsers.** Edge and Vivaldi install the same Chrome Web Store copy through
  this policy, so one ID covers Chrome, Edge and Vivaldi.
""" + common


def overview():
    def status(b, platform):
        if untested(b, platform):
            return "untested"
        return "tested" if platform in BROWSERS[b].get("tested", set()) else "documented"
    rows = []
    for b, info in BROWSERS.items():
        rows.append(f"| {info['name']} | Windows | `HKLM\\{policy_key(b)}` | `windows/{CHANNEL['admx']}.admx`, `windows/example-{b}.reg` | {status(b, 'windows')} |")
        rows.append(f"| {info['name']} | macOS | `{info['mac_domain']}.extensions.{EXT_ID}` | `macos/AutofillGuard-{b}.mobileconfig` | {status(b, 'macos')} |")
        rows.append(f"| {info['name']} | Linux | `{info['linux_dir']}/` | `linux/autofill-guard-{b}.json` | {status(b, 'linux')} |")
    return f"""# Policy templates

Generated by `tools/gen_policy_templates.py` from `extension/schema.json` for extension ID
`{EXT_ID}`. Don't edit by hand; CI fails if these files don't match the generator.

{channel_intro()}

| Browser | Platform | Policy location | Template | Status |
| --- | --- | --- | --- | --- |
{chr(10).join(rows)}

- **documented**: the browser vendor's published policy location.
- **tested**: confirmed on that platform (values shown on the browser's policy page as Mandatory, status OK).
{UNTESTED_NOTE if any_untested() else ""}
The example `.reg`, JSON and `.mobileconfig` files carry sample values; replace them before use.

{install_intro()}

| Browser | Windows | macOS | Linux |
| --- | --- | --- | --- |
{chr(10).join(install_rows())}

Each file sets the browser's `ExtensionSettings` policy to:

```json
{json.dumps(install_settings("chrome"), indent=2)}
```

(Edge uses `"toolbar_state": "force_shown"` to show the icon; Vivaldi's entry has no toolbar setting.)

- **One value for all extensions.** `ExtensionSettings` covers every extension. If you already set it,
  add this extension's entry to your existing value instead of deploying these files as they are.
- **Group Policy / Intune:** use the browser vendor's own ADMX ("Extension management settings") and paste
  the JSON above as one line. Alternatively, add
  `{EXT_ID};{UPDATE_URL}` to "Configure the list of force-installed apps and extensions"
  (`ExtensionInstallForcelist`), which merges with existing entries.
{install_notes()}"""


for CHANNEL in CHANNELS:
    EXT_ID = CHANNEL["id"] or id_from_manifest()
    if not re.fullmatch(r"[a-p]{32}", EXT_ID):
        sys.exit(f"Not a valid extension ID: {EXT_ID}")
    OUT, UPDATE_URL = CHANNEL["out"], CHANNEL["update_url"]
    write_channel()
    print(f"Templates written to {os.path.relpath(OUT)} for extension {EXT_ID} ({CHANNEL['key']})")
