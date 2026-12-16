#!/bin/bash
# usage: render.sh board.kicad_pcb outprefix
S=${OUT:-.}   # output folder (default: current folder)
kicad-cli pcb export svg "$1" -o $S/$2_F.svg --layers F.Cu,F.SilkS,F.Fab,Edge.Cuts --exclude-drawing-sheet --page-size-mode 2 >/dev/null 2>&1
kicad-cli pcb export svg "$1" -o $S/$2_B.svg --layers B.Cu,B.SilkS,B.Fab,Edge.Cuts --exclude-drawing-sheet --page-size-mode 2 >/dev/null 2>&1
rsvg-convert -b white -w ${3:-1800} $S/$2_F.svg -o $S/$2_F.png; rsvg-convert -b white -w ${3:-1800} $S/$2_B.svg -o $S/$2_B.png
ls $S/$2_*.png
