<div align="center">

<img src="data/nosyblock.svg" width="88" alt="">

# NosyBlock

**Someone looking at your screen? Press one shortcut and it's blurred.<br>Press it again and it's back.**

Free and open source. No internet, no tracking, no webcam.

<img src="docs/demo.gif" width="760" alt="Demo: a desktop with a private salary table and a chat. After pressing Super and B, everything is blurred behind the message “Curiosity is great — just not on my screen.” Pressing the keys again brings the desktop back.">

**[Download for Ubuntu](https://github.com/AElmaghawry/nosyblock/releases/latest)** · [Guide](docs/guide.md) · [Report a problem](https://github.com/AElmaghawry/nosyblock/issues)

</div>

| Your system | Can I use it? |
|---|---|
| **Ubuntu** 20.04, 22.04, 24.04 with GNOME on Xorg | ✅ Yes, [download it](https://github.com/AElmaghawry/nosyblock/releases/latest) |
| **Ubuntu** with GNOME on Wayland | 🔜 Coming in 0.2.0 |
| **Windows 11** | 🔜 Beta coming in 0.2.0 |

Not sure if you have Xorg or Wayland? Run `echo $XDG_SESSION_TYPE` in a terminal. `x11` means Xorg.
On Wayland, you can [switch to Xorg](docs/guide.md#wayland-or-xorg) in a minute.

## Install on Ubuntu

1. Download the **`.deb`** file from the [latest release](https://github.com/AElmaghawry/nosyblock/releases/latest).
2. Open a terminal in your Downloads folder and run:
   ```bash
   sudo apt install ./nosyblock_*_all.deb
   ```
3. Open **NosyBlock** from your apps menu, choose your settings and click **Save**.

Now press <kbd>Super</kbd> + <kbd>B</kbd>. (<kbd>Super</kbd> is the key with the Windows logo.)

## What it can do

- **Blur one screen or all of them.** Keep working on your laptop while the big monitor is hidden.
- **Pretend to be busy.** Decoy mode shows a fake code editor, or any picture you choose, instead of a blur.
- **Leave a message.** Pick a funny line or a famous quote, or write your own.
- **Follow your mouse.** Screens blur when your mouse leaves them and come back when it returns.
- **Only at work.** Allow blurring only on the Wi-Fi networks you choose.
- **Your keys.** Change the shortcut. NosyBlock warns you if Ubuntu already uses it.
- **Your own picture or GIF** on the blurred screen. *New in 0.2.0.*

<img src="docs/decoy.png" width="560" alt="Decoy mode: a fake code editor with the message “Curiosity is great — just not on my screen.”">

*Decoy mode. See [every setting explained](docs/guide.md#settings).*

## Good to know

- **It is not a lock screen.** It hides your screen from people *looking*. Anyone at your keyboard can turn it off.
  When you walk away, press <kbd>Super</kbd> + <kbd>L</kbd> to lock your computer.
- **The blur is a still picture**, taken when you press the shortcut. New messages do not show through.
- **Nothing leaves your computer.** The picture of your screen is never kept or sent. [More about privacy](docs/guide.md#privacy)

## Help make it better

Found a problem or have an idea? [Open an issue](https://github.com/AElmaghawry/nosyblock/issues).
Want to change the code? Start with [CONTRIBUTING.md](CONTRIBUTING.md).

If NosyBlock saved you from a nosy neighbour, a ⭐ helps other people find it.

[What's new](CHANGELOG.md) · [MIT license](LICENSE): free to use, change and share.
