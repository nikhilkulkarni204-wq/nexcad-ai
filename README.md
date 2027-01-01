# NEXCAD AI

An AI copilot for FreeCAD. Type what you want in plain English, check what the AI understood, and get an editable 3D model. The AI runs on your own computer, so there are no API fees.

This is an early prototype made by a Mechanical Engineering student.

## What it can do

- Create solid shafts, pins and rods
- Create a shaft with one keyway at one end
- Create stepped shafts with 2 to 10 sections
- Create splined shafts, bushes, shafts chamfered at both ends, and flanges with bolt holes
- Create flat rectangular plates with four corner holes
- Change the size of a selected shaft or plate
- Export a selected part as STEP or STL
- Ask for a missing dimension instead of guessing it

## Requirements

- Windows
- [FreeCAD 26.3](https://www.freecad.org/download/)
- [Ollama](https://ollama.com/download), with about 3.3 GB free for the model

Developed on a laptop with an RTX 3050 6 GB and 16 GB RAM, where each AI request takes about 3 to 4 seconds. Other hardware may be slower.

## Installation

1. Install FreeCAD and Ollama.
2. In PowerShell, download the AI model:

   ```powershell
   ollama pull qwen3.5:4b
   ```

3. On this GitHub page, click **Code**, then **Download ZIP**.
4. Extract it, and rename the folder so that this file is at `C:\Projects\nexcad-ai\README.md`. The exact path matters.
5. Open FreeCAD, then **View > Panels > Python console**, and run this once:

   ```python
   exec(open(r"C:\Projects\nexcad-ai\macros\install_button.FCMacro").read())
   ```

6. Restart FreeCAD and click the **NEXCAD AI** button in the toolbar.

## Using it

Type a sentence in the panel and press **Run**. The AI turns it into a short command. Check the numbers, then press **Run** again.

| Task | Example |
|---|---|
| Shaft | `make a shaft 20 mm in diameter and 100 mm long` |
| Pin | `I need a pin of radius 4 and length 30` |
| Plate | `make a 100 x 60 x 8 mm plate with four 8 mm holes, 10 mm from the edges` |
| Keyway | `shaft 28 mm diameter, 300 mm long, with a keyway 8 mm wide, 4 mm deep, 50 mm long` |
| Stepped shaft | `stepped shaft: 28 mm diameter for 200 mm, then 22 mm diameter for 100 mm` |
| Spline | `shaft 28 dia 300 long with 6 splines, 3 wide, 4 deep, 80 long` |
| Bush | `bush 40 outer dia, 25 inner dia, 60 long` |
| Chamfer | `shaft 20 dia 100 long with 1 mm chamfer` |
| Flange | `flange 120 dia, 10 thick, 6 holes of 10 on 90 pcd` |
| Change length | `make it 120 mm long` (select the shaft first) |
| Change diameter | `change the diameter to 25` (select the shaft first) |
| Change plate | `change the holes to 10 mm` (select the plate first) |

For plates, the edge distance is measured from each edge to the hole centre.

To export, select a visible part in the model tree and click **Export STEP** or **Export STL**.

These short commands also work directly, without Ollama:

```
shaft d=20 l=100
set l=120
plate l=100 w=60 t=8 h=8 e=10
```

## Limitations

- Only the parts listed above are supported, one feature per part. Only plain shafts and plates can be changed by sentence.
- Give the final size. "Make it 10 mm longer" is rejected.
- The AI can misread a sentence, so always check the numbers before the second **Run**.
- NEXCAD does **no strength or safety analysis**. Do not use a part in a real load-bearing application without proper engineering checks.

## Tests

With Python 3 installed:

```powershell
cd C:\Projects\nexcad-ai
python -m unittest discover -s tests
python tests/ai_eval.py
```

The second command needs Ollama running.

## Found a problem?

Open an issue on GitHub with the exact sentence you typed, what you expected and what happened.
