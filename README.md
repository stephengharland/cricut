# Cricut

Describe something to make; Claude designs it, checks it, and sets it up in Design Space for a Cricut Maker 4. A person
loads the material and presses Go.

- [GUIDE.md](GUIDE.md): how to use it
- [docs/comparison.md](docs/comparison.md): the routes considered, the risks, and what is not yet verified
- [examples/name-card.json](examples/name-card.json): a sample with a cut, a fold line and pen lettering

## Set up a Mac

1. Run `xcode-select --install` if the Mac has no Python or git yet.
2. Clone this repo to `~/Documents/Cricut`, signed in with a GitHub account that can see it.
3. Run `./cricut make examples/name-card.json`. The first run installs what it needs inside the folder.
4. Install Design Space from [cricut.com](https://cricut.com/apps) and have the account holder sign in.
5. Install the Claude desktop app, sign in, open the folder in the Code tab, and turn on computer use in the app's
   settings. macOS asks for the Accessibility and Screen Recording permissions.

Tests: `.venv/bin/python3 -W ignore -m unittest discover tests`
