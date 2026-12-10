# NosyBlock 👀🚫

**Keep your screen yours.** One shortcut blurs your screen (or shows a fake "busy" screen) when someone
leans over your shoulder. Press it again and it's gone. Made for shared labs and open offices.

![A decoy screen with a message](docs/decoy.png)

## Features
- **Instant toggle:** default <kbd>Super</kbd>+<kbd>B</kbd>, or any shortcut you choose. NosyBlock warns you if the shortcut is already used.
- **Pick screens:** blur your second monitor only, any monitors you tick, or all of them.
- **Blur or decoy:** a frozen blurred snapshot (strength and tint are adjustable), or a fake code editor or your own image.
- **Message + emoji:** pick from 17 built-in lines (witty ones and famous quotes) or write your own.
- **Mouse-follow:** chosen screens blur on their own when your mouse leaves them.
- **Wi-Fi rule:** only works on the networks you tick (for example your office Wi-Fi), and unblurs on its own when you leave them.
- **Top-bar icon** (click for the menu, middle-click to toggle), plus a **nosy counter** ("Blurred 7× today").
- **Start at login.**

![Settings window](docs/settings.png)

## Install (Ubuntu 20.04+ / Debian, GNOME on X11)
Download `nosyblock_*_all.deb` from [Releases](https://github.com/AElmaghawry/nosyblock/releases), then:
```bash
sudo apt install ./nosyblock_*_all.deb
```
Open **NosyBlock** from the app menu, choose your settings and press **Save**.

> **Wayland:** NosyBlock needs an X11 session. On the login screen, click ⚙ and choose **"Ubuntu on Xorg"**.
> Ubuntu 22.04 and newer use Wayland by default.

## Use
| Action | How |
|---|---|
| Blur / unblur | your shortcut (default <kbd>Super</kbd>+<kbd>B</kbd>), or the top-bar icon |
| Settings | app menu → NosyBlock, or top-bar icon → Settings… |
| Command line | `nosyblock --toggle`, `--settings`, `--quit`, `--version` |

## Uninstall
1. `nosyblock --remove-integration` removes NosyBlock's shortcut and start-at-login entry. Your other shortcuts are not touched.
2. `sudo apt remove nosyblock`
3. Optional: `rm -rf ~/.config/nosyblock ~/.local/share/nosyblock ~/.config/autostart/io.github.aelmaghawry.NosyBlock.desktop`

## Privacy & limitations
- **No network, no telemetry, no webcam.** Screen snapshots stay in memory and are never saved to disk.
- Stored locally: `~/.config/nosyblock/config.json` (your settings, allowed Wi-Fi names, message, decoy image path) and `~/.local/share/nosyblock/stats.json` (counters). Delete them any time.
- NosyBlock is a **visual deterrent for people looking over your shoulder**. It is not a security lock: anyone at your keyboard can remove it. Use the lock screen (<kbd>Super</kbd>+<kbd>L</kbd>) when you walk away.
- The Wi-Fi rule matches the network name (SSID). It is a convenience rule, not a security check.
- Quotes are short excerpts with their source noted. Translations are public-domain editions where possible.

## FAQ
**Is the blur live?** No. It is a snapshot taken when you press the shortcut, so nothing new on that screen can show through.
**Does it use my webcam?** No.
**Why can't it run on Wayland?** Wayland doesn't let apps capture the screen or float windows above other apps without asking. Supporting it would need a GNOME Shell extension, which is on the roadmap.

## Develop
```bash
python3 -m unittest            # tests
python3 -m nosyblock --settings  # run from source
packaging/build-deb.sh         # → dist/nosyblock_<ver>_all.deb
```
Releases: bump `__version__` in `nosyblock/__main__.py`, update `CHANGELOG.md`, then push a tag `vX.Y.Z`. GitHub Actions builds the .deb and attaches it to the release.

## License
MIT
