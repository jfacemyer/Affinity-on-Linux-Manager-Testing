<img src="docs/icon.svg" alt="Affinity on Linux Manager icon" width="96">

# Affinity on Linux: testing

Builds of the Affinity on Linux projects while they are being tested, before
they are released in their own project. **Use the stable releases unless you
were asked to try something here.**

Only what is under test right now is here. Once a build is confirmed, it is
released in its own project and leaves this repo.

![The manager under test: three prefixes, the Default selected, its state panel all OK](docs/manager-window.png)

## Under test right now

- **Wine 12.0-rc3-r2,** the recommended build in this repo's manager: new
  prefixes get it, and Change Wine offers it to prefixes on another build.
  New in rc3-r2: on Cinnamon, Affinity started maximized fills the screen
  instead of showing only part of its window or a strip at the edges. Please
  close Affinity maximized and start it again a few times, and say whether it
  fills the screen every time.
  New since 12.0-rc2-r2: Wine 12.0-rc3 underneath, and no more freezes of
  several minutes on very complex vector content, such as a distressed font
  with thousands of small curves in each letter. Please try whatever froze
  before, and say whether it is smooth now.
  [Its release notes.](https://github.com/jfacemyer/Affinity-on-Linux-Wine-Builder/releases/tag/12.0-rc3-r2)
- **The Affinity on Linux AppImage 3.3.4-2,** with Wine 12.0-rc3-r1 and an
  earlier manager from this repo inside, so without the Cinnamon fix. In this
  repo's manager, Install from AppImage downloads it, and Check for update
  offers it to an AppImage install of 3.3.4-1 or earlier.
  [Its release notes and download.](https://github.com/jfacemyer/Affinity-on-Linux-Manager-Testing/releases/tag/appimage-3.3.4-2)
- **The next version of the
  [manager](https://github.com/jfacemyer/Affinity-on-Linux-Manager),** which
  this repo's manager is built on.
- **The Canva sign-in, clearer** (manager 1.0-rc2, also released): the
  sign-in comes back to whichever Affinity asked for it, in any prefix the
  manager lists, even with the manager closed. New: it also reaches Affinity
  running in an install the manager does not list, such as an AppImage
  started on its own, when that Affinity recorded the sign-in it waits for.
  An AppImage built with this manager lists itself with the sign-in handler
  while another install is the Default, and its question about becoming the
  Default says whether signing in from it will work. When a sign-in cannot
  reach Affinity, the notification says what to do, and before you sign in,
  the Canva sign-in row says when a sign-in would not come back to that
  prefix. Please try signing in from an AppImage that is not the Default.
- **The .NET WinRT facades,** a new state panel row: without them, signing in
  left the main window black and the sign-in window open, and the next start
  asked again. A new prefix gets them; on an existing prefix, check it and
  install the row if it says Missing.
- **Make this new prefix the Default,** a new box under Options in New
  prefix, checked unless you uncheck it.
- **Install from AppImage downloads the newest AppImage** unless you point it
  at one you already have.
- **The OpenCL row says OFF** when Affinity runs without OpenCL.
- **System libraries are checked before an install,** with one command for
  your distribution that installs what is missing, and a warning when the
  system is too old for the chosen Wine build.
- **New rows carried from the old installer:** dark colors for Wine's own
  windows, crypt32, the display driver, Native images (faster first studio
  switch), and a GPU chosen in the old installer kept.
- **Faster, smaller installs:** MSXML is no longer installed, and the
  Microsoft C++ runtime comes from the copy Serif ships in Affinity's own
  folder instead of a separate installer.
- **Interface text:** Tahoma stands in for Segoe UI and Arial for Segoe UI
  Symbol, so the hyphens in the export presets and the arrows in Settings,
  Auto-Correct draw instead of boxes. Your documents' fonts are unaffected.
- **Undo update** puts Windows Installer's record back too, so Serif's setup
  offers Update again, and deletes the copy it undid.
- **Installs:** the Core fonts row no longer fails when your own fonts
  folder holds a core font such as Comic Sans or Georgia; Resume install
  keeps every choice, including Make this new prefix the Default; the
  install steps list follows the step at work.
- **About a hundred fixes from a close review:** installs that carry on past
  an optional step, a Desktop icon, Affinity's own icon in the menu, Update
  from an installer file of your own, a self-update that falls back to the
  copy you have, Clean limited to Wine's own temporary folders, safer
  restores, renames and moves, and the same Wine build chosen everywhere.

Start the manager from this repo:

```
curl -fsSL https://github.com/jfacemyer/Affinity-on-Linux-Manager-Testing/raw/manager/affinity-on-linux-manager.py | AFFINITY_MANAGER_REPO=https://github.com/jfacemyer/Affinity-on-Linux-Manager-Testing AFFINITY_MANAGER_BRANCH=manager python3
```

Start it with this command each time while you test. It makes no menu entry.

## What is here

- **The `manager` branch:** the manager that offers what is under test. It
  exists only while something is listed above.
- **Releases,** when a build is not yet released in its own project: each
  tagged with its project, `wine-…` for the
  [Wine builder](https://github.com/jfacemyer/Affinity-on-Linux-Wine-Builder),
  `loader-…` for the [loader](https://github.com/jfacemyer/AffinityOnLinuxLoader),
  `doctitle-…` for the [document title plugin](https://github.com/jfacemyer/AffinityDocumentTitle),
  `appimage-…` for the [AppImage](https://github.com/jfacemyer/Affinity-on-Linux-AppImage).
  Each release says what changed and what to try.

## Trying a test build

Change Wine to a test build **on a copy of your prefix** (Clone, or let Change
Wine make the copy), so your working prefix stays as it is. Change Wine's Undo
goes back. Builds that are only in this repo are marked "for testing" wherever
the manager offers them.

To stop testing, start the manager the usual way again.

## Reporting what you find

Use the manager's **Report a problem**, which opens an issue with your system
filled in: **A build you are testing** for anything listed above, or the
project the problem is in. Or open an issue here. Say which build, what you
did, and what happened. Good news helps too: a build is released once testers
confirm it works.
