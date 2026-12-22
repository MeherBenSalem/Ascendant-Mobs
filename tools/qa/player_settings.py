#!/usr/bin/env python3
"""QA for the 3.4 settings, driven over RCON with the QA client online (it really clicks the bed):

  python3 tools/qa/run_all.py 26.3 fabric --script player_settings.py

- companions: tamed animals and golems follow the monsters' level up and down, wild ones do not, off means off;
- players.match_level: mobs get the player's level itself, outside the dimension's band too;
- hunters_moon.prevent_sleep: the bed sets the spawn point but nobody sleeps, also at dusk before the moon has risen.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from client import PLAYER, Session  # noqa: E402

FAILURES = []
OWNER = '[I;%d,%d,%d,%d]' % struct.unpack('>4i', uuid.UUID('35ddc670-85bb-3ccd-9416-7e1a75745779').bytes)
COMPANION = 128


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{str(detail)[:400]}]' if detail and not ok else ''), flush=True)
    if not ok:
        FAILURES.append(name)


def last_number(text, default=None):
    found = re.findall(r'-?\d+(?:\.\d+)?', text)
    return float(found[-1]) if found else default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--mc', default='26')
    ap.add_argument('--out', default='/tmp/remnants-qa/shots')
    args = ap.parse_args()
    modern = args.mc.startswith('26')
    legacy_attributes = args.mc in ('1.20.1', '1.21.1')
    levels_file = Path(args.run_dir) / 'config' / 'remnant_mobs' / 'levels.json'
    s = Session()
    c, wait = s.cmd, s.wait

    def config(band=(1, 60), **keys):
        """Writes levels.json (missing keys come back as defaults) and reloads it."""
        value = {'spread': 0, 'dimensions': {'minecraft:overworld': {'min': band[0], 'max': band[1]}}, 'players': {'source': 'none'}}
        value.update(keys)
        levels_file.write_text(json.dumps(value), encoding='utf-8')
        out = c('remnants reload')
        check('reload', 'Reloaded' in out, out)

    def data(tag):
        found = re.search(r'"remnant_mobs:data\|([^"]+)"', c(f'data get entity @e[tag={tag},limit=1] Tags'))
        return found.group(1).split('|') if found else None

    def max_health(tag):
        name = 'minecraft:generic.max_health' if legacy_attributes else 'minecraft:max_health'
        return last_number(c(f'attribute @e[tag={tag},limit=1] {name} get'), -1)

    def health(tag):
        return last_number(c(f'data get entity @e[tag={tag},limit=1] Health'), -1)

    def threat():
        out = c('execute in minecraft:overworld positioned 10 121 10 run remnants threat')
        return int(last_number(out.split('Threat here:')[1].split('(')[0])), out

    # A closed, lit test box: no natural spawns, a still clock.
    c('gamerule spawn_mobs false' if modern else 'gamerule doMobSpawning false')
    c('gamerule advance_time false' if modern else 'gamerule doDaylightCycle false')
    c('gamerule advance_weather false' if modern else 'gamerule doWeatherCycle false')
    c('weather clear')
    c('time set 6000')
    c('setworldspawn 0 80 0')
    c('forceload add 0 0 48 48')
    c('fill 0 120 0 40 120 40 minecraft:sea_lantern')
    c('fill 0 121 0 40 130 40 minecraft:air')
    c('fill 0 126 0 40 126 40 minecraft:stone')
    c('kill @e[type=!minecraft:player]')
    c(f'gamemode creative {PLAYER}')
    s.tp(20, 121, 36, 180, 0)
    wait(4)

    # --- companions --------------------------------------------------------------------------------------------
    config(band=(30, 60))
    where = {'qa_wolf': (4, 4), 'qa_horse': (8, 4), 'qa_golem': (12, 4), 'qa_wild': (16, 4), 'qa_cow': (20, 4), 'qa_snow': (24, 4)}
    for tag, kind, extra in [('qa_wolf', 'wolf', f',Owner:{OWNER},Sitting:1b'), ('qa_horse', 'horse', f',Tame:1b,Owner:{OWNER}'),
                             ('qa_golem', 'iron_golem', ''), ('qa_wild', 'wolf', ''), ('qa_cow', 'cow', ''), ('qa_snow', 'snow_golem', '')]:
        x, z = where[tag]
        out = c(f'summon minecraft:{kind} {x} 121 {z} {{NoAI:1b,PersistenceRequired:1b,Tags:["{tag}"]{extra}}}')
        check(f'{tag} summoned', 'Summoned' in out, out)
    wait(7)
    companions = ('qa_wolf', 'qa_horse', 'qa_golem', 'qa_snow')
    check('companions off: nobody is leveled', all(data(t) is None for t in where), {t: data(t) for t in where})
    base = {t: max_health(t) for t in companions}

    def follows(name, wanted):
        for t in companions:
            d = data(t)
            check(f'{name}: {t} is level {wanted}', d is not None and int(d[0]) == wanted and d[1] == 'common' and d[2] == ''
                  and int(d[4]) == COMPANION, d)
            expected = base[t] * (1 + 0.06 * wanted)
            check(f'{name}: {t} has the health of its level', abs(max_health(t) - expected) < 0.05, f'{max_health(t)} vs {expected}')

    config(band=(30, 60), companions={'enabled': True})
    wait(7)
    level, out = threat()
    check('threat is the raised band', level >= 30, out)
    follows('companions on', level)
    check('full health stays full', abs(health('qa_golem') - max_health('qa_golem')) < 0.05, health('qa_golem'))
    check('wild animals stay as they are', data('qa_wild') is None and data('qa_cow') is None, [data('qa_wild'), data('qa_cow')])
    out = c('remnants inspect @e[tag=qa_wolf,limit=1]')
    check('inspect says companion', 'Companion' in out, out)
    c(f'data modify entity @e[tag=qa_golem,limit=1] Health set value {max_health("qa_golem") / 2:.1f}f')
    config(band=(10, 60), companions={'enabled': True})
    wait(7)
    lower, _ = threat()
    check('threat went down', lower < level, lower)
    follows('calmer place', lower)
    check('half health stays half', abs(health('qa_golem') / max_health('qa_golem') - 0.5) < 0.02, f'{health("qa_golem")} of {max_health("qa_golem")}')
    config(band=(10, 60), companions={'enabled': True, 'level_share': 0.5})
    wait(7)
    follows('half share', max(1, int(lower * 0.5 + 0.5)))
    config(band=(10, 60), companions={'enabled': True, 'golems': False})
    wait(7)
    check('golems left out', data('qa_golem') is None and data('qa_snow') is None and abs(max_health('qa_golem') - base['qa_golem']) < 0.05, data('qa_golem'))
    check('the wolf still follows', data('qa_wolf') is not None, data('qa_wolf'))
    config(band=(10, 60))
    wait(7)
    check('switched off: everyone back to normal', all(data(t) is None and abs(max_health(t) - base[t]) < 0.05 for t in companions),
          {t: (data(t), max_health(t)) for t in companions})
    c('kill @e[type=!minecraft:player]')

    # --- players.match_level -----------------------------------------------------------------------------------
    def zombie(name, wanted):
        c('summon minecraft:zombie 20 121 28 {NoAI:1b,Tags:["qa_zombie"]}')
        wait(1.5)
        d = data('qa_zombie')
        check(name, d is not None and int(d[0]) == wanted, f'{d}, wanted {wanted}')
        c('kill @e[type=minecraft:zombie]')

    match = {'source': 'vanilla', 'mode': 'nearest', 'match_level': True}
    c(f'xp set {PLAYER} 25 levels')
    config(players=match)
    zombie('player level 25: the mob is level 25', 25)
    out = c('execute positioned 20 121 30 run remnants threat')
    check('threat explains the match', 'monsters match them' in out and 'level 25 to 25' in out, out)
    c(f'xp set {PLAYER} 80 levels')
    zombie('player level 80: above the band (60)', 80)
    c(f'xp set {PLAYER} 5 levels')
    config(band=(30, 60), players=match)
    zombie('player level 5: below the band (30)', 5)
    c(f'xp set {PLAYER} 80 levels')
    config(players={**match, 'match_max': 50})
    zombie('match_max 50 is the ceiling', 50)
    c(f'xp set {PLAYER} 25 levels')
    config(players=match)
    c('remnants moon start')
    zombie("the Hunter's Moon still adds 5", 30)
    c('remnants moon stop')
    config(players={**match, 'match_level': False, 'weight': 0})
    out = c('execute positioned 20 121 30 run remnants threat')
    plain = int(last_number(out.split('Threat here:')[1].split('(')[0]))
    zombie('switched off: the level of the place', plain)
    check('...which is not the player\'s', plain != 25, plain)

    # --- hunters_moon.prevent_sleep ------------------------------------------------------------------------------
    def bed(x):
        c(f'setblock {x} 121 31 minecraft:red_bed[facing=south,part=head]')
        c(f'setblock {x} 121 30 minecraft:red_bed[facing=south,part=foot]')
        there = c(f'execute if block {x} 121 30 minecraft:red_bed')
        check(f'bed at {x}', 'passed' in there.lower(), there)

    def use_bed(x, evidence):
        """Right-clicks the bed at x until evidence() shows the game took the click (the first ones can be lost to the
        window grabbing the mouse), at most six times."""
        s.tp(x + 0.5, 121, 28.5, facing=(x + 0.5, 121.45, 30.5))
        wait(1)
        for attempt in range(6):
            s.hold(3, 0.15)
            wait(1)
            if evidence():
                return True
        shot = s.shot(Path(args.out) / f'bed-{x}-not-used.png')
        small = subprocess.run(['convert', str(shot), '-resize', '640x', '-quality', '50', 'jpg:-'], capture_output=True).stdout
        print(f'BEGIN SHOT bed-{x}\n{base64.encodebytes(small).decode()}END SHOT', flush=True)
        for w in subprocess.run(['xdotool', 'search', '--name', '.*'], env=s.env, capture_output=True, text=True).stdout.split():
            print('window', w, subprocess.run(['xdotool', 'getwindowname', w, 'getwindowgeometry', w], env=s.env, capture_output=True,
                                              text=True).stdout.replace('\n', ' '), 'used' if w == s.window() else '', flush=True)
        check(f'the click reached the bed at {x}', False)
        return False

    def sleeping():
        return (last_number(c(f'data get entity {PLAYER} SleepTimer'), 0) or 0) > 0

    def spawn_x():
        if modern:
            found = re.search(r'pos: \[I; ?(-?\d+)', c(f'data get entity {PLAYER} respawn'))
            return int(found.group(1)) if found else None
        return last_number(c(f'data get entity {PLAYER} SpawnX'))

    for x in (4, 12, 20, 28):
        bed(x)
    c(f'gamemode survival {PLAYER}')
    c('time set 18000')
    never = {'chance': 0}
    config(hunters_moon=never)
    c('remnants moon start')
    check('setting off: sleeping works under the moon', use_bed(4, sleeping))
    wait(6)  # Everybody asleep for five seconds: the night ends and the player gets up.
    c('time set 18000')
    c('remnants moon start')
    config(hunters_moon={**never, 'prevent_sleep': True})
    check('the bed sets the spawn point under the moon', use_bed(12, lambda: spawn_x() == 12), spawn_x())
    check('setting on: ...but nobody sleeps', not sleeping())
    c('remnants moon stop')
    check('setting on, no moon: sleeping works', use_bed(20, sleeping))
    out = c('remnants moon start')
    wait(0.5)
    check('a rising moon wakes sleepers', not sleeping(), out)
    c('remnants moon stop')
    # Dusk of the next full moon (day 8): beds work from 12542, the moon used to be rolled for at 13000 only.
    config(hunters_moon={'chance': 1, 'prevent_sleep': True})
    c(f'time set {8 * 24000 + 12600}')
    wait(2)
    check('dusk: no moon yet', 'No Hunter' in c('remnants moon'), c('remnants moon'))
    use_bed(28, lambda: spawn_x() == 28)
    check('dusk: the bed finds out about the moon', not sleeping() and 'is up' in c('remnants moon'), c('remnants moon'))
    c('remnants moon stop')

    c('time set 6000')
    levels_file.write_text('{}', encoding='utf-8')
    c('remnants reload')
    print(f'\n{len(FAILURES)} failure(s)' + (': ' + ', '.join(FAILURES) if FAILURES else ''))
    sys.exit(1 if FAILURES else 0)


if __name__ == '__main__':
    main()
