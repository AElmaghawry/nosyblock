# Contributing to NosyBlock

Bug reports, ideas and pull requests are welcome. For a bug, please say which system you use
(Ubuntu version and Xorg or Wayland, or Windows version), how many screens you have, and what you saw.

## Which branch?

| Branch | What it is for |
|---|---|
| `main` | The front page and the released code |
| `ubuntu` | Work on the Ubuntu version |
| `windows` | Work on the Windows 11 version |

1. Start from the branch for your system, and update it from `main` first.
2. Open your pull request against that branch.
3. When it is tested, that branch goes into `main` through a pull request with passing tests.

`nosyblock/core.py` is shared by both systems, so a change there must work on both.

## Ubuntu

```bash
python3 -m unittest              # run the tests
python3 -m nosyblock --settings  # run from source
packaging/build-deb.sh           # build dist/nosyblock_<version>_all.deb
```

## Windows 11

On the `windows` branch, with Python 3.10 or newer, PowerShell 7.4 or newer and Inno Setup 6:

```powershell
pip install -r packaging/windows/requirements.txt
python -m unittest                      # run the tests
python -m nosyblock.windows --settings  # run from source
packaging/windows/build.ps1             # build dist/NosyBlock-Setup-<version>.exe
```

## Making a release

1. Change `__version__` and add a section to `CHANGELOG.md`.
   `__version__` is in `nosyblock/__main__.py` on `main` and in `nosyblock/__init__.py` on `windows`.
2. Update what the README says you can download.
3. Push a tag like `v0.2.0` on `main`. GitHub runs the tests, builds the `.deb` and publishes it.
   Once `windows` is merged into `main`, the same tag also builds the Windows installer.
