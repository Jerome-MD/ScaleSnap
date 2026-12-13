# ScaleSnap

Processeur MIDI léger qui ne laisse passer que les notes d'une gamme donnée, et redirige les autres vers la note de cette gamme la plus proche. Aucune fausse note ne sort.

Destiné à être placé entre un clavier MIDI et Zynthian (ou tout autre appareil MIDI).

## Principe

À chaque `note_on`, la note entrante est comparée aux 12 hauteurs de la gamme choisie. Si elle appartient à la gamme, elle passe telle quelle. Sinon, elle est déplacée vers la note de gamme la plus proche (même octave, ou octave adjacente si plus proche). Le `note_off` correspondant est envoyé sur la note corrigée, pour éviter les notes coincées.

Les messages non-notés (CC, program change, pitch bend, etc.) passent inchangés.

## Gammes incluses

chromatique, majeur, mineur, dorien, mixolydien, lydien, phrygien, locrien, pentatonique majeur, pentatonique mineur, blues, harmonique, mélodique, ton entier, diminué.

## Prérequis

- Python 3
- `mido`
- `python-rtmidi` (backend recommandé)

```bash
pip install mido python-rtmidi
```

## Utilisation

```bash
# Lister les ports MIDI disponibles
python3 scale_snap.py --list

# Lancer ScaleSnap
python3 scale_snap.py \
    --input "Nom du port d'entrée" \
    --output "Nom du port de sortie" \
    --scale major \
    --root C
```

Options principales :

- `--scale` : nom de la gamme (voir liste ci-dessus)
- `--root` : tonique, nom de note (ex. `C`, `F#`, `Bb`) ou numéro MIDI
- `--channel` : ne traiter qu'un seul canal MIDI (1-16), sinon tous les canaux
- `--list` : afficher les ports d'entrée/sortie détectés

## Exemple avec Zynthian

Clavier MIDI → ScaleSnap (entrée) → ScaleSnap (sortie) → Zynthian (entrée MIDI)

Dans Zynthian, sélectionnez le port de sortie de ScaleSnap comme source MIDI de votre moteur ou séquenceur.

## Limites

- Script Python, pas encore un plugin LV2 natif. La latence est faible mais non nulle.
- Pas d'interface graphique ; tout se pilote en ligne de commande.
- Le tie-break (égalité entre deux notes de gamme) choisit la note la plus grave.

## Licence

MIT
