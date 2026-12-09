# Firefox Classic Theme

A Firefox look that stays close to the classic Photon design, built on
[Lepton](https://github.com/black7375/Firefox-UI-Fix) by
[@black7375](https://github.com/black7375).

This project bundles the **Lepton Photon-Style** release unchanged, plus a
small set of fixes for the new looks Firefox 157 and Firefox 162 introduced.

Firefox 157:

- The URL bar and search bar keep slightly rounded corners instead of
  turning into pills.
- The URL bar and search bar no longer grow past the toolbar when you type.
- Hovering a tab shows the blue line, like the selected tab, instead of a
  grey one.
- The tab close button is square.

Firefox 162 locks the new "Nova" design on (`browser.nova.enabled` can no
longer be turned off from `about:config` or `user.js`). The theme undoes it:

- The Proton icons are back. Firefox still ships them inside each icon file,
  so `chrome/icons/proton/` holds copies that always draw the Proton version.
- Buttons, drop-downs, search fields, menus and the address bar results are
  square again instead of pill shaped or heavily rounded, in the browser
  window and in Firefox's own pages (Settings, Add-ons).
- The URL bar, the search bar and the find bar (Ctrl+F and Quick Find) are
  back to their Proton height.

The fixes live in [`chrome/classic.css`](chrome/classic.css) and
[`chrome/classic-content.css`](chrome/classic-content.css). The icon
rules in `chrome/proton-icons-*.css` and the icons in `chrome/icons/proton/`
are generated from the installed Firefox. After a Firefox update, regenerate
them and commit the result:

```sh
./scripts/build-proton-icons.py /Applications/Firefox.app
```

Everything else under `chrome/css`, `chrome/icons` and `user.js` comes from
Lepton [`LEPTON_VERSION`](LEPTON_VERSION).

## Theme

The installer also offers **Classic Light**, the Firefox theme made for these
stylesheets: Firefox opens it and asks you to add it. It is kept signed by
Mozilla in [`themes/classic-light-theme.xpi`](themes/classic-light-theme.xpi),
since Firefox refuses add-ons that are not. Pass `--no-theme` (`-NoTheme` on
Windows) to skip it. You can also add it yourself: open `about:addons`, click
the gear icon, choose "Install Add-on From File" and pick that file.

**Arc Darker Theme** works well too:
https://addons.mozilla.org/firefox/addon/arc-darker-theme-we/

### Editing Classic Light

[`theme/manifest.json`](theme/manifest.json) is its source. The colors live
under `theme.colors`, and the available keys are listed in
[Mozilla's theme reference](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/manifest.json/theme).
Any key left out keeps Firefox's default color.

To try a change, open `about:debugging#/runtime/this-firefox`, click "Load
Temporary Add-on" and pick `theme/manifest.json`. It stays loaded until
Firefox restarts.

To ship a change, raise `version` in `theme/manifest.json` (addons.mozilla.org
accepts each version once), then:

```sh
export WEB_EXT_API_KEY=... WEB_EXT_API_SECRET=...   # from https://addons.mozilla.org/developers/addon/api/key/
./scripts/build-theme.sh --sign
```

This has Mozilla sign the new version for self distribution, without
publishing it, and replaces `themes/classic-light-theme.xpi`. Commit that
file. Without `--sign`, the script only writes
`dist/classic-light-<version>.zip`, the file to upload on the
[Developer Hub](https://addons.mozilla.org/developers/addon/submit/distribution)
to publish the theme on addons.mozilla.org.

Classic Light's colors come from Adapta Light Foreground by LucaR, so it is
shared under the same
[Creative Commons Attribution-ShareAlike 3.0](https://creativecommons.org/licenses/by-sa/3.0/)
license. Pick that license when publishing it.

## Install

Close Firefox first, or restart it after installing.

**macOS and Linux**

```sh
curl -fsSL https://raw.githubusercontent.com/axelberardino/firefox-classic-theme/main/install.sh | bash
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/axelberardino/firefox-classic-theme/main/install.ps1 | iex
```

This installs into the profile Firefox opens by default. To choose
another profile, or all of them, clone the repository and run the script
yourself:

```sh
git clone https://github.com/axelberardino/firefox-classic-theme.git
cd firefox-classic-theme
./install.sh --list                 # show the profiles found
./install.sh --profile "<folder>"   # one profile
./install.sh --all                  # every profile
```

On Windows, the options are `-List`, `-ProfileDir "<folder>"` and `-All`.
You can also find your profile folder in Firefox under `about:profiles`.

The first time, the installer saves your existing `chrome` folder and
`user.js` as `chrome.before-classic-theme` and `user.js.before-classic-theme`.

## Update

Run the install command again. Your override files (see below) are kept.

## Uninstall

```sh
./install.sh --uninstall          # macOS and Linux
.\install.ps1 -Uninstall          # Windows
```

This removes the theme and puts back the `chrome` folder and `user.js` you
had before the first install. Preferences set by `user.js` stay in
Firefox until you reset them in `about:config`.

## Your own tweaks

Put your changes in these files and they will survive updates:

| File | For |
| --- | --- |
| `<profile>/chrome/userChrome-overrides.css` | Firefox's own interface |
| `<profile>/chrome/userContent-overrides.css` | Web pages and built-in pages |
| `<profile>/user-overrides.js` | Preferences, added to the end of `user.js` |

Lepton's options (the `userChrome.*` preferences) are listed in
[its wiki](https://github.com/black7375/Firefox-UI-Fix/wiki/Options). Set
them in `user-overrides.js` and run the installer again.

## Updating Lepton (maintainers)

```sh
scripts/update-lepton.sh           # latest Lepton release
scripts/update-lepton.sh v8.7.6    # a given release
```

This replaces the Lepton files and keeps `chrome/classic.css`,
`chrome/userChrome.css` and `chrome/userContent.css`. If Lepton changed its
own `userChrome.css` or `userContent.css`, the script prints the difference
(the originals are kept in `upstream/`) so it can be carried over.

## Credits and license

Almost all of this theme is [Lepton](https://github.com/black7375/Firefox-UI-Fix)
by [@black7375](https://github.com/black7375) and its
contributors, listed in [CREDITS](CREDITS). Please report Lepton issues
upstream, and only issues with the fixes above here.

Like Lepton, this project is released under the
[Mozilla Public License 2.0](LICENSE).
