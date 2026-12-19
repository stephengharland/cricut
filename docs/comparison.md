# Ways to connect a Cricut Maker 4 to Claude

Researched 19 December 2026. This project uses route 2, with route 1 underneath it.

| Route | What it can do | Chance an app update breaks it | Cricut's terms |
| --- | --- | --- | --- |
| 1. Claude makes the cut file, a person uploads it | Any flat design, sized and split into layers. About six clicks left in Design Space | Low. It uses the normal upload | Uploading your own designs is a normal feature. You must hold the rights to them |
| 2. Claude also works Design Space on the Mac | Upload, size, fold lines, attach, mat preview. A person does the rest | Medium. Buttons move, though Claude reads the screen and can adapt | Grey area, see below |
| 3. A local MCP server | The same file work as route 1, reached from any Claude app | Low for files | Same as whatever it wraps |
| 4. Talk to the machine directly | Nothing found that works on a Maker 4 | High. Firmware and keys differ by model | Reverse engineering is banned |
| 5. An official API or partner programme | Nothing found | n/a | n/a |

## What the terms say

[Terms of Use, v3.0.0, effective 16 September 2025](https://cricut.com/en/legal/terms-of-use):

- 4(a)(VIII) bars using "any automated device, program, algorithm, or process" to access, copy or monitor
  the platform. It does not mention assistants working for the account holder. Read strictly, it could cover
  route 2. Read as a rule about scraping, it would not.
- 4(a)(II) bars reverse engineering, and the software it covers includes firmware.
- 10(c) lets Cricut suspend or end access if the terms are broken.
- 8(a)(i) asks for AI-made content to be labelled when it is shared with other users. Keep projects private,
  or label them.

## Why route 2

- Someone has done it. [busse/maker3control](https://github.com/busse/maker3control) records a desktop AI
  uploading a file, setting the score layer, attaching it and reaching the tool prompts for a Maker 3 in
  Design Space 10.17.106 on a Mac. The author had not cut anything, and it is not a Maker 4.
- Creators say fold lines always arrive as cut lines and have to be changed by hand
  ([example](https://www.printablecuttablecreatables.com/using-svg-files-with-score-lines-in-cricut-design-space/)).
  That is the fiddly part a cut file cannot fix and route 2 can.

## Why not an MCP server yet

Claude Code runs the file maker directly, so a server would add setup on both Macs and no new ability. It would
be worth it for someone who wants to use the Claude chat app instead.
[cutfile-preflight](https://github.com/Botanicare-Dev/cutfile-preflight) is a public one that checks files only.

## Why not the direct route

- [inkcutter](https://github.com/AdaFPC/inkcutter) and [opencutter](https://github.com/Neuromystix/opencutter)
  drive an Explore Air 2, and [KindCut](https://github.com/desm-it/KindCut) an original Joy. None supports a Maker 4.
- Movement commands on the Explore Air 2 are encrypted with AES-256, and opencutter ships per-model keys.
  Getting keys for a Maker 4 would mean going around Cricut's encryption, which is off the table.
- Risks: the Cricut account, and the warranty. Cricut's
  [2022 Maker warranty for Australia and New Zealand](https://staticcontent.cricut.com/pdf/warranties/maker/ANZ_Warranty_Maker_Sept2022.pdf)
  excludes damage from "physical and/or software modifications". I did not find the Maker 4's own version.

## Upload rules the checker enforces

No live text, pictures, gradients, patterns or clipping paths, and at most 5000 paths. These come from
[cutfile-preflight's notes](https://github.com/Botanicare-Dev/cutfile-preflight/blob/main/lib/specs.js) on Cricut's help
pages, because the help site refuses automated reads. Files carry their size in inches over a grid in mm. maker3control
found a file sized in inches arrives at the right size, while blogs disagree about files without units.

## Not verified

- Driving Design Space with this skill, a Maker 4 in the app, or a real cut.
- The size Design Space shows for our sample.
- Which upload limits apply to a free Cricut account today.
