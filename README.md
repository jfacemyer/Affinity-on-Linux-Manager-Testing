<img src="docs/icon.svg" alt="Affinity on Linux Manager icon" width="96">

# Affinity on Linux: testing

Builds of the Affinity on Linux projects while they are being tested, before
they are released in their own project. **Use the stable releases unless you
were asked to try something here.**

Only what is under test right now is here. Once a build is confirmed, it is
released in its own project and leaves this repo.

![The manager under test: three prefixes, the Default selected, its state panel all OK](docs/manager-window.png)

## Under test right now

All of it is in this repo's manager, which is otherwise the released
[manager](https://github.com/jfacemyer/Affinity-on-Linux-Manager) 1.0-rc3.

- **vkd3d-proton 3.2,** offered on the vkd3d-proton row under Change version.
  It changes one prefix at a time, every install still gets 3.1, and the same
  menu goes back. It is not for AppImage installs, which bring their own.
  Affinity uses vkd3d-proton for its machine-learning tools, so please try
  Select Subject and the others, above all on AMD and NVIDIA cards, and say
  whether they work and how fast. They need a signed-in Affinity.
- **Checkup,** a new window at the left under View: is anything wrong, on this
  computer and in the selected prefix? It shows only what needs attention,
  what that does to Affinity, and a button or command that puts it right. It
  changes nothing by itself. Please say whether it finds what is wrong on your
  system, and whether it reports anything that is not.
- **The Affinity on Linux AppImage 3.3.4-4:** WinRT metadata and Core fonts no
  longer say "Needs repair" on an AppImage install, and Affinity's code is
  precompiled for Affinity 3.3.4. In this repo's manager, Install from AppImage
  downloads it, and Check for update offers it to an install of 3.3.4-3 or
  earlier. A tester confirmed Core fonts, and that a double-clicked document
  opens in a running Affinity. The WinRT metadata row still offered an Update
  when Wine was copied into the install; the manager no longer offers it, and
  there is no need to press it. Please say whether every row is OK now.
  [Its release notes and download.](https://github.com/jfacemyer/Affinity-on-Linux-Manager-Testing/releases/tag/appimage-3.3.4-4)
- **Installing from an AppImage you downloaded yourself** no longer ends in
  "Permission denied": the manager marks the file as a program first. Upgrade
  and Locate do the same. Confirmed by a tester.

Released since the last round, thanks to the testers here: Wine 12.0-rc3-r2,
the AppImage 3.3.4-3, and manager 1.0-rc3 with everything else that was
listed.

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
