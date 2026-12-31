# NosyBlock guide

[← Back to the front page](../README.md)

- [Everyday use](#everyday-use)
- [Settings](#settings)
- [Wayland or Xorg?](#wayland-or-xorg)
- [Windows 11 (beta, coming in 0.2.0)](#windows-11-beta-coming-in-020)
- [Privacy](#privacy)
- [Uninstall](#uninstall)
- [Where files are saved](#where-files-are-saved)

## Everyday use

| I want to… | Ubuntu | Windows 11 |
|---|---|---|
| Blur or unblur my screen | <kbd>Super</kbd> + <kbd>B</kbd> | <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>B</kbd> |
| Use the mouse instead | Shield icon in the top bar → **Blur now** | NosyBlock icon next to the clock → **Blur now** |
| Change settings | Apps menu → **NosyBlock** | Start menu → **NosyBlock** |

You can choose your own shortcut in the settings. The icon's menu also has **Settings…** and **Mouse-follow**.

## Settings

<img src="settings.png" width="460" alt="The settings window with sections for screens, look, message, picture and shortcut">

*The settings window as it will look in 0.2.0. In 0.1.0 there is no Picture section.*

| Setting | What it does |
|---|---|
| **Screens** | Which screens get blurred: your second monitor, your laptop, or all of them. |
| **Mode** | **Blur** shows a blurred picture of your screen. **Decoy** shows a fake "busy coding" screen, or any picture you choose. |
| **Blur strength / Tint** | How blurry the screen is, and how dark or light. |
| **Message** | Optional text in the middle of the screen. Pick a ready-made one (funny lines or famous quotes) or write your own. You can add an emoji too. |
| **Picture** *(new in 0.2.0)* | Your own image or animated GIF in the middle of the screen. Separate from the message: show both, either one, or neither. |
| **Shortcut** | Click it and press the keys you want. NosyBlock warns you if the keys are already taken. On Ubuntu it checks the GNOME shortcuts. |
| **Mouse-follow** | Screens blur on their own when your mouse leaves them, and unblur when it comes back. On Ubuntu this needs Xorg. |
| **Wi-Fi** | Only allow blurring on the networks you tick, for example your office Wi-Fi. Tick none to allow it everywhere. |
| **Unblur when leaving Wi-Fi** | If you leave those networks, the blur is removed. |
| **Start at login** | NosyBlock starts by itself when you turn on your computer. |

**Try it** shows the current look for 3 seconds without saving. The top of the window counts how often you blurred:
"Blurred 7× today".

## Wayland or Xorg?

These are two ways Ubuntu can draw your desktop. Ubuntu 22.04 and newer normally start in Wayland.

**NosyBlock 0.1.0 needs Xorg.** To switch: log out, click your name, click the ⚙ gear in the bottom corner,
choose **"Ubuntu on Xorg"**, and log in.

**From 0.2.0 both work**, with these limits on Wayland:

- The blur takes about a second to appear, and GNOME may flash the screen as it takes the picture.
- **Mouse-follow** is not available.
- Blur mode needs the `gnome-screenshot` package, which is normally installed with NosyBlock. Without it you get a plain dark screen.
- Screens with different or fractional scaling (like 125%) are not tested yet: check that the right screen is blurred.

## Windows 11 (beta, coming in 0.2.0)

The installer is not on the Releases page yet. When it is:

1. Download the file that ends in **`.exe`** and open it.
2. Windows may say "Windows protected your PC", because the app is not signed. Click **More info** → **Run anyway**.
3. Choose your settings and click **Save**. Then press <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>B</kbd>.

What to expect:

- The shortcut works only while NosyBlock is running, so keep **Start at login** on.
- The icon may hide behind the **^** arrow next to the clock. Drag it out to keep it visible.
- The **Wi-Fi** rule needs **Settings → Privacy & security → Location → Let desktop apps access your location**.
  Windows asks for this before any app may read the Wi-Fi name. Without a ticked network, NosyBlock never reads it.
- The blur cannot cover the Start menu, or the taskbar while Start is open. It may also miss administrator prompts,
  full-screen games, or an app that keeps forcing itself on top.
- It is tested automatically on one Windows 11 screen. Two monitors, different scaling and the Wi-Fi rule still need
  testing on real computers.

## Privacy

- **No internet, no tracking, no webcam.** NosyBlock never sends anything anywhere.
- **The picture of your screen is not kept.** It stays in memory while your screen is covered. On Wayland,
  `gnome-screenshot` first writes it to a private temporary folder (`XDG_RUNTIME_DIR`, normally kept in memory).
  NosyBlock deletes that file right after reading it.
- **The blur does not update.** It is a still picture from the moment you pressed the shortcut.
- **It is not a lock screen.** Anyone using your keyboard can turn it off. When you walk away, lock your
  computer with <kbd>Super</kbd> + <kbd>L</kbd> (the Windows-logo key and L, on both systems).

## Uninstall

**Ubuntu**

```bash
nosyblock --remove-integration   # removes the shortcut and start-at-login
sudo apt remove nosyblock        # removes the app
```

**Windows 11:** Settings → Apps → Installed apps → NosyBlock → Uninstall.

Your settings files stay in the folders below. Delete them if you want them gone too.

## Where files are saved

| | Ubuntu | Windows 11 |
|---|---|---|
| Settings | `~/.config/nosyblock/` | `%APPDATA%\nosyblock\` |
| Blur counter | `~/.local/share/nosyblock/` | `%LOCALAPPDATA%\nosyblock\` |
