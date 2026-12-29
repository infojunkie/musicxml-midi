#!/usr/bin/env python3
"""Build a JSON catalogue of the iReal Pro packs and styles.

Sources, in priority order:
  1. Swift class metadata in the app binary: a style is a PlayerStyle
     subclass that has Bass/Drums/Harmony instrument subclasses.
  2. The app's visible style-name string tables (e.g. "Chicago Shuffle",
     "Cuba: Cha Cha Cha", ...).
  3. CamelCase derivation for the few style classes that have no visible
     name in the 2025.10 string tables (marked as derived).
  4. The bundled Blues/Brazilian/Salsa demo MIDI files.
"""
import json
import os
import re
import subprocess

APP = ('/home/kratib/src/music/irealpro-sre/iReal Pro 2025.10/'
       'iReal Pro.app')
BINARY = APP + '/Contents/MacOS/iReal Pro'
RESOURCES = APP + '/Contents/Resources'
OUT = os.path.join(os.path.dirname(__file__), '..', 'irealpro-styles.json')

PACKS = [
    # name, class prefixes, purchasable, store product id (if seen)
    ('Jazz', ['Jazz'], False, None),
    ('Pop', ['Pop'], False, None),
    ('Latin', ['LatinBrazil', 'LatinCuba', 'LatinArgentina'], False, None),
    ('RnB', ['RnBSoul'], False, None),
    ('Blues', ['Blues'], True, '648915'),
    ('Brazilian', ['Brazilian'], True, '892941'),
    ('Salsa', ['SalsaCuba', 'SalsaDominicanRepublic', 'SalsaPuertoRico'],
     True, '751134'),
]

DISPLAY = {
    # Jazz
    'JazzAfro128': 'Afro 12/8',
    'JazzBalladDoubleTimeFeel': 'Ballad Double Time Feel',
    'JazzBalladEven': 'Ballad Even',
    'JazzBalladMelodic': 'Ballad Melodic',
    'JazzBalladSwing': 'Ballad Swing',
    'JazzBlueNote': 'Blue Note',
    'JazzBossaNova': 'Bossa Nova',
    'JazzBossaSwing': 'Bossa/Swing',
    'JazzDooDooCats': 'Doo Doo Cats',
    'JazzEven16ths': 'Even 16ths',
    'JazzEven8ths': 'Even 8ths',
    'JazzEven8thsOpen': 'Even 8ths Open',
    'JazzGuitarTrio': 'Guitar Trio',
    'JazzGypsyJazz': 'Gypsy Jazz',
    'JazzLatin': 'Latin',
    'JazzLatinSwing': 'Latin/Swing',
    'JazzLongNotes': 'Long Notes',
    'JazzMediumSwing': 'Medium Swing',
    'JazzMediumUpSwing': 'Medium Up Swing',
    'JazzMediumUpSwing2': 'Medium Up Swing 2',
    'JazzNewOrleansSwing': 'New Orleans Swing',
    'JazzSecondLine': 'Second Line',
    'JazzSlowSwing': 'Slow Swing',
    'JazzSwingTwoFour': 'Swing Two/Four',
    'JazzTradJazz': 'Trad Jazz',
    'JazzUpTempoSwing': 'Up Tempo Swing',
    'JazzUpTempoSwing2': 'Up Tempo Swing 2',
    # Pop
    'PopBluegrass': 'Bluegrass',
    'PopCountry': 'Country',
    'PopDisco': 'Disco',
    'PopFunk': 'Funk',
    'PopGlamFunk': 'Glam Funk',
    'PopHouse': 'House',
    'PopReggae': 'Reggae',
    'PopRnB': 'RnB',
    'PopRock': 'Rock',
    'PopRock128': 'Rock 12/8',
    'PopShuffle': 'Shuffle',
    'PopSlowRock': 'Slow Rock',
    'PopSmooth': 'Smooth',
    'PopSoul': 'Soul',
    'PopVirtualFunk': 'Virtual Funk',
    # Blues
    'BluesChicagoShuffle': 'Chicago Shuffle',
    'BluesFlatTire': 'Flat Tire',
    'BluesFunky': 'Funky',
    'BluesGospel': 'Gospel',
    'BluesLucille': 'Lucille',
    'BluesMoSlo': 'Mo-Slo',
    'BluesMuddy': 'Muddy',
    'BluesNola': 'Nola',
    'BluesShout': 'Shout',
    'BluesSloMo': 'Slo-Mo',
    'BluesStax': 'Stax',
    'BluesTexasRock': 'Texas Rock',
    # Brazilian
    'BrazilianAfoxe': 'Afoxe',
    'BrazilianBaiao': 'Baiao',
    'BrazilianBossaBallad': 'Bossa Ballad',
    'BrazilianBossaCha': 'Bossa Cha',
    'BrazilianBossaNova': 'Bossa Nova',
    'BrazilianMaracatu': 'Maracatu',
    'BrazilianPartidoAlto': 'Partido Alto',
    'BrazilianSamba': 'Samba',
    'BrazilianSambaBrush': 'Samba Brush',
    'BrazilianSambaFast': 'Samba Fast',
    'BrazilianSambaPercussion': 'Samba Percussion',
    # Salsa
    'SalsaCubaAfro68': 'Cuba: Afro 6/8',
    'SalsaCubaBolero': 'Cuba: Bolero',
    'SalsaCubaChaChaCha': 'Cuba: Cha Cha Cha',
    'SalsaCubaComparsa': 'Cuba: Comparsa',
    'SalsaCubaDanzon': 'Cuba: Danzon',
    'SalsaCubaGuajira': 'Cuba: Guajira',
    'SalsaCubaGuaracha': 'Cuba: Guaracha',
    'SalsaCubaMambo': 'Cuba: Mambo',
    'SalsaCubaMozambique': 'Cuba: Mozambique',
    'SalsaCubaRumbaGuaguanco': 'Cuba: Rumba Guaguanco',
    'SalsaCubaSonMontuno23': 'Cuba: Son Montuno 2–3',
    'SalsaCubaSonMontuno32': 'Cuba: Son Montuno 3–2',
    'SalsaCubaSongo': 'Cuba: Songo',
    'SalsaCubaTimba': 'Cuba: Timba',
    'SalsaDominicanRepublicMerengue': 'Dominican Republic: Merengue',
    'SalsaPuertoRicoBomba': 'Puerto Rico: Bomba',
    'SalsaPuertoRicoPlena': 'Puerto Rico: Plena',
    # Latin
    'LatinArgentinaTango': 'Argentina: Tango',
    'LatinBrazilBossaAcoustic': 'Brazil: Bossa Acoustic',
    'LatinBrazilBossaElectric': 'Brazil: Bossa Electric',
    'LatinBrazilSamba': 'Brazil: Samba',
    'LatinCubaBolero': 'Cuba: Bolero',
    'LatinCubaChaChaCha': 'Cuba: Cha Cha Cha',
    'LatinCubaSonMontuno23': 'Cuba: Son Montuno 2–3',
    'LatinCubaSonMontuno32': 'Cuba: Son Montuno 3–2',
}

# Classes with no visible display-name string in the 2025.10 binary.
# Names below are inferred from the class names and are marked
# displayNameSource="derived" in the JSON.
DERIVED_NAMES = {
    'JazzProSwingMediumUp': 'Pro Swing Medium Up',
    'JazzProSwingTwoFour': 'Pro Swing Two/Four',
    'BrazilianChoro': 'Choro',
    'BrazilianSambaFunk': 'Samba Funk',
    'BrazilianSambaPop': 'Samba Pop',
    'RnBSoulBallad': 'Soul Ballad',
    'RnBSoulFunkFreak': 'Soul Funk Freak',
    'RnBSoulFunkGetaway': 'Soul Funk Getaway',
    'RnBSoulFunkVirtuality': 'Soul Funk Virtuality',
    'RnBSoulSeptember': 'Soul September',
}


def slug(name):
    out = name.lower()
    for ch in (':', '/', '–', '—'):
        out = out.replace(ch, '-')
    out = re.sub(r'[^a-z0-9]+', '-', out).strip('-')
    return re.sub(r'-+', '-', out)


def camel_split(name):
    out = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', ' ', name)
    out = re.sub(r'(?<=[A-Z])(?=[A-Z][a-z])', ' ', out)
    return out


def derive_name(style):
    if style.startswith('RnBSoul'):
        return camel_split(style[len('RnBSoul'):])
    if style.startswith('Brazilian'):
        return camel_split(style[len('Brazilian'):])
    if style.startswith('Jazz'):
        return camel_split(style[len('Jazz'):])
    return camel_split(style)


def class_names():
    out = subprocess.run(['strings', '-a', '-n', '3', BINARY],
                         capture_output=True, text=True).stdout
    names = set()
    for m in re.finditer(r'_TtC8iRealPro\d+([A-Za-z][A-Za-z0-9_]*)', out):
        names.add(m.group(1))
    return names, out


def main():
    names, visible_text = class_names()
    raw = open(BINARY, 'rb').read()
    styles = sorted(
        n for n in names
        if any(n + s in names for s in ('Bass', 'Drums', 'Harmony', 'Harmony2'))
        and n != 'Instrument'
    )


    packs = []
    for pack_name, prefixes, purchasable, store_id in PACKS:
        members = []
        for style in styles:
            if not any(style.startswith(p) for p in prefixes):
                continue
            display = DISPLAY.get(style) or DERIVED_NAMES.get(style)
            derived = display is None or style in DERIVED_NAMES
            if display is None:
                display = derive_name(style)
            instruments = {}
            for kind, suffix in (('bass', 'Bass'), ('harmony', 'Harmony'),
                                 ('harmony2', 'Harmony2'), ('drums', 'Drums')):
                if style + suffix in names:
                    instruments[kind] = style + suffix
            demo = None
            if purchasable:
                fname = (f'{pack_name}-'
                         + display.replace(': ', '-').replace('/', '-').replace('–', '-')
                         + '.mid')
                if os.path.exists(os.path.join(RESOURCES, fname)):
                    demo = fname
            members.append({
                'id': slug(display),
                'name': display,
                'class': style,
                'instruments': instruments,
                'demoMidi': demo,
                'displayNameSource': (
                    'derived' if derived
                    else ('string-table' if display.encode('utf-8') in raw else 'mapping')),
            })
        pack_entry = {
            'id': slug(pack_name),
            'name': pack_name,
            'classes': prefixes,
            'purchasable': purchasable,
            'storeProductId': store_id,
            'displayNameSource': ('inferred' if pack_name == 'RnB'
                                  else 'string-table'),
            'styleCount': len(members),
            'styles': members,
        }
        if pack_name == 'RnB':
            pack_entry['notes'] = (
                'Pack name inferred from the RnBSoul class prefix. '
                'No visible RnB pack/style name table was found in the '
                '2025.10 binary, so these style names are derived.')
        packs.append(pack_entry)

    doc = {
        'app': {
            'name': 'iReal Pro',
            'version': '2025.10',
            'platform': 'macOS',
            'bundleId': 'com.massimobiolcati.irealbookmac',
            'binary': 'iReal Pro.app/Contents/MacOS/iReal Pro',
        },
        'extractedFrom': {
            'styleClasses': 'Swift class metadata (PlayerStyle subclasses with instrument subclasses)',
            'displayNames': 'app string tables, except entries marked displayNameSource=derived',
            'demos': 'bundled Resources/*.mid files (Blues/Brazilian/Salsa packs)',
            'packProductIds': 'numeric strings adjacent to pack names in the binary; inferred as store IDs',
            'derivedNames': 'displayNameSource=derived means the name came from the Swift class name; no visible string was found',
        },
        'packCount': len(packs),
        'styleCount': sum(p['styleCount'] for p in packs),
        'packs': packs,
    }
    with open(OUT, 'w') as f:
        json.dump(doc, f, indent=2)
        f.write('\n')
    print(f'wrote {OUT}: {doc["packCount"]} packs, {doc["styleCount"]} styles')
    for p in packs:
        derived = [s['name'] for s in p['styles']
                   if s['displayNameSource'] == 'derived']
        print(f'  {p["name"]:10s} {p["styleCount"]:2d} styles'
              + (f'  (derived names: {", ".join(derived)})' if derived else ''))


if __name__ == '__main__':
    main()
