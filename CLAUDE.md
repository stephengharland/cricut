# Cricut

Turns a plain description into a cut file for a Cricut Maker 4, then sets it up in Design Space.
The person asking may not be technical. Talk about card, folds and sizes in mm or cm, never about
SVGs, JSON or code, unless asked. No em-dashes.

- Any request to make, cut, score, draw or label something: use the `cricut` skill.
- Files go in `designs/` (not in git). Change the tool only when asked, then run
  `.venv/bin/python3 -W ignore -m unittest discover tests`.
- Never press Go, start a cut, type a password, spend money, start a Cricut Access trial, or touch
  Cricut's encryption, logins or subscription limits.
