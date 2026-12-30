# NosyBlock 👀🚫

**Someone looking at your screen? Press one shortcut and it's blurred. Press it again and it's back.**

NosyBlock is a small app for shared labs and open offices. It runs on **Ubuntu** and **Windows 11** (beta).

![What people see when NosyBlock is on](docs/decoy.png)

---

## How to install on Ubuntu (3 steps)

1. Go to the [**Releases page**](https://github.com/AElmaghawry/nosyblock/releases) and download the file that ends in **`.deb`**.
2. Open a terminal in your Downloads folder and run:
   ```bash
   sudo apt install ./nosyblock_*_all.deb
   ```
3. Open **NosyBlock** from your apps menu, choose your settings and click **Save**.

That's it. Now press <kbd>Super</kbd> + <kbd>B</kbd> to blur. The <kbd>Super</kbd> key is the Windows-logo key.

> **Wayland or Xorg?** Both work. On Wayland (the Ubuntu default) the blur takes about a second to appear,
> GNOME may flash the screen as it takes the picture, and **Mouse-follow** is not available.
> If you want those fixed: log out, click your name, click the ⚙ gear in the bottom corner,
> choose **"Ubuntu on Xorg"**, and log in.

---

## How to install on Windows 11 (beta)

1. Go to the [**Releases page**](https://github.com/AElmaghawry/nosyblock/releases) and download the file that ends in **`.exe`**.
2. Open it. Windows may say "Windows protected your PC", because the app is not signed. Click **More info** → **Run anyway**.
3. Choose your settings and click **Save**.

Now press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>B</kbd> to blur. Good to know:

- The shortcut works only while NosyBlock is running, so keep **Start at login** on.
- The NosyBlock icon may hide behind the **^** arrow next to the clock. Drag it out to keep it visible.
- The **Wi-Fi** rule needs **Settings → Privacy & security → Location → Let desktop apps access your location**.
  Windows asks for this before any app may read the Wi-Fi name. Without a ticked network, NosyBlock never reads it.
- The blur cannot cover the Start menu, or the taskbar while Start is open. It may also miss administrator prompts, full-screen games, or an app that keeps
  forcing itself on top.

---

## How to use

| I want to… | Do this |
|---|---|
| Blur / unblur my screen | Press <kbd>Super</kbd> + <kbd>B</kbd> on Ubuntu, <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>B</kbd> on Windows (or your own shortcut) |
| Use the mouse instead | Click the NosyBlock icon in the top bar (Ubuntu) or next to the clock (Windows) → **Blur now** |
| Change settings | Apps menu or Start menu → **NosyBlock**, or the same icon → **Settings…** |

---

## Settings, explained

![Settings window](docs/settings.png)

| Setting | What it does |
|---|---|
| **Screens** | Which screens get blurred: your second monitor, your laptop, or all of them. |
| **Mode** | **Blur** shows a blurred picture of your screen. **Decoy** shows a fake "busy coding" screen, or any picture you choose. |
| **Blur strength / Tint** | How blurry the screen is, and how dark or light. |
| **Message** | Optional text in the middle of the screen. Pick a ready-made one (funny lines or famous quotes) or write your own. You can add an emoji too. |
| **Picture** | Your own image or animated GIF in the middle of the screen. Separate from the message: show both, either one, or neither. |
| **Shortcut** | Click it and press the keys you want. NosyBlock tells you if another app already uses those keys. |
| **Mouse-follow** | Screens blur on their own when your mouse leaves them, and unblur when it comes back. On Ubuntu this needs Xorg. |
| **Wi-Fi** | Only allow blurring on the networks you tick, for example your office Wi-Fi. Tick none to allow it everywhere. |
| **Unblur when leaving Wi-Fi** | If you leave those networks, the blur is removed. |
| **Start at login** | NosyBlock starts by itself when you turn on your computer. |

The top of the window also shows a fun counter: **"Blurred 7× today"**.

---

## How to uninstall

**Windows:** Settings → Apps → Installed apps → NosyBlock → Uninstall. Your settings stay in `%APPDATA%\nosyblock`.

**Ubuntu:**

```bash
nosyblock --remove-integration   # removes the shortcut and start-at-login
sudo apt remove nosyblock        # removes the app
```

---

## Questions

**Does it send anything to the internet?**
No. No internet, no tracking, no webcam. The picture is kept only in memory while your screen is covered, and is never saved.

**Is it a lock screen?**
No. It hides your screen from people *looking*. Anyone using your keyboard can still turn it off.
To lock your computer when you walk away, press <kbd>Super</kbd> + <kbd>L</kbd>.

**Does the blur update while it's on?**
No. It is a still picture taken when you press the shortcut, so nothing new can show through.

**Which Ubuntu versions?**
20.04, 22.04 and 24.04 with GNOME, on Xorg or Wayland. On Wayland, Blur mode needs the `gnome-screenshot`
package (installed with NosyBlock); without it you get a plain dark screen instead.
On Wayland, screens with different or fractional scaling (like 125%) are not tested yet: check that the right screen is blurred.

**Which Windows versions?**
Windows 11.

---

## For developers

```bash
python3 -m unittest              # run the tests
python3 -m nosyblock --settings  # run from source
packaging/build-deb.sh           # build dist/nosyblock_<version>_all.deb
```

On Windows (Python 3.10+ and Inno Setup 6):

```powershell
pip install -r packaging/windows/requirements.txt
python -m unittest                      # run the tests
python -m nosyblock.windows --settings  # run from source
packaging/windows/build.ps1             # build dist/NosyBlock-Setup-<version>.exe
```

To make a new release: change `__version__` in `nosyblock/__init__.py`, add a line to `CHANGELOG.md`,
and push a tag like `v0.2.0`. GitHub builds the `.deb` and the Windows installer and publishes them automatically.

Where things are saved: settings in `~/.config/nosyblock/`, counter in `~/.local/share/nosyblock/`.
On Windows: `%APPDATA%\nosyblock\` and `%LOCALAPPDATA%\nosyblock\`.

## License

MIT. Free to use, change and share.
