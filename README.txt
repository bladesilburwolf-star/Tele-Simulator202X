TV & VCR simulator

Install once:  pip install -r requirements.txt
Run:           python main.py

Add tapes: press A to pick MP4s, or drop them in the videos folder and press R.
Click a tape to insert it. Click the VCR slot or press E to eject.
Space play/pause, S stop, Left/Right skip 10s, P power, mouse wheel shelf pages, Esc quit.
The VCR buttons and TV POWER button are clickable.

TV controls
Click the ZENITH door (silver lip when open) to reach COLOR, TINT, BRIGHT, CONTR, SHARP.
Knobs: left click / wheel up raises, right click / wheel down lowers.
M monochrome/color (starts monochrome; COLOR and TINT only act in color).
Up/Down volume, U mute, PageUp/PageDown or number keys for channels.
Channel 3 is the VCR; other channels are snow until cable/satellite is added.
BAND, ADD, SKIP, AFC, ALL+/- are on the front panel.
The view zooms to the TV when a tape starts, and back on stop, eject or tape end. V toggles it.

Games
Copy a RetroArch core (e.g. fceumm_libretro.dll from RetroArch\cores) into cores/,
put unzipped ROMs in roms/, press R, then Tab (or click the shelf title).
Keys: arrows, X = A, Z = B, Enter = Start, Right Shift/Backspace = Select.
XInput-style gamepads work. E or POWER ejects, RESET resets, Space pauses.
The core must match your Python (64-bit core for 64-bit Python).
Only software-rendered cores work (NES, SNES, Genesis, Game Boy and similar).

TVs and consoles
T cycles the five TVs (1970s to 2010s). C cycles four console looks. N or MENU opens the
on-screen menu on the 1990s-2010s sets (CH selects, VOL adjusts).
Knobs: left click / wheel up, right click / wheel down.
