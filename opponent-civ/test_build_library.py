"""Local library parsing, eligibility and persistence without membership assets."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from build_library import (DATA_PATH, MAP_KINDS, LibraryError, LibraryState, default_order, load_library, map_kind, media_file,
                           army_card, opening_card, opening_for, read_catalog, search_builds, sheets_for)


def write_fixture(directory):
    data = read_catalog()
    data['builds'] = [b for b in data['builds'] if b['index'] <= 40]
    # Keep legacy UI fixtures stable; bundled defaults are tested separately.
    data['reference_sheets'] = [s for s in data['reference_sheets'] if s['id'] != 'burgundians-arena-boom']
    next(s for s in data['reference_sheets'] if s['id'] == 'burgundians-arena-castle')['build_ids'] = ['hera-2026-10-15', 'hera-2026-10-16']
    for sheet in data['reference_sheets']:
        sheet['build_ids'] = [i for i in sheet['build_ids'] if i != 'burgundians-arena-relics']
    for item in data['builds']:
        item.pop('recommended_for', None)
        item['title'] = f"測試流程 {item['index']}"
        item['notes'] = '測試筆記'
        item['steps'] = [dict(age='黑暗' if n < 12 else '封建', allocation='1', task=f'測試步驟 {n}',
                              wood='4', food='10', gold='2', stone='0', population=str(n+1)) for n in range(30)]
    path = directory / 'builds.json'
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    return path


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.catalog = write_fixture(self.directory)
        self.builds = load_library(data_path=self.catalog)

    def test_parse_complete_guide_and_reject_partial(self):
        self.assertEqual(len(self.builds), 40)
        self.assertEqual(self.builds[32].page, 47)
        self.assertEqual(self.builds[0].steps[0].wood, '4')
        data = read_catalog(self.catalog)
        data['builds'][0]['steps'] = []
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            load_library(data_path=self.catalog)

    def test_civilization_defaults_and_unavailable_cavalry(self):
        self.assertEqual([b.index for b in default_order(self.builds, 'Romans')], [33, 1, 2, 15, 22])
        self.assertNotIn(2, [b.index for b in default_order(self.builds, 'Mayans')])
        self.assertEqual(self.builds[0].compatibility('Mayans'), 'adjust')
        self.assertEqual([b.index for b in default_order(self.builds, '')], [1, 2, 15, 22])

    def test_opening_suits_the_map_and_search_covers_everything(self):
        burgundian = default_order(self.builds, 'Burgundians')
        self.assertEqual(opening_for(burgundian, '競技場').index, 15)
        self.assertEqual(opening_for(burgundian, '阿拉伯').index, 1)
        self.assertIsNone(opening_for(burgundian, '自訂地圖'))  # unknown map: no guess
        self.assertIsNone(opening_for(burgundian, '堡壘'))      # nothing recommended suits
        self.assertEqual(opening_for(burgundian, '堡壘', everything=self.builds).index, 18)  # so the library is searched
        # The id decides on the game's own maps: Nomad has no guide, Four Lakes is fished, whatever the name says.
        self.assertIsNone(opening_for(burgundian, '阿拉伯', 33, everything=self.builds))
        self.assertEqual(opening_for(burgundian, '四座湖泊', 140, everything=self.builds).index, 21)
        self.assertEqual(opening_for(burgundian, '要塞', 16, first='hera-2026-10-16', everything=self.builds).index, 16)
        self.assertIsNone(opening_for([], '阿拉伯'))
        self.assertEqual([b.index for b in search_builds(self.builds, query='流程 33')], [33])
        everything = search_builds(self.builds, 'Romans')
        self.assertEqual(len(everything), 40)
        other = [b.compatibility('Romans') in {'other', 'unavailable'} for b in everything]
        self.assertEqual(other, sorted(other))  # playable builds first

    def test_opening_card_never_borrows_another_civilization_or_map(self):
        cards = read_catalog()['opening_cards']
        ids = {b.id for b in load_library(self.directory/'none')}
        self.assertFalse([c['title'] for c in cards if c.get('build_id') and c['build_id'] not in ids])
        own = [(c['civ'], i, c.get('mode')) for c in cards for i in c['map_ids']]
        self.assertEqual(len(own), len(set(own)))  # one card per civilization and map
        for civ in ('', 'romans', 'burgundians', 'chinese', 'spanish', 'vietnamese', 'khmer', 'italians', 'britons'):
            for map_id in (*MAP_KINDS, 33, 77, 149, 999, None):
                card, exact = opening_card(cards, civ, map_id)
                if card is None:
                    continue
                self.assertIn(card['civ'], ('', civ))
                self.assertIn(map_id, card['map_ids'] if exact else card['similar_ids'])
                if not exact:
                    self.assertEqual({map_kind('', map_id)}, {map_kind('', i) for i in card['map_ids']})
        for map_id in (9, 216, 29, 33, 77, 149, 140, 16, 12, 74, 154):  # the maps people play have a default for everyone
            self.assertTrue(opening_card(cards, 'britons', map_id)[1], map_id)
        for civ in ('vietnamese', 'khmer'):
            for map_id in (9, 29, 149, 140):
                self.assertEqual(opening_card(cards, civ, map_id)[0]['civ'], civ)
        self.assertEqual(opening_card(cards, 'burgundians', 33)[0]['civ'], '')  # their own Nomad card is for team games
        self.assertEqual(opening_card(cards, 'britons', None), (None, False))

    def test_a_card_for_team_games_is_not_shown_in_a_duel(self):
        both, duel, team = ({'civ': 'khmer', 'map_ids': [9], 'title': t, **m} for t, m in (('both', {}), ('duel', {'mode': 'solo'}), ('team', {'mode': 'team'})))
        for pick in (opening_card, army_card):
            self.assertIs(pick([both, team], 'khmer', 9, 'team')[0], team)
            self.assertIs(pick([both, team], 'khmer', 9, 'solo')[0], both)
            self.assertIs(pick([team, duel], 'khmer', 9)[0], duel)
            self.assertEqual(pick([team], 'khmer', 9, 'solo'), (None, False))

    def test_armies_belong_to_one_civilization_and_one_map(self):
        cards = read_catalog()['army_cards']
        own = [(c['civ'], i, c.get('mode')) for c in cards for i in c['map_ids']]
        self.assertEqual(len(own), len(set(own)))
        for civ in ('romans', 'burgundians', 'chinese', 'spanish', 'vietnamese', 'khmer', 'italians'):
            arabia, arena = army_card(cards, civ, 9), army_card(cards, civ, 29)
            self.assertTrue(arabia[1] and arena[1], civ)
            self.assertIsNot(arabia[0], arena[0])
            for card, _ in (arabia, arena):
                self.assertEqual(card['civ'], civ)
                self.assertEqual(len(card['pages']), 3)
                for page in card['pages']:  # two ways to play each age, or the title says why there is one
                    self.assertTrue(len(page['columns']) >= 2 or '其他打法' in page['title'], page['title'])
            self.assertEqual(army_card(cards, civ, 71), (arabia[0], False))  # a map that plays alike
            for map_id in (140, 149, None):
                self.assertEqual(army_card(cards, civ, map_id), (None, False))
            self.assertEqual(army_card(cards, civ, 33), (None, False))
            nomad, same = army_card(cards, civ, 33, 'team')  # counted in team games only
            self.assertEqual((same, bool(nomad)), (civ != 'vietnamese',) * 2)
        self.assertEqual(army_card(cards, 'britons', 9), (None, False))
        self.assertEqual(army_card(cards, '', 9), (None, False))

    def test_recommended_order_is_per_civilization_and_restores(self):
        state = LibraryState(self.directory/'state.json')
        def order(civ, source=state):
            return [b.index for b in source.recommended(self.builds, civ)]
        self.assertEqual(order('Burgundians'), [1, 2, 15, 22])
        for _ in range(2):
            state.move(self.builds, 'Burgundians', self.builds[21].id, -1)
        state.move(self.builds, 'Burgundians', self.builds[0].id, -1)  # already first: stays
        self.assertEqual(order('Burgundians'), [1, 22, 2, 15])
        state.remove(self.builds, 'Burgundians', self.builds[1].id)
        state.add(self.builds, 'Burgundians', self.builds[4].id)
        loaded = LibraryState(state.path)
        self.assertEqual(order('burgundians', loaded), [1, 22, 15, 5])  # a removed default stays out
        self.assertEqual(order('Romans', loaded), [33, 1, 2, 15, 22])
        state.add(self.builds, 'Burgundians', self.builds[1].id)
        self.assertEqual(order('Burgundians'), [1, 22, 15, 5, 2])
        state.data['order']['britons'] = [self.builds[21].id]  # saved before the other defaults existed
        self.assertEqual(order('Britons'), [22, 1, 2, 15])
        state.data['favorites']['romans'] = [self.builds[30].id]  # a star from an older version leads
        self.assertEqual(order('Romans')[0], 31)

    def test_bundled_content_is_complete_without_media(self):
        builds = load_library(self.directory/'does-not-exist')
        self.assertEqual(len(builds), 45)
        self.assertEqual(sum(len(b.steps) for b in builds), 1006)
        self.assertFalse([b for b in read_catalog()['builds'] if 'video_url' in b])  # no member video links
        self.assertTrue(all(b.video is None and b.pdf is None for b in builds))
        self.assertIn('動物配置', read_catalog()['overview'])

    def test_burgundians_arena_defaults_to_relic_control(self):
        for lang in ('tw', 'en'):
            builds = load_library(lang=lang)
            ordered = default_order(builds, 'burgundians')
            self.assertEqual(opening_for(ordered, 'Arena').id, 'burgundians-arena-relics')
            self.assertIn('hera-2026-10-15', [b.id for b in ordered])
            self.assertEqual(opening_for(list(reversed(ordered)), 'Arena').id, 'burgundians-arena-relics')
            sheets = read_catalog(lang=lang)['reference_sheets']
            linked = sheets_for(sheets, 'burgundians', opening_for(ordered, 'Arena'), 'Arena')
            self.assertEqual(linked[0]['id'], 'burgundians-arena-castle')
            self.assertIn('burgundians-arena-boom', [s['id'] for s in linked])
            boom = next(b for b in builds if b.id == 'hera-2026-10-15')
            self.assertEqual(sheets_for(sheets, 'burgundians', boom, 'Arena')[0]['id'], 'burgundians-arena-boom')
            without_relics = [b for b in ordered if b.id != 'burgundians-arena-relics']
            self.assertEqual(opening_for(without_relics, 'Arena').id, boom.id)
            self.assertNotEqual(opening_for(default_order(builds, 'romans'), 'Arena').id, 'burgundians-arena-relics')

    def test_notes_may_be_empty_when_guidance_is_in_steps(self):
        data = read_catalog(self.catalog)
        data['builds'][0]['notes'] = ''
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        self.assertEqual(load_library(data_path=self.catalog)[0].notes, '')
        data['builds'][0]['notes'] = None
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            load_library(data_path=self.catalog)

    def test_sheets_for_a_match_by_civilization_build_and_map(self):
        sheets = read_catalog(self.catalog)['reference_sheets']
        def ids(civ, index=None, map_label=''):
            build = self.builds[index - 1] if index else None
            return [s['id'] for s in sheets_for(sheets, civ, build, map_label)]
        self.assertEqual(ids('Britons', 1, '競技場'), ['arena-castle-drop'])  # every civilization, on Arena only
        self.assertEqual(ids('Britons', 1, 'Arena 2'), ['arena-castle-drop'])
        self.assertEqual(ids('Britons', 15, '阿拉伯'), ['arabia-numbers'])  # the Burgundian sheet for build 15 is not theirs
        self.assertEqual(ids('Britons', 15, '遊牧'), [])
        self.assertEqual(ids('Romans', 33, '阿拉伯')[:2], ['romans-opening', 'romans-feudal'])  # what comes first in the game opens first
        self.assertEqual(ids('Chinese', 7, '阿拉伯沙漠'), ['chinese-arabia', 'arabia-numbers'])
        self.assertEqual(ids('Burgundians', 15, '競技場'), ['burgundians-arena-castle', 'burgundians-arena-opening', 'burgundians-arena-defense', 'burgundians-arena-tower-defense', 'arena-castle-drop'])
        self.assertEqual(ids('Romans', 1, ''), ['romans-vs-archers', 'romans-vs-cavalry-archers', 'romans-vs-knights', 'romans-imperial'])  # openings need their map
        self.assertEqual(ids('', 16, '競技場'), ['burgundians-arena-castle', 'arena-castle-drop'])  # no civilization: the build's own
        self.assertEqual(ids('', 16, '阿拉伯'), ['arabia-numbers'])
        data = read_catalog(self.catalog)
        next(s for s in data['reference_sheets'] if s['id'] == 'arena-castle-drop')['maps'] = []  # a sheet for every civilization must name its maps
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            read_catalog(self.catalog)

    def test_reference_shortcuts_reject_malformed_actions(self):
        data = read_catalog(self.catalog)
        data['reference_sheets'][-1]['shortcut'] = {'id': 'castle-drop-defense', 'label': ''}
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            read_catalog(self.catalog)

    def test_reference_sheets_reject_unknown_build_links(self):
        data = read_catalog(self.catalog)
        data['reference_sheets'][0]['build_ids'] = ['missing-build']
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            read_catalog(self.catalog)

    def test_optional_media_uses_known_filename_without_a_manifest(self):
        folder = self.directory/'Hera-會員流程影片'
        folder.mkdir()
        filename = self.builds[0].video_filename
        (folder/filename).touch()
        builds = load_library(self.directory, data_path=self.catalog)
        self.assertEqual(builds[0].video, (folder/filename).resolve())
        self.assertIsNone(builds[1].video)
        self.assertIsNone(media_file(self.directory, '../outside.mp4'))
        self.assertIsNone(media_file(self.directory, r'..\outside.mp4'))

    def test_unreadable_optional_media_does_not_break_builtins(self):
        with patch('build_library.Path.resolve', side_effect=PermissionError('unavailable drive')):
            builds = load_library(self.directory)
        self.assertEqual(len(builds), 45)
        self.assertTrue(all(b.video is None for b in builds))

    def test_duplicate_ids_and_unsafe_links_are_rejected(self):
        data = read_catalog(self.catalog)
        data['builds'][1]['id'] = data['builds'][0]['id']
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            load_library(data_path=self.catalog)
        self.catalog = write_fixture(self.directory)
        data = read_catalog(self.catalog)
        data['reference_sheets'][0]['sources'][0]['url'] = 'file:///local-file'
        self.catalog.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaises(LibraryError):
            load_library(data_path=self.catalog)

    def test_missing_and_corrupt_state(self):
        path = self.directory/'state.json'
        path.write_text('{broken')
        self.assertEqual(LibraryState(path).favorites('Romans'), [])
        path.write_text('{"positions": {"a": {"row": 3}}, "favorites": [], "order": {"romans": "broken"}}')
        state = LibraryState(path)
        self.assertNotIn('positions', state.data)  # marks no longer outlive a game
        self.assertEqual(state.favorites('Romans'), [])
        self.assertEqual([b.index for b in state.recommended(self.builds, 'Romans')], [33, 1, 2, 15, 22])


if __name__ == '__main__':
    unittest.main()
