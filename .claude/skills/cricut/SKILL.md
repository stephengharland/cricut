---
name: cricut
description: Design something to cut, score or draw on a Cricut and set it up in Design Space, from a plain description. Use for any label, card, sticker, decal, tag, box, banner or name to make, and to check a cut file from elsewhere.
---

# Make something on the Cricut

## 1. Settle the design

Ask only what changes the result, in one go: what it says, how big, what material, and which tools
they have. The Maker 4's blade is enough to cut. A fold line needs a scoring stylus or scoring wheel,
and drawn lettering needs a Cricut pen. Without those, drop that part or cut the name from a second
colour. Pick sensible values for everything else and say what you picked.

## 2. Make the file

Write `designs/<short-name>.json`, then run `./cricut make designs/<short-name>.json`.
Sizes are mm from the top left. `examples/name-card.json` is a working example.

| shape | needs |
| --- | --- |
| `rect` | `x y w h`, optional corner `r` |
| `circle` | `cx cy d` |
| `polygon` | `points` |
| `path` | SVG path `d`, either in mm or with `cx cy` and `fit_w` / `fit_h` |
| `text` | `text font cx cy` and `fit_w` / `fit_h`, optional `style`, `tracking` |
| `line` | `points`, for `score` or `pen` only |

Any shape takes `tool` (`cut`, `score`, `pen`), `layer` (one layer for each piece of material), `hole: true`
(cuts it out of that layer) and `grow` (a border in mm, for sticker and topper backings).
`./cricut fonts [word]` lists fonts.

Always open the preview PNG and look at it, then show it to them. Fix every PROBLEM line. Judge each
"Worth knowing" line for their material: loose middles of letters matter on card and not on vinyl.
For a file from elsewhere, use `./cricut check <file>`.

Wait for their yes to the preview.

## 3. Set it up in Design Space

Cricut's terms bar using an automated program to access its platform and let Cricut suspend accounts.
They do not mention a personal assistant, so this is a grey area and the account holder's choice. If
`designs/driving-ok.txt` is missing, tell the account holder that in two sentences and ask. On their yes,
write their name and the date there. On a no, or if computer use is unavailable, go to section 4.

Use computer use on the Cricut Design Space app, one design per request. Work from what is on screen;
names move between versions, so if a step does not match, look again and stop if still unsure.

1. Design Space must be open and signed in by them. If it shows a sign-in page, ask them to do it.
   Start a new project. Never alter or close another project without asking.
2. Upload > Upload Image, choose the `.svg` from `designs/`, save it, and add it to the canvas.
3. Compare the size with the size `make` printed. If it differs, lock the proportions and type the width.
4. Ungroup if the layers are grouped. Set each layer's Operation as `make` printed: CUT is Basic Cut,
   SCORE is Score, PEN is Pen. Tell layers apart by thumbnail and colour, since names may repeat.
   A fold line left on Basic Cut slices the piece in half.
5. Select the fold and pen layers with the cut layer they belong to, and Attach. Cut layers in different
   colours stay separate, because each is its own sheet.
6. Choose Make and stop at the Prepare screen. Check the number of mats, that folds and lettering sit on the
   piece, and that Mirror is on for iron-on vinyl and off for anything else. Take a screenshot and show it.

Stop there. Do not press Continue, connect to the machine, or press Go. Leave every pop-up about
offers, updates, terms or purchases for them to answer.

## 4. Hand over

Give them a short list: what to put on the mat, the material setting to choose, which tool goes in which
clamp (pens and the scoring stylus in A, blades and the scoring wheel in B), and to press Go when the
machine asks. If you did not set up Design Space, include steps 2 to 6 above in plain words. Suggest a test on scrap
for a new material.
