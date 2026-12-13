#!/usr/bin/env python3
"""ScaleSnap — processeur MIDI « snap-to-scale ».

Pour chaque note entrante :
- si la note appartient à la gamme choisie, elle passe telle quelle ;
- sinon, elle est déplacée vers la note de la gamme la plus proche (en
  demi-tons, même octave ou octave voisine).

Les note_on/note_off sont suivis pour éviter les notes bloquées quand on
change de gamme en cours de jeu. Tous les autres messages MIDI (CC, PC, etc.)
sont transmis tels quels.

Dépendances :  pip install mido python-rtmidi
"""

import argparse
import sys

try:
    import mido
except ImportError:  # pragma: no cover - message d'aide à l'utilisateur
    sys.exit("Erreur : le module 'mido' est requis. Installez avec :\n"
             "    pip install mido python-rtmidi")

# Gammes : classes de hauteurs (0 = do, 1 = do# …) relatives à la tonique.
SCALES = {
    "chromatique":  [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    "majeure":      [0, 2, 4, 5, 7, 9, 11],
    "mineure":      [0, 2, 3, 5, 7, 8, 10],
    "dorienne":     [0, 2, 3, 5, 7, 9, 10],
    "mixolydienne": [0, 2, 4, 5, 7, 9, 10],
    "lydienne":     [0, 2, 4, 6, 7, 9, 11],
    "phrygienne":   [0, 1, 3, 5, 7, 8, 10],
    "locrienne":    [0, 1, 3, 5, 6, 8, 10],
    "pent_majeure": [0, 2, 4, 7, 9],
    "pent_mineure": [0, 3, 5, 7, 10],
    "blues":        [0, 3, 5, 6, 7, 10],
    "mineur_harmonique": [0, 2, 3, 5, 7, 8, 11],
    "mineur_melodique":  [0, 2, 3, 5, 7, 9, 11],
    "ton_whole":    [0, 2, 4, 6, 8, 10],
    "diminue":      [0, 2, 3, 5, 6, 8, 9, 11],
}

NOTE_NAMES = {
    "C": 0, "C#": 1, "DB": 1, "D": 2, "EB": 3, "E": 4,
    "F": 5, "GB": 6, "G": 7, "AB": 8, "A": 9, "BB": 10, "B": 11,
}


def parse_root(value: str) -> int:
    """Convertit 'C', 'C#', 'Mib' ou un numéro MIDI en classe de hauteur 0-11."""
    value = value.strip()
    if value.isdigit() or (value.startswith("-") and value[1:].isdigit()):
        return int(value) % 12
    key = value[0].upper() + value[1:]
    if key not in NOTE_NAMES:
        raise argparse.ArgumentTypeError(
            f"Tonique inconnue : '{value}'. Utilisez C, C#, D, … ou un numéro MIDI."
        )
    return NOTE_NAMES[key]


class ScaleSnap:
    def __init__(self, scale_name: str, root: int = 0, channel: int | None = None):
        if scale_name not in SCALES:
            raise ValueError(f"Gamme inconnue : {scale_name}. Choix : {', '.join(SCALES)}")
        self.scale_name = scale_name
        self.root = root % 12
        self.channel = None if channel is None else channel - 1  # mido est 0-based
        # classes de hauteur absolues après transposition par la tonique
        self.scale_pcs = sorted({(pc + self.root) % 12 for pc in SCALES[scale_name]})
        self.scale_set = set(self.scale_pcs)
        self.active: dict[int, int] = {}  # note entrante -> note sortie

    def snap(self, note: int) -> int:
        """Renvoie la note de la gamme la plus proche de `note` (0-127)."""
        pc = note % 12
        octave = note // 12
        if pc in self.scale_set:
            return note

        best_note = note
        best_dist = None
        for oct in (octave - 1, octave, octave + 1):
            if oct < 0 or oct > 10:
                continue
            for spc in self.scale_pcs:
                cand = oct * 12 + spc
                if not (0 <= cand <= 127):
                    continue
                dist = abs(cand - note)
                if best_dist is None or dist < best_dist or (
                    dist == best_dist and cand < best_note
                ):
                    best_dist = dist
                    best_note = cand
        return best_note

    def process(self, msg: mido.Message, output) -> None:
        """Traite un message MIDI et l'envoie (éventuellement transformé) sur `output`."""
        if msg.type in ("note_on", "note_off"):
            # Filtrage par canal (optionnel)
            if self.channel is not None and getattr(msg, "channel", 0) != self.channel:
                output.send(msg)
                return

            is_on = msg.type == "note_on" and msg.velocity > 0
            note = msg.note

            if is_on:
                snapped = self.snap(note)
                out = mido.Message(
                    "note_on",
                    channel=msg.channel,
                    note=snapped,
                    velocity=msg.velocity,
                )
                output.send(out)
                self.active[note] = snapped
            else:
                # note_off ou note_on vélocité 0
                snapped = self.active.pop(note, None)
                if snapped is None:
                    snapped = self.snap(note)
                out = mido.Message(
                    "note_off",
                    channel=msg.channel,
                    note=snapped,
                    velocity=msg.velocity,
                )
                output.send(out)
        else:
            output.send(msg)


def list_ports():
    print("Entrées MIDI :")
    for name in mido.get_input_names():
        print(f"  {name}")
    print("Sorties MIDI :")
    for name in mido.get_output_names():
        print(f"  {name}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="ScaleSnap : quantise les notes MIDI vers une gamme donnée."
    )
    parser.add_argument("--list", action="store_true", help="lister les ports MIDI et quitter")
    parser.add_argument("--input", help="nom du port MIDI d'entrée")
    parser.add_argument("--output", help="nom du port MIDI de sortie")
    parser.add_argument(
        "--scale", default="majeure", choices=sorted(SCALES),
        help="gamme cible (défaut : majeure)",
    )
    parser.add_argument(
        "--root", type=parse_root, default=0,
        help="tonique (C, C#, D, … ou numéro MIDI ; défaut = do)",
    )
    parser.add_argument(
        "--channel", type=int, metavar="1-16",
        help="ne traiter que ce canal MIDI (les autres passent tels quels)",
    )
    parser.add_argument(
        "--verbose", action="store_true", help="afficher chaque transformation",
    )
    args = parser.parse_args(argv)

    if args.list:
        list_ports()
        return 0

    if not args.input or not args.output:
        parser.error("--input et --output sont requis (ou utilisez --list).")

    snap = ScaleSnap(args.scale, args.root, args.channel)

    try:
        with mido.open_input(args.input) as inport, mido.open_output(args.output) as outport:
            print(
                f"ScaleSnap actif : {args.scale} (tonique {args.root % 12}) "
                f"| {args.input} -> {args.output}"
            )
            if args.channel:
                print(f"Canal filtré : {args.channel}")
            print("Ctrl+C pour arrêter.\n")
            for msg in inport:
                before = msg.note if msg.type in ("note_on", "note_off") else None
                snap.process(msg, outport)
                if args.verbose and before is not None:
                    after = (
                        snap.active.get(before)
                        if msg.type == "note_on" and msg.velocity > 0
                        else before
                    )
                    if after != before:
                        print(f"  {before} -> {after}")
    except KeyboardInterrupt:
        print("\nArrêt de ScaleSnap.")
        return 0
    except Exception as exc:  # pragma: no cover - runtime
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
