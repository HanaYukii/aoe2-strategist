"""Bundled Chinese build orders with optional local media attachments."""
from i18n import tr, catalog_path, language
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from app_paths import app_data_dir

DATA_PATH = Path(__file__).resolve().parent / 'data' / 'builds.zh-TW.json'
PDF_NAME = 'Hera-2026-10-完整繁中攻略-台灣玩家用語.pdf'
STATE_PATH = app_data_dir() / 'builds.json'
MESO = {'aztecs', 'mayans', 'incas'}


def key(value):
    return re.sub(r'[^a-z]', '', value.lower())


# What the game's own maps play like, by the id in the recording. Maps left out suit no guide in the library.
MAP_KINDS = {
    **dict.fromkeys((9, 26, 27, 42, 71, 73, 74, 75, 84, 103, 150, 157, 161, 163, 167, 170, 177, 188, 190, 192, 216), 'open'),
    **dict.fromkeys((12, 29, 72, 154, 169, 189, 191, 195, 196, 206), 'closed'),
    **dict.fromkeys((10, 11, 19, 20, 23, 97, 98, 140, 165), 'water'),
    16: 'fortress',
}
# Guides written for one map only.
ONE_MAP = {'black-forest-fish-boom': (12, 196), 'lithuanians-four-lakes-fast-castle': (140,), 'burgundians-arena-relics': (29, 195)}


def map_kind(label, map_id=None):
    """The kind of map: by its id when the game's own map was played, by its name for a custom script."""
    if map_id is not None and map_id >= 0:
        return MAP_KINDS.get(map_id)
    label = label.lower()
    # Map names as each game language spells them: Hideout is 藏身之處／藏身之处, Fortress 要塞／堡垒.
    if any(s in label for s in ('競技場', '竞技场', 'arena', '黑森林', 'black forest', '避難所', '藏身之處', '藏身之处', 'hideout')):
        return 'closed'
    if any(s in label for s in ('阿拉伯', 'arabia', '陸地', '陆地', 'land')):
        return 'open'
    if any(s in label for s in ('堡壘', '堡垒', '要塞', 'fortress')):
        return 'fortress'
    return None  # Unknown/custom maps must not silently exclude builds.


@dataclass(frozen=True)
class Step:
    age: str
    allocation: str
    task: str
    wood: str
    food: str
    gold: str
    stone: str
    population: str


@dataclass(frozen=True)
class Build:
    index: int
    id: str
    title: str
    population: str
    civs: tuple
    map_type: str
    advanced: bool
    steps: tuple
    notes: str
    page: int
    video: Path | None
    pdf: Path | None

    starter: bool = False
    requires_cavalry: bool = False
    video_filename: str = ''
    recommended_civs: str = ''
    arrival: str = ''
    aliases: tuple[str, ...] = ()
    recommended_for: tuple[str, ...] = ()

    def compatibility(self, civ_key):
        civ_key = key(civ_key)
        if not civ_key:
            return 'unknown'
        if self.civs and civ_key not in self.civs:
            return 'other'
        if self.requires_cavalry and civ_key in MESO:
            return 'unavailable'
        if not self.civs and civ_key in {'chinese', 'mayans'}:
            return 'adjust'
        return 'ready'


class LibraryError(ValueError):
    pass


def read_catalog(data_path=None, *, lang=None):
    try:
        data = json.loads(Path(data_path or (DATA_PATH if (lang or language()) == 'tw' else catalog_path('builds', lang))).read_text(encoding='utf-8'))
        if data.get('schema_version') != 1 or not isinstance(data.get('builds'), list):
            raise ValueError('unsupported catalog')
        sheet_ids = set()
        build_ids = {b['id'] for b in data['builds']}
        for sheet in data.get('reference_sheets', []):
            if not all(isinstance(sheet.get(k), str) and sheet[k] for k in ('id', 'title', 'subtitle')):
                raise ValueError('invalid reference sheet')
            maps = sheet.setdefault('maps', [])
            note_ids = sheet.get('map_note_ids', [])
            if not isinstance(sheet.get('civ'), str) or any(
                    not isinstance(values, list) or not all(isinstance(value, str) and value for value in values)
                    for values in (maps, note_ids)):
                raise ValueError('invalid reference sheet')
            # A sheet for every civilization ('civ' empty) needs a map restriction.
            if (sheet['id'] in sheet_ids or not sheet.get('cards')
                    or not isinstance(sheet.get('build_ids'), list) or not (sheet['civ'] or maps or note_ids)):
                raise ValueError('invalid reference sheet')
            if sheet.get('era') not in (None, 'feudal', 'castle', 'imperial'):
                raise ValueError('invalid reference era')
            shortcut = sheet.get('shortcut')
            if shortcut is not None and (not isinstance(shortcut, dict) or
                    not all(isinstance(shortcut.get(k), str) and shortcut[k].strip() for k in ('id', 'label'))):
                raise ValueError('invalid reference shortcut')
            sheet_ids.add(sheet['id'])
            if any(i not in build_ids for i in sheet['build_ids']):
                raise ValueError('unknown reference build')
            for card in sheet['cards']:
                if not all(isinstance(card.get(k), str) and card[k] for k in ('title', 'body')):
                    raise ValueError('invalid reference card')
            for source in sheet.get('sources', []):
                if not isinstance(source.get('title'), str) or urlparse(source.get('url', '')).scheme != 'https':
                    raise ValueError('invalid reference source')
        for card in data.get('opening_cards', []):
            if (card.get('mode') not in (None, 'solo', 'team') or not isinstance(card.get('civ'), str) or not isinstance(card.get('title'), str) or not card['title'] or len(card['columns']) != 3
                    or not all(column['title'] and column['lines'] and all(len(line) == 2 and all(isinstance(part, str) and part for part in line) for line in column['lines'])
                               for column in card['columns'])
                    or not card['map_ids'] or not all(type(i) is int for i in card['map_ids'] + card.get('similar_ids', []))):
                raise ValueError('invalid opening card')
        for card in data.get('army_cards', []):
            if (card.get('mode') not in (None, 'solo', 'team') or not isinstance(card.get('civ'), str) or not card['civ'] or not card['map_ids'] or not card['pages']
                    or not all(type(i) is int for i in card['map_ids'] + card.get('similar_ids', []))
                    or not all(page['age'] and page['title'] and 1 <= len(page['columns']) <= 3
                               and all(column['title'] and column['lines'] and all(len(line) == 2 and all(isinstance(part, str) and part for part in line) for line in column['lines'])
                                       for column in page['columns'])
                               for page in card['pages'])):
                raise ValueError('invalid army card')
        return data
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as exc:
        raise LibraryError(tr('內建流程資料無法讀取，請重新下載完整版本。')) from exc


def media_file(directory, filename):
    """Resolve only the known file names inside the optional media directory."""
    if not directory or not filename or Path(filename).name != filename or '/' in filename or '\\' in filename:
        return None
    try:
        root = Path(directory).expanduser().resolve()
        for parent in (root, root / 'Hera-會員流程影片'):
            candidate = (parent / filename).resolve()
            if candidate.is_relative_to(root) and candidate.is_file():
                return candidate
    except (OSError, ValueError, RuntimeError):
        pass  # An unavailable optional drive cannot disable the bundled guide.
    return None


def load_library(media_dir=None, *, data_path=None, lang=None):
    """Always read bundled steps. Missing optional videos/PDF never hide builds."""
    data = read_catalog(data_path, lang=lang)
    builds, ids, indices = [], set(), set()
    try:
        for item in data['builds']:
            if not isinstance(item['index'], int) or item['index'] <= 0:
                raise ValueError('invalid index')
            if item['id'] in ids or item['index'] in indices:
                raise ValueError('duplicate build')
            ids.add(item['id'])
            indices.add(item['index'])
            for field in ('id', 'title', 'population'):
                if not isinstance(item[field], str) or not item[field]:
                    raise ValueError('missing text')
            if not isinstance(item['notes'], str):
                raise ValueError('invalid notes')
            for field in ('aliases', 'recommended_for'):
                values = item.get(field, [])
                if not isinstance(values, list) or any(not isinstance(s, str) or not s.strip() for s in values):
                    raise ValueError(f'invalid {field}')
            if item['map_type'] not in {'open', 'closed', 'water', 'fortress'}:
                raise ValueError('invalid map')
            if not isinstance(item['civs'], list) or not all(isinstance(c, str) for c in item['civs']):
                raise ValueError('invalid civilizations')
            for field in ('starter', 'advanced', 'requires_cavalry'):
                if not isinstance(item[field], bool):
                    raise ValueError('invalid flag')
            steps = tuple(Step(**step) for step in item['steps'])
            if not steps or any(not step.task or not step.age or not all(isinstance(v, str) for v in vars(step).values()) for step in steps):
                raise ValueError('invalid steps')
            filename = item.get('video_filename', '')
            builds.append(Build(
                index=item['index'], id=item['id'], title=item['title'], population=item['population'],
                civs=tuple(item['civs']), map_type=item['map_type'], advanced=item['advanced'],
                steps=steps, notes=item['notes'], page=item['page'],
                video=media_file(media_dir, filename),
                pdf=media_file(media_dir, PDF_NAME) if item['page'] > 0 else None,
                starter=item['starter'], requires_cavalry=item['requires_cavalry'], video_filename=filename,
                recommended_civs=item.get('recommended_civs', ''), arrival=item.get('arrival', ''),
                aliases=tuple(item.get('aliases', [])), recommended_for=tuple(item.get('recommended_for', []))))
        if not builds:
            raise ValueError('empty catalog')
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise LibraryError(tr('內建流程資料不完整，請重新下載完整版本。')) from exc
    return builds


def default_order(builds, civ_key='', favorites=()):
    """A civilization's recommendations before the user orders them: old favorites, its own
    builds, then the general starters. Advanced and adjusted openings wait in the full list."""
    result = []

    def preferred(build):
        return bool(build.civs and civ_key) or key(civ_key) in build.recommended_for

    for b in builds:
        compatibility = b.compatibility(civ_key)
        if compatibility in {'other', 'unavailable'}:
            continue
        if b.id not in favorites and (compatibility == 'adjust' or b.advanced or not (b.starter or preferred(b))):
            continue
        result.append(b)
    return sorted(result, key=lambda b: (b.id not in favorites, not preferred(b), not b.starter, b.index))


def search_builds(builds, civ_key='', query=''):
    """Search titles, population and common names without adding duplicate library rows."""
    terms = query.casefold().replace('＋', '+').strip()
    if language() == 'en':
        terms = terms.replace('maa', 'men-at-arms').replace('fc', 'fast castle')
    else:  # the Simplified guides use the mainland name of the Man-at-Arms
        terms = terms.replace('maa', '武士' if language() == 'zh' else '裝甲').replace('fc', '直城')
    found = [b for b in builds if terms in ' '.join((b.title, b.population, *b.aliases)).casefold().replace('＋', '+')]
    return sorted(found, key=lambda b: (b.compatibility(civ_key) in {'other', 'unavailable'}, b.index))


def sheets_for(sheets, civ_key='', build=None, map_label='', *, map_note_id=None):
    """The sheets for a match: the civilization's own, those for `build` first, then the ones for
    every civilization on this map. Map restrictions use names or recognized map-note IDs.
    Without a civilization, only a sheet for the build counts as its own."""
    civ, label = key(civ_key), map_label.casefold()

    def linked(sheet):
        return build is not None and build.id in sheet['build_ids']

    def on_map(sheet):
        note_ids = sheet.get('map_note_ids', [])
        return (not note_ids or map_note_id in note_ids) and (
            not sheet['maps'] or any(word.casefold() in label for word in sheet['maps']))
    own = [s for s in sheets if s['civ'] and (s['civ'] == civ if civ else linked(s)) and on_map(s)]
    return sorted(own, key=lambda s: not linked(s)) + [s for s in sheets if not s['civ'] and on_map(s)]


def for_mode(cards, mode):
    """The cards that hold for this kind of game ('solo' or 'team'), one made for it before one made for both."""
    return sorted((c for c in cards if c.get('mode') in (None, mode)), key=lambda c: c.get('mode') is None)


def opening_card(cards, civ_key='', map_id=None, mode='solo'):
    """(card, exact): the civilization's own opening on this map, else the map's default for everyone, else the
    default of a map that plays alike (exact is False). Never another civilization's card or one for another
    kind of map: (None, False) when nothing fits."""
    if map_id is None:
        return None, False
    civ, cards = key(civ_key), for_mode(cards, mode)
    for owner in filter(None, (civ, '*')):
        for card in cards:
            if (key(card['civ']) or '*') == owner and map_id in card['map_ids']:
                return card, True
    return next((c for c in cards if not c['civ'] and map_id in c.get('similar_ids', [])), None), False


def army_card(cards, civ_key='', map_id=None, mode='solo'):
    """(card, exact): the usual armies of this civilization on this map, or on the map it plays like (exact is
    False). There is no card for everyone: armies belong to a civilization."""
    own = [c for c in for_mode(cards, mode) if key(c['civ']) == key(civ_key)] if map_id is not None else []
    card = next((c for c in own if map_id in c['map_ids']), None)
    return (card, True) if card else (next((c for c in own if map_id in c.get('similar_ids', [])), None), False)


def opening_for(builds, map_label='', map_id=None, *, everything=(), first=None):
    """The build to open for a match, or None when no guide suits the map.

    `builds` are the recommended ones in order; `first` is the id the opening card goes with. When the recommended
    list has nothing for this kind of map, `everything` playable is searched, a civilization's own builds first.
    Explicit per-match picks are handled by the caller before this fallback.
    """
    kind = map_kind(map_label, map_id)
    arena = map_id in ONE_MAP['burgundians-arena-relics'] if map_id is not None else any(
        word in map_label.casefold() for word in ('arena', '競技場', '竞技场'))
    named = first or ('burgundians-arena-relics' if arena else None)
    found = next((b for b in (*builds, *everything) if b.id == named), None)
    if found is not None:
        return found

    def suits(build):
        return kind is not None and build.map_type == kind and (build.id not in ONE_MAP or map_id in ONE_MAP[build.id])
    spare = sorted((b for b in everything if not b.advanced), key=lambda b: not b.civs)
    return next((b for b in (*builds, *spare) if suits(b)), None)


class LibraryState:
    """Each civilization's recommended builds in the user's own order."""
    def __init__(self, path=STATE_PATH):
        self.path = Path(path)
        try:
            self.data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(self.data, dict):
                self.data = {}
        except (OSError, ValueError):
            self.data = {}
        for field in ('favorites', 'order', 'removed'):
            if not isinstance(self.data.get(field), dict):
                self.data[field] = {}
        self.data.pop('positions', None)  # reading marks now last one game, not across launches

    def ids(self, field, civ_key):
        ids = self.data[field].get(key(civ_key), [])
        return [i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []

    def favorites(self, civ_key):
        """Stars from older versions; they only lead the default order now."""
        return self.ids('favorites', civ_key)

    def recommended(self, builds, civ_key):
        """The user's order, then any default they never removed (such as a newly bundled build)."""
        by_id = {b.id: b for b in builds}
        removed = set(self.ids('removed', civ_key))
        defaults = [b.id for b in default_order(builds, key(civ_key), self.favorites(civ_key)) if b.id not in removed]
        return [by_id[i] for i in dict.fromkeys(self.ids('order', civ_key) + defaults) if i in by_id]

    def move(self, builds, civ_key, build_id, offset):
        ids = [b.id for b in self.recommended(builds, civ_key)]
        if build_id in ids:
            here = ids.index(build_id)
            ids.insert(max(0, min(len(ids) - 1, here + offset)), ids.pop(here))
            self.store(builds, civ_key, ids)

    def add(self, builds, civ_key, build_id):
        ids = [b.id for b in self.recommended(builds, civ_key)]
        self.store(builds, civ_key, ids if build_id in ids else ids + [build_id])

    def remove(self, builds, civ_key, build_id):
        self.store(builds, civ_key, [b.id for b in self.recommended(builds, civ_key) if b.id != build_id])

    def store(self, builds, civ_key, ids):
        """Keep the whole list; a default left out of it stays out."""
        defaults = [b.id for b in default_order(builds, key(civ_key), self.favorites(civ_key))]
        self.data['order'][key(civ_key)] = ids
        self.data['removed'][key(civ_key)] = [i for i in defaults if i not in ids]
        self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(self.path)
