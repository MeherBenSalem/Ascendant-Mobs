#!/usr/bin/env python3
"""Server QA for the creeper explosion crash (Discord bug report, 7 Dec 2026), driven over RCON.

  python3 tools/qa/creeper_explosion.py --mc 26 [--port 25575] [--log 26.3/neoforge/runs/server/logs/latest.log]

A creeper sets itself dead before it explodes. Thornskin used to hit back at whoever damaged the mob, so a creeper
blowing up next to a Thornskin mob was hurt again while dead, and NeoForge 26.x stops the server for that
("It is invalid to have killed an entity during LivingDamageEvent.Pre"). This blows creepers up next to Thornskin
mobs and checks that the server stays up and the mobs took the blast.
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rcon import wait_for  # noqa: E402

FAILURES = []


def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{str(detail)[:400]}]' if detail and not ok else ''), flush=True)
    if not ok:
        FAILURES.append(name)


def health(text):
    found = re.findall(r'-?\d+(?:\.\d+)?', text.split(':')[-1]) if ':' in text else []
    return float(found[-1]) if found else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=25575)
    ap.add_argument('--mc', default='26')
    ap.add_argument('--log', default=None, help='server log to scan for a crash afterwards')
    args = ap.parse_args()
    modern = args.mc.startswith('26')
    r = wait_for(args.port)
    c = r.command

    # A closed, lit test box away from spawn: no natural spawns, no burning undead, no block damage.
    c('gamerule spawn_mobs false' if modern else 'gamerule doMobSpawning false')
    c('gamerule advance_time false' if modern else 'gamerule doDaylightCycle false')
    c('gamerule mob_griefing false' if modern else 'gamerule mobGriefing false')
    c('time set 6000')
    c('forceload add 0 0 48 48')
    c('fill 0 120 0 40 120 40 minecraft:sea_lantern')
    c('fill 0 121 0 40 130 40 minecraft:air')
    c('fill 0 126 0 40 126 40 minecraft:stone')
    c('kill @e[type=!minecraft:player]')
    time.sleep(4)

    # The Thornskin mob has to live through the blast, or Thornskin never gets to hit back: high level, creeper a few
    # blocks away (further for the charged one).
    rounds = [
        ('creeper', 'minecraft:zombie', 6, 4, '{NoAI:1b,Fuse:10s,ignited:1b,Tags:["qa_creeper"]}'),
        ('charged creeper', 'minecraft:skeleton', 16, 8, '{NoAI:1b,Fuse:10s,ignited:1b,powered:1b,Tags:["qa_creeper"]}'),
        ('creeper by two Thornskin mobs', 'minecraft:husk', 26, 4, '{NoAI:1b,Fuse:10s,ignited:1b,Tags:["qa_creeper"]}'),
    ]
    for name, mob, x, gap, creeper in rounds:
        count = 2 if 'two' in name else 1
        for i in range(count):
            out = c(f'execute positioned {x + 2 * i} 121 10 run remnants spawn {mob} 60 veteran thornskin')
            check(f'{name}: Thornskin {mob} spawned', 'Spawned' in out, out)
            c(f'tag @e[type={mob},x={x + 2 * i},y=121,z=10,distance=..2,limit=1,sort=nearest] add qa_thorn')
        c('execute as @e[tag=qa_thorn] run data merge entity @s {NoAI:1b}')
        tags = c('data get entity @e[tag=qa_thorn,limit=1] Tags')
        check(f'{name}: mob has Thornskin', 'thornskin' in tags.lower(), tags)
        before = health(c('data get entity @e[tag=qa_thorn,limit=1] Health'))
        c(f'summon minecraft:creeper {x + 1} 121 {10 + gap} {creeper}')
        time.sleep(3)
        try:
            alive = c('list')
        except Exception as e:  # noqa: BLE001 - a crashed server drops the RCON connection
            check(f'{name}: server still running after the blast', False, repr(e))
            break
        check(f'{name}: server still running after the blast', 'players online' in alive.lower(), alive)
        gone = c('execute if entity @e[tag=qa_creeper]')
        check(f'{name}: creeper exploded', 'passed' not in gone.lower(), gone)
        left = c('data get entity @e[tag=qa_thorn,limit=1] Health')
        after = health(left) if 'no entity' not in left.lower() and 'found' not in left.lower() else 0.0
        check(f'{name}: Thornskin mob took the blast', before is not None and after is not None and after < before,
              f'{before} -> {after} ({left})')
        check(f'{name}: Thornskin mob lived through it, so Thornskin had its turn', after is not None and after > 0, left)
        c('kill @e[tag=qa_thorn]')
        c('kill @e[type=minecraft:item]')
        time.sleep(1)

    # Thornskin itself: a melee hit from a living zombie should come back to the zombie.
    c('execute positioned 36 121 10 run remnants spawn minecraft:zombie 10 veteran thornskin')
    c('tag @e[type=minecraft:zombie,x=36,y=121,z=10,distance=..2,limit=1,sort=nearest] add qa_thorn')
    c('summon minecraft:zombie 36 121 13 {NoAI:1b,Tags:["qa_hitter"]}')
    c('execute as @e[tag=qa_thorn] run data merge entity @s {NoAI:1b}')
    time.sleep(1)
    hitter_before = health(c('data get entity @e[tag=qa_hitter,limit=1] Health'))
    c('damage @e[tag=qa_thorn,limit=1] 8 minecraft:mob_attack by @e[tag=qa_hitter,limit=1]')
    time.sleep(1)
    hitter_after = health(c('data get entity @e[tag=qa_hitter,limit=1] Health'))
    check('melee: Thornskin hits the attacker back', None not in (hitter_before, hitter_after) and hitter_after < hitter_before,
          f'{hitter_before} -> {hitter_after}')
    # A blast named after a living creeper: before the fix Thornskin hit the creeper back, after it never does.
    c('summon minecraft:creeper 36 121 7 {NoAI:1b,Tags:["qa_blaster"]}')
    time.sleep(1)
    blaster_before = health(c('data get entity @e[tag=qa_blaster,limit=1] Health'))
    c('damage @e[tag=qa_thorn,limit=1] 8 minecraft:explosion by @e[tag=qa_blaster,limit=1]')
    time.sleep(1)
    blaster_after = health(c('data get entity @e[tag=qa_blaster,limit=1] Health'))
    print(f'INFO explosion source: creeper health {blaster_before} -> {blaster_after} '
          f'({"hit back" if None not in (blaster_before, blaster_after) and blaster_after < blaster_before else "not hit back"})',
          flush=True)
    c('kill @e[tag=qa_thorn]')
    c('kill @e[tag=qa_hitter]')
    c('kill @e[tag=qa_blaster]')

    try:
        r.close()
    except OSError:
        pass
    if args.log:
        text = Path(args.log).read_text(errors='replace') if Path(args.log).exists() else ''
        crashed = 'invalid to have killed an entity' in text or 'This crash report has been saved' in text
        check('server log has no crash', not crashed, 'see the server log and crash-reports/')
    print(f'{len(FAILURES)} failure(s)' + (': ' + ', '.join(FAILURES) if FAILURES else ''))
    sys.exit(1 if FAILURES else 0)


if __name__ == '__main__':
    main()
