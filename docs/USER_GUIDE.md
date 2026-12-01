# Autofill Guard User Guide

Autofill Guard stops your browser from remembering what you type on the websites you choose. On a protected site, the browser neither saves new entries nor suggests old ones. Everywhere else, autofill works as usual.

This guide is for people using the extension. Administrators deploying it should read the [README](../README.md); how it works inside is in [ARCHITECTURE.md](ARCHITECTURE.md).

## What gets blocked

On a protected site, Autofill Guard can block:

| Data | Example | Blocked by default |
| --- | --- | --- |
| Previously typed values | Search terms, account numbers, names typed into free-text boxes | Yes |
| Addresses, contact info and payment cards | Your saved home address or credit card | Yes |
| The browser's password manager | "Save password?" prompts and filled-in passwords | No |

You can change which of these are blocked on the options page, unless your organization has set them for you.

Autofill Guard doesn't delete anything your browser has already saved. See [Removing data that was already saved](#removing-data-that-was-already-saved).

## Installing

- **From your organization:** if your IT department manages Autofill Guard, it's installed for you and appears in the toolbar automatically. You can't remove it.
- **From the Chrome Web Store:** install [Autofill Guard](https://chromewebstore.google.com/detail/autofill-guard/jbkofjdkbgcjgcbehbdpjpnifgcmifpa) and click **Add to Chrome**. The same listing works in Edge and Vivaldi. In Edge, allow extensions from other stores when prompted.

After installing, pin the extension so its icon stays visible: click the puzzle-piece icon in the toolbar, then the pin next to **Autofill Guard**.

To use it in private windows (Incognito or InPrivate), open the browser's extensions page, choose **Details** under Autofill Guard, and turn on **Allow in Incognito** (Edge: **Allow in InPrivate**).

## Protecting a site

![Blocking a site from the toolbar popup](../store/screenshot-1-block-a-site.png)

1. Open the site you want to protect.
2. Click the Autofill Guard icon in the toolbar.
3. Choose how much to protect:
   - **example.com and all its subdomains**: the whole site, including `www.example.com`, `login.example.com` and so on. This is usually what you want.
   - **login.example.com and its subdomains**: just that part of the site.
   - **Only login.example.com**: that exact address and nothing under it.
4. Click **Block autofill on this site**.
5. Click **Reload** when prompted. The page is protected straight away, but reloading makes sure every field is covered.

A dot on the toolbar icon shows when the site you're on is protected.

## Removing protection from a site

Open the site, click the toolbar icon, and click **Unblock this site**, then **Reload**. You can also remove any site from the options page.

You can only remove sites you added yourself. For sites added by your organization, see the next section.

## Sites your organization manages

![A site required by the organization](../store/screenshot-2-managed-site.png)

Your organization can protect sites for you. The popup shows a **Managed** label when that's the case, and tells you why a site is protected:

| Popup says | Meaning | What you can do |
| --- | --- | --- |
| Blocked — required by your organization | Always protected | Nothing; it's locked |
| Blocked — recommended by your organization | Protected by default | Click **Allow autofill on this site** to opt out, if your organization allows it |
| Blocked — added by you | You protected it | **Unblock this site** |
| Your organization does not allow adding sites | You can't protect extra sites yourself | Ask your IT department to add the site |

## The options page

![The options page](../store/screenshot-3-policy-managed.png)

Open it from the popup with **Manage sites**, or right-click the toolbar icon and choose **Options**.

### Sites

The table lists every protected site and where it came from:

- **Required**: set by your organization; shows **Locked**.
- **Recommended**: set by your organization; untick **Enabled** to opt out (or **Locked** if opting out isn't allowed).
- **Added by you**: click **Remove** to delete it.

You might also see **Also required** or **Covered by policy** on a site that your organization already covers, or **Ignored (policy)** when your organization doesn't allow user sites. Your own entries are kept, but don't take effect in that case.

To add sites, type them in the box and click **Add**. You can add several at once, separated by commas or spaces:

| Type | Protects |
| --- | --- |
| `example.com` | example.com and every subdomain |
| `=login.example.com` | Only that exact address |
| `https://example.com` | Only the secure (https) version |
| `10.0.0.5` or `intranet` | Exactly that address or name |

Anything after the address, such as a page path or a port number, is ignored.

### What to block on these sites

| Setting | Default | What it does |
| --- | --- | --- |
| Single-field autocomplete | On | Stops saving and suggesting things you've typed before |
| Addresses, contact info and payment cards | On | Stops offering to fill or save your address and card details |
| Password manager | Off | Also stops "Save password?" prompts and discourages password filling |
| Toolbar indicator | On | Shows a dot on the icon when the current site is protected |

A lock symbol means your organization has set that option.

### Status

The status section is mostly for troubleshooting:

- **Active sites**: how many sites are currently protected.
- **Autocomplete guard**: should say *Injected on active sites* whenever you have at least one site.
- **Address/card autofill**: *Native per-site blocking* means the browser blocks it on just those sites. *Fallback* means your browser is older, so address and card autofill is switched off for the whole browser while a protected site is the tab you're looking at, and back on when you switch away.

Your own sites and settings are saved in the browser. If you use browser sync, they follow you to your other computers.

## Removing data that was already saved

Autofill Guard prevents new saves but doesn't erase old ones. To clear what's already there:

- **One suggestion:** click into the field so the suggestion list appears, highlight the entry with the arrow keys, then press **Shift + Delete** (on a Mac: **Shift + Fn + Delete**).
- **Everything:** open the browser's **Delete browsing data** (or **Clear browsing data**) dialog, choose **Autofill form data**, and confirm.
- **Saved addresses and cards:** remove them under the browser's autofill settings (**Settings → Autofill**, or **Settings → Profiles** in Edge).

## Troubleshooting

**I still see suggestions on a protected site.**
Reload the page. If they still appear, check that the popup says the site is blocked: the entry may cover a different address (for example `login.example.com` when the page is on `www.example.com`). Suggestions from a third-party password manager such as 1Password or Bitwarden come from that extension, not the browser. Autofill Guard only asks them to stay away when password blocking is on.

**The popup says "Autofill Guard only works on http(s) pages."**
Browser pages such as settings, the new tab page and other extensions' pages can't be protected; they don't use autofill anyway.

**A form inside the page isn't protected.**
Some sites embed forms from another address (for example a payment box). Protect that address too, or ask your IT department to.

**A setting is greyed out or shows a lock.**
Your organization manages it. Contact your IT department to change it.

**The extension shows "Extension context invalidated" errors after an update.**
Tabs that were open during the update are still running the old version. Reload them, or restart the browser.

**The password manager still offers to save my password.**
Password blocking is off by default. Turn on **Password manager** on the options page, if your organization allows it.

## Privacy

Autofill Guard collects nothing and sends nothing anywhere. It never reads page content or what you type; it only marks form fields on protected sites so the browser doesn't store them. See the full [privacy policy](PRIVACY.md).

## Getting help

Report a problem or ask a question on [GitHub Issues](https://github.com/badamsz/autofill-guard/issues). If your organization deployed the extension, contact your IT department first.
